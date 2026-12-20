from concurrent.futures import ThreadPoolExecutor
from src.recognition.local_game import lookup_local
from src.capture.stream import GameStream
from collections import deque
from src.ui.frame import DesktopFrame
from src.ui.themes import ThemePage
from src.ui.console import Combo,Switch,Rankings,icon,glyph,text,panel,line,metrics
from src.capture.service import client_rect,foreground_phase,game_window
from src.recognition.live import LiveCards
from src.recognition.ocr import details
from src.adapters.update import UpdateJob,current
from src.adapters.aramhex import install_snapshot
from src.recognition.scenes import Gate,scene,pool_names
from src.ui.overlay import Overlay
from src.ui.builds import BuildPanel
from src.ui.tray import install_tray
from PySide6.QtWidgets import QListWidget,QStackedWidget,QScrollArea,QApplication
from src.recognition.loading import recognize_loading, recognize_title
from src.recognition.ocr import clean
from PySide6.QtWidgets import QDialog, QGridLayout, QMessageBox
from src.database.library import fingerprint,collect,lookup,token
from src.ui.library import Library
import sqlite3
from ctypes.wintypes import MSG
from pathlib import Path
from time import perf_counter
import cv2
import numpy as np
from pypinyin import lazy_pinyin
from PySide6.QtCore import Qt, QThread, Signal, QSettings, QTimer
from PySide6.QtWidgets import (QWidget,QLabel,QPushButton,QVBoxLayout,QHBoxLayout,
    QFrame,QLineEdit,QFileDialog,QSpinBox,QSlider)
from src.adapters.local import read,install
from src.capture.service import ScreenshotService,Hotkey
from src.database.store import compare
from src.recognition.ocr import AugmentRecognizer
def preferred(options):
    if len(options)<2:
        return None
    top=max(rate for _,rate,_ in options)
    winners={aid for aid,rate,_ in options if rate==top}
    return next(iter(winners)) if len(winners)==1 else None



class Worker(QThread):
    done = Signal(object,float)
    failed = Signal(str)
    loading_done = Signal(object)
    loading = False
    pool_done = Signal(object)
    frame = None
    ranking = False
    follow=False
    path=None

    def __init__(self):
        super().__init__()
        self.engine = AugmentRecognizer()
        self.live=LiveCards()
        self.task=None
        self.layout=None
        self.pending={}

    enriched=Signal(object,object,str)
    def prepare(self):
        from prepare_ocr import model
        self.engine.model=model
        return model.paddlex_pipeline.text_rec_model

    def run(self):
        try:
            start = perf_counter()
            if self.task=='warm':
                list(self.prepare().predict([np.zeros((48,160,3),np.uint8)]))
                return
            if self.task=='detail':
                frame,hits,y,digest,source=self.pending.pop(next(iter(self.pending)))
                details(self.engine.model,frame,hits,[(0,(y-.36)/.07)],compact=True)
                self.enriched.emit(hits,digest,source)
                return
            automatic = self.frame is not None
            if self.frame is not None:
                frame,self.frame=self.frame,None
            elif self.path:
                frame = cv2.imdecode(np.fromfile(self.path,dtype=np.uint8),cv2.IMREAD_COLOR)
                if frame is None:
                    raise ValueError('无法解码图片')
            else:
                region=client_rect() if self.follow else None
                if self.follow and not region:
                    raise ValueError('客户端不可见，请恢复窗口或切换到主屏模式')
                frame = ScreenshotService.capture(region)
            if self.ranking:
                self.pool_done.emit(pool_names(frame))
                return
            if self.loading:
                if automatic:
                    result = recognize_title(self.engine, frame, self.directory)
                else:
                    result = recognize_loading(self.engine, frame, self.directory, self.player)
                self.loading_done.emit(result)
                return
            item=None if self.path or self.layout else scene(frame,False,False)
            layout=self.layout or (item[1] if item else None)
            self.changed=None
            if layout:
                results,self.changed,y=self.live.read(self.prepare(),frame,self.catalog,layout)
                self.detail_input=(frame,y)
            else:
                results = self.engine.recognize(frame,self.catalog)
            self.digest = fingerprint(frame) if self.collecting else None
            self.done.emit(results,perf_counter()-start)
        except Exception as e:
            self.failed.emit(str(e))


def label(text,size=14,color='ink'):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setProperty('tone',color)
    widget.setStyleSheet(f'font-size:{size}px;')
    return widget


class Card(QFrame):
    def __init__(self,index):
        super().__init__()
        self.setObjectName('card')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20,20,20,20)
        layout.setSpacing(13)
        self.title = label('')
        self.index = index
        self.choice = Combo()
        self.choice.setSizeAdjustPolicy(Combo.AdjustToMinimumContentsLengthWithIcon)
        self.choice.setMinimumContentsLength(7)
        self.score = label('',36,'ink')
        self.stats = label('',14);self.stats.setWordWrap(True)
        self.reason = label('',13,'accent')
        self.reason.setWordWrap(True)
        self.detail = label('',13)
        self.detail.setWordWrap(True)
        self.detail.setMaximumHeight(98)
        self.hit = None
        self.origin = label('',12,'muted')
        for w in (self.title,self.choice,self.score,self.stats,self.reason,self.detail):
            layout.addWidget(w)
        layout.addStretch()
        layout.addWidget(self.origin)

    def refresh(self,window):
        aid = self.choice.currentData()
        rarity = window.catalog[aid][1] if aid else '待识别'
        self.option = None
        hit = self.hit if self.hit and self.hit.aid == aid else None
        if hit and (hit.tags or hit.effect):
            tags,effect = hit.tags,hit.effect
            if not aid:
                rarity = hit.rarity
        else:
            cached = window.db.execute('SELECT tags,effect FROM learned_aliases JOIN card_text USING(entry) WHERE token=?',
                                       (token(self.choice.currentText()),)).fetchone()
            tags,effect = cached or ('','')
        detail = ' · '.join(filter(None,[tags,effect]))
        self.detail.setText(('截图 OCR · ' if hit and (hit.tags or hit.effect) else '历史 OCR · ')+detail if detail else '')
        self.detail.setToolTip(detail)
        color = {'白银':'#bdd1ea','黄金':'#e5bc73','棱彩':'#b793ff'}.get(rarity,'#777fa6')
        self.setStyleSheet(f'QFrame#card{{border-top:3px solid {color}}}')
        if self.choice.currentIndex()==0 and self.choice.itemText(0)!='选择或校正名称':
            rarity = rarity+' · '+self.local_state
        self.title.setText(f'0{self.index+1}    /    {rarity}')
        row = compare(window.db,window.version,window.hero.currentData(),window.stage.currentData(),aid)
        if not row:
            self.score.setText('—')
            self.stats.setText('当前英雄与阶段暂无数据' if aid else ('无匹配统计，不评分' if rarity!='待识别' else '等待识别或手动选择'))
            self.reason.clear()
            return
        n,p,b = row['game_count'],row['win_rate'],row['baseline']
        self.score.setText(f'{p:.2%}')
        self.option=(aid,p,n)
        self.gain = f'{(p-b)*100:+.2f} 个百分点'
        self.stats.setText(f'胜率 {p:.2%}  ·  {self.gain}\n统计场次     {n:,}\n英雄基准     {b:.2%}')
        self.reason.setText(('小样本，波动大 · ' if n<3000 else '')+'仅统计相关性')


class Window(DesktopFrame):
    def __init__(self,db,desktop=False):
        super().__init__()
        self.db = db
        self.settings = QSettings('HexLab','Desktop')
        self.setWindowTitle('HexLab · 海克斯实验室')
        self.setObjectName('root')
        self.setWindowIcon(icon('logo'))
        screen=QApplication.primaryScreen().availableGeometry()
        self.resize(min(1240,screen.width()-32),min(820,screen.height()-58))
        self.tray=None
        self.exiting=False
        self.overlay=Overlay(self.settings)
        self.desktop=desktop
        shell=self.shell
        shell.setContentsMargins(0,0,0,0);shell.setSpacing(0)
        rail=QFrame();rail.setObjectName('rail');rail.setFixedWidth(184);shell.addWidget(rail)
        side=QVBoxLayout(rail);side.setContentsMargins(14,24,14,17);side.setSpacing(7)
        brand=line(side);brand.addWidget(glyph('logo','accent',39))
        words=QVBoxLayout();words.setSpacing(0);brand.addLayout(words,1)
        words.addWidget(text('HexLab',24,'ink',True));words.addWidget(text('海克斯实验室',12))
        side.addSpacing(29);side.addWidget(text('   工作区',12));self.nav=QListWidget()
        self.nav.setObjectName('nav');self.nav.setSpacing(1)
        titles=['控制中心','详细分析','悬浮设置','数据与系统','主题设置']
        self.nav.addItems(titles)
        for i,name in enumerate(('grid','chart','hud','data','theme')):
            self.nav.item(i).setIcon(icon(name,'#bce3ff'))
        side.addWidget(self.nav,1)
        self.to_tray=QPushButton('  隐藏到托盘');self.to_tray.setEnabled(False)
        self.to_tray.clicked.connect(self.hide)
        quit_button=QPushButton('  退出程序');quit_button.clicked.connect(self.exit_app)
        for button,name in ((self.to_tray,'tray'),(quit_button,'exit')):
            button.symbol=name;button.setObjectName('quiet');button.setIcon(icon(name));side.addWidget(button)
        side.addSpacing(8);side.addWidget(text('   © HexLab  ·  v0.2.6',12))
        content=QVBoxLayout();content.setSpacing(0);shell.addLayout(content,1)
        pages=QStackedWidget();content.addWidget(pages,1)
        self.nav.currentRowChanged.connect(pages.setCurrentIndex)
        def page(title):
            body=QWidget();box=QVBoxLayout(body);box.setSpacing(15)
            box.setContentsMargins(24,20,24,18)
            header=line(box);header.addWidget(text(title,24,'ink',True));header.addStretch()

            scroll=QScrollArea();scroll.setFrameShape(QFrame.NoFrame)
            scroll.setWidgetResizable(True);scroll.setWidget(body);pages.addWidget(scroll)
            return box
        layout,analysis,hud_page,data_page,theme_page=map(page,titles)
        self.nav.setCurrentRow(0)
        self.metrics=metrics(layout)
        filters=line(panel(layout,'英雄识别','hero','导入加载截图或手动选择'))
        columns=line(layout);columns.setSpacing(15)
        left=QVBoxLayout();left.setSpacing(15);columns.addLayout(left,5)
        ranks=panel(columns,'可用英雄排行','cup','英雄总体胜率',3)
        augment=panel(left,'海克斯识别','hex','识别结果可在详细分析中查看')
        shortcuts=panel(left,'桌面快捷键','key')
        floating=panel(hud_page,'悬浮窗外观与位置','hud')
        system=panel(data_page,'统计快照与名称库','data')
        top=line(system)
        self.auto = Switch('自动收录')
        self.auto.setChecked(self.settings.value('collect',True,type=bool))
        self.auto.toggled.connect(lambda enabled:self.settings.setValue('collect',enabled))
        top.addWidget(self.auto)
        self.library = QPushButton('名称库')
        self.library.clicked.connect(lambda:Library(self).exec());top.addWidget(self.library)
        self.versions=Combo();self.versions.setSizeAdjustPolicy(Combo.AdjustToMinimumContentsLengthWithIcon);self.versions.setMinimumWidth(170);top.addWidget(self.versions,1)
        self.imp=imp=QPushButton('更新 / 导入数据')
        imp.setToolTip('解压 czgreat/aramhex-data 仓库 ZIP，选择根目录 latest.json；也支持本地 CSV/JSON')
        imp.clicked.connect(self.import_data);top.addWidget(imp)
        self.banner=label('',12,'accent');self.banner.setWordWrap(True)
        system.addWidget(self.banner)
        system=panel(data_page,'数据更新','data')
        self.locked=None
        self.local_pool = ThreadPoolExecutor(max_workers=1)
        self.lookup_job = None
        self.lookup_at = 0
        self.manual_override = None
        self.stream = GameStream()
        self.titles = deque(maxlen=2)
        self.match_hwnd = None
        self.ocr_hwnd = None
        self.pending_title = None
        self.loading_retry_at = 0
        self.game_seen=False
        self.absent_since=None
        self.gate=Gate()
        self.search = QLineEdit()
        self.search.setPlaceholderText('名称 / 称号 / 简称 / 拼音 / 职业')
        self.hero,self.stage = Combo(),Combo()
        self.stage.empty_hint='统计阶段'
        self.search_icon=self.search.addAction(icon('search','#90a7ce'),QLineEdit.LeadingPosition)
        self.search.setMinimumWidth(200);self.hero.setMinimumWidth(130);self.stage.setMinimumWidth(106)
        filters.addWidget(self.search,3)
        filters.addWidget(self.hero,2)
        filters.addWidget(self.stage,1)
        self.open_image = QPushButton('识别离线图片')
        self.open_image.setObjectName('primary')
        self.open_image.clicked.connect(self.pick)
        self.open_image.setIcon(icon('photo','white'));augment.addWidget(self.open_image)
        actions=line(augment)
        analysis.addWidget(text('最近一次识别   /   英雄与海克斯组合原始胜率',14))
        row=QHBoxLayout()
        analysis.addLayout(row)
        self.pool = [Card(i) for i in range(4)]

        self.cards = self.pool[:3]
        self.pool[3].hide()
        for c in self.pool:
            row.addWidget(c,1)
            c.choice.currentIndexChanged.connect(self.refresh)
            c.choice.activated.connect(lambda _,card=c: card.origin.setText('手动校正'))
        tools=line(shortcuts)
        bottom=line(shortcuts)
        foot=QFrame();foot.setObjectName('footer');content.addWidget(foot)
        footer=QHBoxLayout(foot);footer.setContentsMargins(22,11,22,11);footer.setSpacing(18)
        footer.addWidget(text('●  运行中',12,'accent'))
        detect=text('检测已停止',12,'accent');footer.addWidget(detect)
        self.status = label('按英雄与海克斯组合原始胜率展示，不代表本局获胜概率。',13)
        self.status.setWordWrap(True)
        footer.addWidget(self.status,1);footer.addWidget(text('仅供离线分析',12))
        self.pin=Switch('启用悬浮窗')
        self.pin.setChecked(self.settings.value('overlayOn',True,type=bool))
        switches = line(floating)
        switches.addWidget(self.pin)
        self.build_switch = Switch('常驻出装')
        self.build_switch.setChecked(self.settings.value('build/enabled', True, type=bool))
        self.build_panel = BuildPanel(self.settings)
        self.build_switch.toggled.connect(self.sync_builds)
        switches.addWidget(self.build_switch)
        switches.addStretch()
        actions.addStretch()
        preview=QPushButton('预览悬浮窗')
        self.preview_button=preview
        preview.setIcon(icon('eye'))
        preview.clicked.connect(self.preview)
        actions.addWidget(preview)
        floating.addWidget(label('始终置顶   ·   鼠标穿透   ·   不获取焦点   ·   跟随客户端或主屏'))
        self.controls = {}
        settings_grid = QGridLayout()
        settings_grid.setColumnStretch(1, 1)
        settings_grid.setHorizontalSpacing(16)
        settings_grid.setVerticalSpacing(12)
        floating.addLayout(settings_grid)
        for row, (key, title, low, high, default) in enumerate([
            ('scale', '窗口缩放', 75, 150, 100),
            ('opacity', '背景不透明度', 45, 100, 88),
            ('horizontal', '水平位置  左 → 右', 0, 100, 50),
            ('vertical', '垂直位置  上 → 下', 0, 100, 2),
        ]):
            slider = QSlider(Qt.Horizontal)
            slider.setAccessibleName(title)
            slider.setRange(low, high)
            slider.setPageStep(5)
            slider.setMinimumHeight(28)
            spin = QSpinBox()
            spin.setAccessibleName(title)
            spin.setRange(low, high)
            spin.setSuffix(' %')
            spin.setMinimumWidth(96)
            spin.setValue(self.settings.value('hud/' + key, default, type=int))
            slider.setValue(spin.value())
            slider.valueChanged.connect(spin.setValue)
            spin.valueChanged.connect(slider.setValue)
            spin.valueChanged.connect(self.configure)
            settings_grid.addWidget(label(title), row, 0)
            settings_grid.addWidget(slider, row, 1)
            settings_grid.addWidget(spin, row, 2)
            self.controls[key] = spin
        self.pin.toggled.connect(self.configure)
        sample=QPushButton('预览展开效果')
        self.sample = sample
        sample.clicked.connect(self.preview)
        floating.addWidget(sample)
        self.overlay.manual_changed.connect(self.update_preview_buttons)
        hud_page.addStretch()
        sample.setObjectName('primary')
        help_button = QPushButton('指标说明')
        help_button.clicked.connect(self.explain)
        self.job=None
        self.update_info=label('AramHex · 本地统计：'+(current(self.db) or '未安装'))
        self.update_info.setWordWrap(True)
        system.addWidget(self.update_info)
        self.on_boot=Switch('启动时自动检查统计更新（仅检查，不下载数据包）')
        self.on_boot.setChecked(self.settings.value('checkOnBoot',True,type=bool))
        self.on_boot.toggled.connect(lambda v:self.settings.setValue('checkOnBoot',v))
        system.addWidget(self.on_boot)
        self.check_button=QPushButton('检查更新')
        self.update_button=QPushButton('一键更新胜率数据')
        self.check_button.clicked.connect(lambda:self.check_data(False))
        self.update_button.clicked.connect(lambda:self.check_data(True))
        system.addWidget(self.check_button)
        system.addWidget(self.update_button)
        self.follow=Switch('跟随 LOL 窗口（支持后台，关闭时截取主屏）')
        self.follow.setChecked(self.settings.value('followClient',True,type=bool))
        self.follow.toggled.connect(lambda v:self.settings.setValue('followClient',v))
        self.update_button.setObjectName('primary')
        system=panel(data_page,'窗口与说明','hud')
        system.addWidget(self.follow)
        self.wgc = Switch('增强后台截图（部分系统会显示黄色边框）')
        self.wgc.setChecked(self.settings.value('useWgc', False, type=bool))
        self.wgc.toggled.connect(self.toggle_stream)
        system.addWidget(self.wgc)
        self.local_status = label('等待本机对局')
        system.addWidget(self.local_status)
        self.location=label('')
        system.addWidget(self.location)
        self.locator=QTimer(self,interval=850)
        self.locator.timeout.connect(self.locate)
        system.addWidget(help_button)
        data_page.addStretch()
        self.loading_button = QPushButton('识别英雄')
        self.loading_button.clicked.connect(self.pick_loading)
        self.loading_button.setObjectName('primary');self.loading_button.setIcon(icon('scan','white'))
        filters.addWidget(self.loading_button)
        self.release=QPushButton('解锁英雄')
        self.release.clicked.connect(self.release_hero)
        self.release.hide()
        filters.addWidget(self.release)
        self.next_loading = Switch('下次截英雄')
        self.next_loading.setToolTip('下一次截图快捷键仅识别加载图，随后恢复海克斯识别')
        tools.addWidget(self.next_loading);tools.addStretch()
        bottom.addWidget(text('截图快捷键'));bottom.addStretch()
        self.key = Combo()
        self.key.addItems(['关闭']+[f'F{i}' for i in range(1,12)])
        self.key.setCurrentIndex(self.settings.value('key',8,type=int))
        bottom.addWidget(self.key)
        self.enable = QPushButton('启用离线截图')
        self.enable.setCheckable(True)
        bottom.addWidget(self.enable)
        source_box=panel(left,'数据说明','data')
        self.source_note=label('',12,'muted');self.source_note.setWordWrap(True)
        source_box.addWidget(self.source_note)
        left.addStretch()
        layout.setStretch(layout.count()-1,1)
        self.watch=Switch('自动检测画面')
        self.watch.setToolTip('局内每 100 毫秒检测一次，选人时降低频率，仅在内存判断场景，不保存图片；隐藏到托盘后继续。')
        tools.addWidget(self.watch)
        self.watch.toggled.connect(lambda on:detect.setText('自动检测中' if on else '检测已停止'))
        tools=line(shortcuts)
        self.clock=QTimer(self,interval=100)
        self.clock.timeout.connect(self.poll_scene)
        self.watch.toggled.connect(self.monitor)
        self.scan_pool=QPushButton('识别候选英雄胜率')
        self.scan_pool.clicked.connect(lambda:self.start(ranking=True))
        tools.addWidget(self.scan_pool)
        self.pool_image=QPushButton('导入选人截图')
        self.pool_image.clicked.connect(self.pick_pool)
        tools.addWidget(self.pool_image)
        self.scan_pool.setIcon(icon('scan'));self.pool_image.setIcon(icon('photo'))
        self.ranklist=Rankings();ranks.addWidget(self.ranklist,1)
        self.hotkey = Hotkey(int(self.winId()))
        self.enable.clicked.connect(self.toggle)
        self.key.currentIndexChanged.connect(self.toggle)
        self.restore_after_capture=False
        self.auto_frame=False
        self.worker = Worker()
        self.worker.loading_done.connect(self.choose_loading)
        self.worker.pool_done.connect(self.show_pool)
        self.worker.done.connect(self.show_hits)
        self.worker.enriched.connect(self.save_details)
        self.detail_timer=QTimer(self,singleShot=True,interval=1200)
        self.detail_timer.timeout.connect(self.idle_details)
        self.locator.timeout.connect(self.check_match)
        self.locator.timeout.connect(self.poll_local)
        self.worker.failed.connect(self.error)
        self.worker.finished.connect(self.unlock)
        self.versions.currentIndexChanged.connect(self.load)
        self.search.textChanged.connect(self.filter)
        self.hero.currentIndexChanged.connect(self.stages)
        self.hero.activated.connect(self.lock_manual)
        self.search.returnPressed.connect(self.lock_manual)
        self.stage.currentIndexChanged.connect(self.refresh)
        self.reload()
        if desktop:
            install_tray(self)
        self.themes=ThemePage(self,theme_page)
        self.configure()
        if desktop:
            self.locator.start()
            self.watch.setChecked(True)
            self.locate()
            if self.on_boot.isChecked():
                self.check_data(False)

    def locate(self):
        region=client_rect() if self.follow.isChecked() else None
        self.location.setText('客户端：{width} × {height}  ·  ({left}, {top})'.format(**region) if region else ('等待客户端恢复' if self.follow.isChecked() else '主屏模式'))
        if self.overlay.region!=region:
            self.overlay.region=region
            self.build_panel.place(region)
            self.overlay.render_state()
        return region

    def check_data(self,install):
        if self.job is not None:
            return
        self.job=UpdateJob(self,current(self.db),install)
        self.update_info.setText('正在检查 AramHex 数据…')
        self.check_button.setEnabled(False)
        self.update_button.setEnabled(False)
        self.job.finished.connect(self.finish_update)
        self.job.start()

    def finish_update(self):
        job=self.job
        if job.ready and not self.open_image.isEnabled():
            QTimer.singleShot(300,self.finish_update)
            return
        try:
            if job.ready:
                install_snapshot(self.db,job.folder)
                self.reload()
                self.gate=Gate()
            self.update_info.setText(job.message)
            if job.message.startswith('发现新数据'):
                self.status.setText(job.message+' · 前往数据与系统更新')
        except Exception as e:
            self.update_info.setText('导入失败：'+str(e)[:120])
        finally:
            job.tmp.cleanup()
            job.deleteLater()
            self.job=None
            self.check_button.setEnabled(True)
            self.update_button.setEnabled(True)

    def reload(self):
        self.versions.blockSignals(True)
        self.versions.clear()
        for r in self.db.execute('select * from data_versions order by id desc'):
            self.versions.addItem(f"{r['source']}  /  {r['patch_version']}  /  {r['region']}  #{r['id']}",r['id'])
        self.versions.blockSignals(False)
        self.load()

    def load(self):
        self.gate=Gate()
        self.ranklist.clear()
        self.version = self.versions.currentData()
        def query(table):
            return self.db.execute(f'select * from {table} where version_id=?',(self.version,))
        r = self.db.execute('select * from data_versions where id=?',(self.version,)).fetchone()
        warning = '模拟数据 · 非游戏海克斯及真实胜率' if r['is_demo'] else r['authorization']
        self.banner.setText(f"{warning}    |    {r['sample_scope']}    ·    {r['updated_at']}    |    仅供离线分析")
        self.source_note.setText(self.banner.text())
        self.catalog = {a['augment_id']:(a['name'],a['rarity']) for a in query('augments') if a['is_active']}
        self.cards = self.pool[:3]
        self.pool[3].hide()
        for i,c in enumerate(self.pool):
            c.hit = None
            c.choice.blockSignals(True)
            c.choice.clear()
            c.choice.addItem('选择或校正名称',None)
            for aid,(name,_) in self.catalog.items():
                c.choice.addItem(name,aid)
            if r['is_demo'] and i<3:
                c.choice.setCurrentIndex(i+1)
            c.origin.setText('模拟示例' if r['is_demo'] else '')
            c.choice.blockSignals(False)
        self.heroes = []
        self.directory = {}
        for hero in query('champions'):
            text = ' '.join(hero[k] for k in ('name','title','aliases','roles'))
            self.directory[hero['champion_id']] = (clean(hero['name']),clean(hero['title'] or ''))
            words = lazy_pinyin(text)
            self.heroes.append((hero['name'],hero['champion_id'],(text+''.join(words)+''.join(x[0] for x in words if x)).lower()))
        for tile,value in zip(self.metrics,(r['patch_version'],r['region'],len(self.heroes),len(self.catalog))):
            tile.setText(str(value))
        self.demo=bool(r['is_demo'])
        self.search.clear()
        self.filter()
        if not self.demo and not self.locked:
            self.hero.setCurrentIndex(-1)
            self.hero.setPlaceholderText('等待选择英雄')

    def filter(self):
        self.hero.blockSignals(True)
        self.hero.clear()
        for name,cid,terms in self.heroes:
            if self.search.text().strip().lower() in terms:
                self.hero.addItem(name,cid)
        if self.locked:
            self.hero.setCurrentIndex(self.hero.findData(self.locked))
        self.hero.blockSignals(False)
        self.stages()

    def sync_builds(self):
        if self.desktop:
            self.settings.setValue('build/enabled', self.build_switch.isChecked())
        if not (self.desktop and self.overlay.enabled and self.build_switch.isChecked() and self.locked):
            self.build_panel.hide()
            return
        row = self.db.execute('SELECT builds, weapons FROM equipment_builds WHERE version_id=? AND champion_id=?',
                              (self.version, self.locked)).fetchone()
        if self.hero.currentData() != self.locked or self.demo:
            self.build_panel.hide()
            return
        stats = self.db.execute(
            'SELECT augment_id FROM augment_stats WHERE version_id=? AND champion_id=?',
            (self.version, self.locked))
        names = {self.catalog[aid][0] for aid, in stats if aid in self.catalog}
        self.build_panel.present(self.hero.currentText(), *(row or ('', '')), self.overlay.region, names)

    def stages(self):
        self.sync_builds()
        self.overlay.hero=('模拟 · ' if self.demo else '')+(self.hero.currentText() or '等待识别英雄')
        self.overlay.collapse()
        self.stage.clear()
        for n, in self.db.execute('select stage from champion_stats where version_id=? and champion_id=? order by stage',(self.version,self.hero.currentData())):
            self.stage.addItem(f'阶段 {n}' if n else '终局持有',n)
        self.refresh()

    def refresh(self):
        for card in self.cards:
            card.refresh(self)
        best = preferred([c.option for c in self.cards if c.option])
        if best:
            for c in self.cards:
                if c.choice.currentData()==best:
                    c.title.setText(c.title.text()+'   ·   原始胜率最高')

    def import_data(self):
        path,_ = QFileDialog.getOpenFileName(self,'导入独立快照','','数据 (latest.json *.csv *.json)')
        if path:
            try:
                if Path(path).name=='latest.json':
                    from src.adapters.aramhex import install_repository
                    version=install_repository(self.db,Path(path))
                    self.reload()
                    self.versions.setCurrentIndex(self.versions.findData(version))
                    self.status.setText('已加载 AramHex 快照，旧快照仍可切换')
                    return
                install(self.db,read(Path(path)))
                self.reload()
                self.status.setText('已导入，可从顶部菜单切回旧快照。')
            except Exception as e:
                self.error(e)

    def error(self,e):
        if self.worker.layout and self.auto_frame:
            self.gate = Gate()
            self.worker.live = LiveCards()
            self.overlay.collapse()
        self.status.setText('操作失败，保留原结果：'+str(e)[:140])

    def pick(self):
        path,_ = QFileDialog.getOpenFileName(self,'离线识别','','图片 (*.png *.jpg *.jpeg *.bmp)')
        if path:
            self.start(path)

    def configure(self):
        hud=self.overlay
        for key,control in self.controls.items():
            setattr(hud,key,control.value())
            if self.desktop:
                self.settings.setValue('hud/'+key,control.value())
        hud.enabled=self.desktop and self.pin.isChecked()
        self.sync_builds()
        if self.desktop:
            self.settings.setValue('overlayOn',hud.enabled)
        if not hud.enabled:
            hud.collapse()
        hud.render_state()

    def update_preview_buttons(self, manual):
        self.preview_button.setText('关闭预览' if manual else '预览悬浮窗')
        self.sample.setText('关闭预览' if manual else '预览展开效果')

    def preview(self):
        if self.overlay.manual:
            self.overlay.collapse()
            self.gate = Gate()
            return
        self.pin.setChecked(True)
        self.overlay.expand([('示例一','45.20%','预览',False),('示例二','样本不足','预览',False),('示例三','52.30%','预览',True)])

    def results(self):
        best=preferred([c.option for c in self.cards if c.option])
        rows=[]
        for c in self.cards:
            name=c.choice.currentText() if c.hit or c.choice.currentData() else '未识别'
            score=c.score.text()
            info='无匹配统计' if self.hero.currentData() else '请先选英雄'
            if c.option:
                _,_,n=c.option
                info=c.gain+(' · 小样本' if n<3000 else f' · {n:,}场')
            elif score!='—':
                info=self.stage.currentText()
            rows.append((name,score,info,bool(best and c.choice.currentData()==best)))
        self.overlay.expand(rows,live=not self.worker.path)

    def restore(self):
        self.showMaximized() if self.windowState() & Qt.WindowMaximized else self.showNormal()
        self.raise_()
        self.activateWindow()

    def exit_app(self):
        if not self.open_image.isEnabled():
            self.restore()
            self.status.setText('请等待识别完成再退出')
            return
        self.exiting=True
        self.close()
        QApplication.quit()

    def explain(self):
        QMessageBox.information(self,'如何读懂胜率',
            '原始胜率 = 该英雄持有该海克斯的胜场 ÷ 对应场次。终局统计不区分选择轮次。\n'
            '只标记有数据选项中胜率最高的一项，不调整胜率。少于 3000 场仅提示小样本。')

    def pick_loading(self):
        path,_ = QFileDialog.getOpenFileName(self,'选择加载界面截图','','图片 (*.png *.jpg *.jpeg *.bmp)')
        if path:
            self.start(path,True)

    def toggle_stream(self, on):
        self.settings.setValue('useWgc', on)
        if not on:
            self.stream.close()

    def poll_local(self):
        if not self.watch.isChecked() or self.demo or self.locked:
            return
        hwnd = game_window()
        if not hwnd or hwnd != self.manual_override:
            self.manual_override = None
        if not hwnd or self.manual_override:
            self.lookup_job = None
            self.local_status.setText('等待本机对局' if not hwnd else '已解锁，等待手动选择')
            return
        if self.lookup_job:
            target, job = self.lookup_job
            if not job.done():
                return
            self.lookup_job = None
            name = job.result() if target == hwnd else None
            matches = [cid for cid, terms in self.directory.items() if name and clean(name) and clean(name) in terms]
            if len(matches) == 1 and not self.search.text().strip():
                cid = matches[0]
                index = self.hero.findData(cid)
                if index >= 0:
                    self.hero.setCurrentIndex(index)
                    self.lock_hero(cid, '本机对局已确认 · ')
                    return
            self.local_status.setText('等待本机对局数据，自动重试' if not name else '未匹配本机英雄，继续截图识别')
        now = perf_counter()
        if now >= self.lookup_at:
            self.lookup_at = now + 2
            self.lookup_job = hwnd, self.local_pool.submit(lookup_local)

    def check_match(self):
        if not self.locked:
            return
        if game_window() or foreground_phase()=='game':
            self.game_seen=True
            self.absent_since=None
        elif self.game_seen:
            now=perf_counter()
            if self.absent_since is None:
                self.absent_since=now
            elif now-self.absent_since>=5:
                self.release_hero()
        else:
            self.absent_since=None

    def release_hero(self):
        self.manual_override = game_window()
        self.build_panel.reset_route()
        self.build_panel.hide()
        self.locked=None
        self.clear_titles()
        self.absent_since=None
        self.game_seen=False
        self.release.hide()
        self.hero.setEnabled(True)
        self.search.setEnabled(True)
        self.hero.setCurrentIndex(-1)
        self.gate=Gate()
        self.worker.live=LiveCards()
        self.status.setText('英雄已解锁，等待下一局或手动选择')

    def lock_manual(self):
        selected = self.hero.currentData()
        if selected is not None and not self.locked:
            self.search.clear()
            self.hero.setCurrentIndex(self.hero.findData(selected))
            self.lock_hero(selected, '手动已锁定 · ')

    def lock_hero(self, selected, prefix):
        self.lookup_job = None
        self.local_status.setText(prefix + self.hero.currentText())
        self.locked = selected
        self.sync_builds()
        self.clear_titles()
        self.hero.setEnabled(False)
        self.search.setEnabled(False)
        self.release.show()
        self.check_match()
        message = prefix + self.hero.currentText()
        self.status.setText(message)
        if self.overlay.enabled:
            self.overlay.show_confirmation(message)
        elif self.tray:
            self.tray.showMessage('HexLab', message)

    def choose_loading(self,result):
        if self.ocr_hwnd and self.ocr_hwnd != game_window():
            return
        if self.locked:
            self.status.setText('本局英雄已锁定，如需更改请先解锁')
            return
        if self.restore_after_capture:
            self.show()
        ids,selected = result
        if self.auto_frame and not selected:
            self.loading_retry_at = perf_counter() + .25
            self.status.setText('未确认本人英雄，等待下一帧重试，也可手动锁定')
            return
        if not ids:
            self.status.setText('未识别到英雄，仍保留原选择，请核对。')
            return
        if not selected:
            dialog = QDialog(self)
            dialog.setWindowTitle('请选择自己的英雄')
            grid = QGridLayout(dialog)
            names = {cid:name for name,cid,_ in self.heroes}
            for i,cid in enumerate(ids):
                button = QPushButton(names[cid])
                button.clicked.connect(lambda _,n=i:dialog.done(n+1))
                grid.addWidget(button,i//5,i%5)
            index = dialog.exec()
            if not index:
                self.status.setText('已取消，仍保留原英雄')
                return
            selected = ids[index-1]
        self.search.clear()
        self.hero.setCurrentIndex(self.hero.findData(selected))
        if self.hero.currentIndex() >= 0:
            self.lock_hero(selected, '已识别并锁定 · ')
            return
        self.status.setText('加载图 → '+self.hero.currentText()+' · 请核对后识别海克斯')

    def monitor(self,on):
        self.lookup_job = None
        self.clear_titles()
        self.gate=Gate()
        if on:
            if self.worker.engine.model is None and self.open_image.isEnabled() and not self.worker.isRunning():
                self.background('warm')
            self.clock.start()
            self.status.setText('正在检测目标区域 · 隐藏至托盘后继续，可在托盘停止 · 请仅测试离线画面')
        else:
            self.stream.close()
            self.clock.stop()
            self.detail_timer.start()
            if not self.overlay.manual and (self.overlay.ranking or self.overlay.live_cards):
                self.overlay.collapse()
            self.status.setText('自动检测已停止')
        if self.tray:
            self.tray.setToolTip('HexLab · '+self.status.text())

    def idle_details(self):
        if self.clock.isActive() or not self.auto.isChecked() or not self.worker.pending:
            return
        if self.open_image.isEnabled() and not self.worker.isRunning():
            self.background('detail')
        self.detail_timer.start()

    def background(self,task):
        self.worker.task=task
        self.open_image.setEnabled(False)
        self.worker.start()

    def save_details(self,hits,digest,source):
        if not self.auto.isChecked():
            return
        try:
            collect(self.db,[h for h in hits if h and lookup(self.db,token(h.name))],digest,source)
            self.refresh()
        except sqlite3.Error as exc:
            self.status.setText(str(exc))


    def clear_titles(self):
        self.titles.clear()
        self.pending_title = None
        self.loading_retry_at = 0

    def retry_title(self, now, busy):
        if busy or self.locked or now < self.loading_retry_at:
            return False
        while self.pending_title is not None:
            captured, title = self.pending_title
            self.pending_title = self.titles.pop() if self.titles else None
            if now - captured < 30:
                self.start(loading=True, frame=title)
                return True
        return False

    def poll_scene(self):
        busy = self.worker.isRunning() or not self.open_image.isEnabled()
        if QApplication.activeModalWidget() or (busy and self.locked):
            return
        if busy and not (self.worker.task or self.auto_frame):
            return
        now = perf_counter()
        try:
            region = self.locate()
            game = game_window() if self.follow.isChecked() else None
            if game != self.match_hwnd:
                self.stream.close()
                self.match_hwnd = game
                self.gate = Gate()
                self.clear_titles()
            if game:
                phase = 'game'
                if not region or region.get('hwnd') != game:
                    self.retry_title(now, busy)
                    return
            elif region and region.get('hwnd'):
                phase = 'lobby'
            elif not region and self.follow.isChecked():
                phase = 'other'
            else:
                phase = foreground_phase()

            if phase != 'game':
                self.clear_titles()
            if phase == 'other':
                self.gate = Gate()
                if not self.overlay.manual and (self.overlay.ranking or self.overlay.live_cards):
                    self.overlay.collapse()
                return

            if self.retry_title(now, busy):
                return

            interval = 250 if phase == 'lobby' else 100
            if self.clock.interval() != interval:
                self.clock.setInterval(interval)
            if self.manual_override and game == self.manual_override and not self.locked:
                return
            frame = self.stream.read(region) if game and self.wgc.isChecked() else None
            if frame is None:
                frame = ScreenshotService.capture(region)
            item = scene(frame, allow_pool=phase == 'lobby', allow_loading=phase == 'game' and not self.locked,
                         pool_only=phase == 'lobby')
            if self.overlay.manual:
                if not item or busy:
                    return
                self.overlay.collapse()
                self.gate = Gate()
            if item and item[0] == 'loading':
                if self.overlay.ranking:
                    self.overlay.collapse()
                self.gate = Gate()
                if busy or now < self.loading_retry_at:
                    if self.pending_title is not None:
                        self.titles.append(self.pending_title)
                    self.pending_title = (now, item[1])
                    return
                self.start(loading=True, frame=item[1])
                return
            if item and item[0] == 'pool':
                self.clear_titles()
            if busy:
                return
            if item and item[0]=='pool':
                if self.locked and self.game_seen and not game_window():
                    self.release_hero()
                # The detector already has all IDs. Avoid a second recognition pass
                # and never deliver a delayed worker result after entering the game.
                if not self.gate.same(item,self.gate.last) or not self.overlay.ranking:
                    slots,team,player=item[1]
                    self.auto_frame=True
                    self.show_pool(dict(available=slots,selected=team,player=player))
                self.gate.last=item
                self.gate.pending=None
                self.gate.misses=0
                return
            if self.overlay.ranking:
                self.overlay.collapse()
                self.gate=Gate()
            previous = self.gate.last
            accepted=self.gate.accept(item)
            if self.gate.pending and self.gate.pending[0] == 'cards':
                self.clock.setInterval(50)
            if previous and previous[0] == 'cards' and not self.gate.last:
                self.worker.live = LiveCards()
                self.retried = False
            # Ignore one missing frame during rerolls, but dismiss on scene exit.
            if item and item[0] == 'cards':
                self.cards_seen_at = perf_counter()
            if self.overlay.live_cards and self.gate.misses >= 2 and perf_counter() - getattr(self, 'cards_seen_at', 0) >= 1.5:
                self.overlay.collapse()
            if accepted:
                if item[0] == 'cards' and self.overlay.live_cards and previous and not self.gate.same(previous, item):
                    self.overlay.expand([('刷新中…', '—', '', False)] * len(item[1][0]), live=True)
                self.start(frame=frame,layout=item[1])
            elif not item and self.gate.misses>=4 and self.worker.pending and self.auto.isChecked():
                self.background('detail')
        except Exception as exc:
            self.gate = Gate()
            self.clock.setInterval(1000)
            self.status.setText(f'自动检测异常，1 秒后重试 · {str(exc)[:120]}')

    def pick_pool(self):
        path,_=QFileDialog.getOpenFileName(self,'识别选人截图','','图片 (*.png *.jpg *.jpeg *.bmp)')
        if path:
            self.start(path=path,ranking=True)

    def show_pool(self,ids):
        if isinstance(ids,dict):
            available,selected,player=ids['available'],ids['selected'],ids['player']
        else:
            available,selected,player=ids,(),-1
        tags={cid:'可用' for cid in available if cid}
        for i,cid in enumerate(selected):
            if cid:
                tags[cid]='本人已选' if i==player else '队友已选'
        ids=tuple(available)+tuple(selected)
        self.ranklist.clear()
        rows=[]
        rates=self.db.execute("""SELECT champion_id,name,win_rate,game_count FROM champions
            JOIN champion_stats USING(version_id,champion_id) WHERE version_id=? AND stage=?
            ORDER BY win_rate DESC,name""",(self.version,0))
        for cid,name,rate_value,n in rates:
            if cid in ids:
                rows.append((name,f'{rate_value:.2%}',tags[cid]+' · '+(f'{n:,} 场' if n else '场次未提供'),False))
                count=f'{n:,} 场' if n else '场次未提供'
                self.ranklist.append_result(name,f'{rate_value:.2%}',tags[cid],count)
        if rows:
            rows[0]=(*rows[0][:3],True)
        if rows:
            self.overlay.show_ranking(rows, self.demo, self.auto_frame)
        unknown=sum(cid is None for cid in ids)
        missing=len(set(ids)-{None})-len(rows)
        self.status.setText(f'可用 {len(available)} 位 · 已选 {len(selected)} 位 · 已排行 {len(rows)} 位 · 未识别 {unknown} 位 · 缺少统计 {missing} 位 · 英雄总体胜率，非个人胜率')

    def start(self,path=None,loading=False,frame=None,ranking=False,layout=None):
        if self.worker.isRunning() or not self.open_image.isEnabled():
            return
        self.ocr_hwnd = self.match_hwnd if loading and frame is not None else None
        self.worker.layout=layout
        self.worker.follow=self.follow.isChecked()
        self.worker.frame=frame
        if ranking:
            self.ranklist.clear()
        self.worker.ranking=ranking
        self.auto_frame=frame is not None
        self.worker.directory=self.directory
        self.worker.loading = loading or (not ranking and not self.auto_frame and not path and self.next_loading.isChecked())
        if self.worker.loading and self.locked:
            self.status.setText('本局英雄已锁定，如需更改请先解锁')
            self.next_loading.setChecked(False)
            self.worker.frame=None
            return
        if self.worker.loading:
            self.next_loading.setChecked(False)
            self.worker.directory = self.directory
            self.worker.player = ''
        self.worker.catalog = self.catalog
        self.worker.collecting = self.auto.isChecked()
        self.worker.path = path
        self.status.setText('正在本地识别 · 首次加载模型需要几秒…')
        self.busy = [self.scan_pool,self.pool_image,self.pin,self.loading_button,self.next_loading,self.auto,self.library,self.imp,self.open_image,self.versions]+[c.choice for c in self.cards]
        for widget in self.busy:
            widget.setEnabled(False)
        self.restore_after_capture = not self.auto_frame and not path and self.isVisible() and not self.isMinimized()
        if not self.auto_frame:
            self.overlay.suspended=True
            self.overlay.collapse()
        if not path and not self.auto_frame:
            if self.restore_after_capture:
                self.hide()
            QTimer.singleShot(180,self.worker.start)
        else:
            self.worker.start()

    def unlock(self):
        if self.worker.task:
            self.worker.task=None
            self.open_image.setEnabled(True)
            return
        self.overlay.suspended=False
        self.overlay.render_state()
        if self.restore_after_capture:
            self.show()

        for widget in self.busy:
            widget.setEnabled(True)

    def show_hits(self,hits,elapsed):
        # The player may have collapsed or rerolled the cards during OCR.
        if self.auto_frame and self.worker.changed is not None:
            current = None
            try:
                region = self.locate()
                if region or not self.follow.isChecked():
                    frame = ScreenshotService.capture(region)
                    current = scene(frame, allow_pool=False, allow_loading=False)
            except Exception as exc:
                self.error(exc)
            if not current or not self.gate.same(current, self.gate.last):
                self.worker.detail_input = None
                self.gate = Gate()
                if current:
                    self.gate.pending = current
                    self.clock.setInterval(50)
                else:
                    self.worker.live = LiveCards()
                self.retried = False
                return
        if self.worker.catalog is not self.catalog:
            self.worker.detail_input=None
            return
        note = '自动收录已关闭'
        learned = {}
        try:
            if self.worker.collecting:
                source = '自动检测' if self.auto_frame else '离线图片' if self.worker.path else '快捷键'
                changed=self.worker.changed
                fresh=hits if changed is None else [hits[i] for i in changed]
                added,seen = collect(self.db,fresh,self.worker.digest,source)
                if changed is not None:
                    frame,y=self.worker.detail_input
                    for hit in fresh:
                        if not hit or hit.confidence<.88:
                            continue
                        key=token(hit.name)
                        if self.db.execute("SELECT 1 FROM learned_aliases JOIN card_text USING(entry) WHERE token=? AND effect!=''",(key,)).fetchone():
                            continue
                        single=[None]*len(hits)
                        single[hit.position]=hit
                        self.worker.pending[key]=(frame,single,y,self.worker.digest,source)
                        if len(self.worker.pending)>12:
                            self.worker.pending.pop(next(iter(self.worker.pending)))
                note = f'新名称 {added} · 新记录 {seen}' if seen else '无新增（重复、示例或低置信度）'
            for hit in hits:
                if hit:
                    learned[hit.position] = lookup(self.db,token(hit.name))
        except sqlite3.Error as exc:
            note = f'名称库异常：{exc}'
        self.worker.detail_input=None
        if not self.auto_frame and self.worker.pending:
            self.detail_timer.start()
        if self.worker.changed is not None:
            note=f'更新 {len(self.worker.changed)} 个卡位 · '+note
            if not all(hits) and self.auto_frame:
                if not getattr(self,'retried',False):
                    self.retried=True
                    self.gate.last=None
            else:
                self.retried=False
        self.cards = self.pool[:len(hits)]
        self.pool[3].setVisible(len(hits)==4)
        for c,hit in zip(self.cards,hits):
            c.hit = hit
            record = learned.get(c.index)
            c.local_state = '未收录'
            display = '选择或校正名称'
            if hit and hit.aid is None:
                display = hit.name
                if record:
                    display = record['name']
                    c.local_state = '名称已确认' if record['confirmed'] else '已收录 · 待确认'
            c.choice.setItemText(0,display)
            c.choice.setCurrentIndex(c.choice.findData(hit.aid) if hit and hit.aid is not None else 0)
            c.origin.setText(f'OCR 匹配 {hit.confidence:.1%}' if hit else '未确认 · 请重截或手动校正')
        self.refresh()
        self.results()
        self.status.setText(f'已识别 {sum(map(bool,hits))}/{len(hits)}    ·    {elapsed:.2f} 秒    ·    {note}')

    def toggle(self):
        n = self.key.currentIndex()
        self.settings.setValue('key',n)
        if not n:
            self.enable.setChecked(False)
        try:
            self.hotkey.set(n if self.enable.isChecked() else 0)
        except RuntimeError as e:
            self.enable.setChecked(False)
            self.error(e)
        self.enable.setText('停止截图快捷键' if self.hotkey.active else '启用离线截图')
        if self.hotkey.active:
            self.status.setText('仅在离线图片前按键一次。未确认国服规则前，请勿局内使用。')

    def nativeEvent(self,kind,message):
        msg = MSG.from_address(int(message))
        if msg.message==0x312 and msg.wParam==812 and self.hotkey.active:
            QTimer.singleShot(0,self.start)
            return True,0
        return super().nativeEvent(kind,message)

    def closeEvent(self,event):
        if self.themes.timer.isActive():
            self.themes.write()
        if self.tray and self.tray.isVisible() and not self.exiting:
            self.hide()
            event.ignore()
            return
        if not self.open_image.isEnabled():
            self.status.setText('请在识别完成后关闭窗口')
            event.ignore()
            return
        if self.job is not None or self.worker.isRunning():
            event.ignore()
            QTimer.singleShot(350,self.close)
            return
        self.local_pool.shutdown(wait=False, cancel_futures=True)
        self.stream.close()
        self.clock.stop()
        self.detail_timer.stop()
        self.hotkey.release()
        self.build_panel.close()
        self.overlay.close()
        if self.tray:
            self.tray.hide()
        event.accept()

