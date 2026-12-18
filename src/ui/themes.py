"""Appearance editor. All edits preview live; named themes are independent snapshots."""
from copy import deepcopy
from pathlib import Path
import cv2
from PySide6.QtCore import Qt, QTimer, QRect, QSize
from PySide6.QtGui import QColor, QPainter, QPixmap, QIcon
from PySide6.QtWidgets import (QWidget, QPushButton, QGridLayout, QLineEdit, QSlider,
    QInputDialog, QColorDialog, QFileDialog, QMessageBox, QSizePolicy)
from .console import Combo, Switch, line, panel, text
from .theme_store import Store, PRESETS, RANGES, FIELDS, HEX, defaults, apply_style, tokens
from .wallpaper import Backdrop, extract, read_image


class Preview(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(289,203)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)

    def paintEvent(self,event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        w = self.window()
        c = tokens(w.themes.state['colors'],bool(w.backdrop))
        width, height = self.width(), self.height()
        def box(x,y,d,h,color,label='',tone='ink',radius=6):
            rect = QRect(x,y,d,h)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(c[color]))
            p.drawRoundedRect(rect,radius,radius)
            p.setPen(QColor(c[tone]))
            p.drawText(rect.adjusted(8,0,-2,0),Qt.AlignVCenter,label)
        box(0,0,width,height,'bg')
        if w.backdrop:
            w.backdrop.draw(p,self.rect())
        box(0,0,width,29,'side','◇  HexLab    /    实时预览','accent')
        box(0,30,82,height-56,'side')
        box(4,39,74,28,'primary','控制中心','on')
        box(4,74,74,28,'side','详细分析','muted')
        box(94,43,width-106,46,'surface','英雄胜率     52.36%','accent')
        half = (width-116)//2
        box(94,99,half,30,'side','搜索英雄','muted')
        box(104+half,99,half,30,'side','全部   ⌄')
        box(94,140,half,30,'primary','识别图片','on')
        box(104+half,140,half,30,'card','☑  检测')
        box(0,height-26,width,26,'side','●  运行中     ·     示例数据','muted')
        p.end()


class ThemePage:
    def __init__(self,window,layout):
        self.window = window
        self.store = Store()
        self.timer = QTimer(window,singleShot=True,interval=220)
        self.timer.timeout.connect(self.write)
        presets = panel(layout,'预设主题','theme','点击即切换 · 自动保存')
        row = line(presets)
        self.presets = {}
        for name,c in PRESETS.items():
            button = self.button(row,name,lambda checked=False,n=name:self.preset(n))
            button.setStyleSheet('padding:0 5px')
            button.setCheckable(True)
            pix = QPixmap(30,18)
            p = QPainter(pix)
            for i,key in enumerate(('card','primary','accent')):
                p.fillRect(i*10,0,10,18,QColor(c[key]))
            p.end()
            button.setIcon(QIcon(pix))
            button.setIconSize(pix.size())
            self.presets[name] = button
        row = line(presets)
        self.names = Combo()
        self.names.setMinimumContentsLength(8)
        self.names.setSizeAdjustPolicy(Combo.AdjustToMinimumContentsLengthWithIcon)
        self.names.activated.connect(self.select)
        row.addWidget(self.names,1)
        self.button(row,'另存主题',self.save_as)
        self.rename_button = self.button(row,'重命名',self.rename)
        self.delete_button = self.button(row,'删除',self.delete)
        self.button(row,'恢复默认',lambda:self.load(defaults()))
        self.refresh_names()
        columns = line(layout)
        left = panel(columns,'背景图片','photo',stretch=1)
        right = panel(columns,'实时预览','eye',stretch=1)
        right.addWidget(Preview(),1)
        left.setSpacing(9)
        self.mode = Switch('根据背景图片自动生成主题配色')
        self.mode.toggled.connect(self.set_mode)
        left.addWidget(self.mode)
        row = line(left)
        self.choose = self.button(row,'选择图片',self.pick)
        self.clear = self.button(row,'清除',lambda:self.picture(''))
        self.regenerate = self.button(row,'重新配色',self.generate)
        self.sliders = {}
        for key,(title,low,high,_) in RANGES.items():
            row = line(left)
            field = text(title,12);field.setFixedWidth(80);row.addWidget(field)
            slider = QSlider(Qt.Horizontal);slider.setRange(low,high);row.addWidget(slider,1)
            number = text('',12);number.setFixedWidth(42);row.addWidget(number)
            slider.valueChanged.connect(lambda val,k=key:self.adjust(k,val))
            self.sliders[key] = slider,number
        colors = panel(layout,'自定义配色','theme','点击色块选择颜色，或输入 #RRGGBB')
        grid = QGridLayout();grid.setSpacing(10);colors.addLayout(grid)
        self.fields = {}
        for i,(key,title) in enumerate(FIELDS.items()):
            row,col = i//3,i%3*3
            grid.addWidget(text(title),row,col)
            button = QPushButton();button.setFixedWidth(38);button.setToolTip(title)
            button.clicked.connect(lambda checked=False,k=key:self.color_dialog(k))
            edit = QLineEdit();edit.setMaxLength(7);edit.setMinimumWidth(90)
            edit.textEdited.connect(lambda val,k=key:self.color(k,val))
            edit.editingFinished.connect(lambda k=key:self.fields[k][1].setText(self.state['colors'][k]))
            grid.addWidget(button,row,col+1);grid.addWidget(edit,row,col+2)
            self.fields[key] = button,edit
        row = line(colors)
        self.note = text('',12);self.note.setWordWrap(True);row.addWidget(self.note,1)
        self.button(row,'应用主题',self.commit).setObjectName('primary')
        self.load(self.store.current,False)

    @staticmethod
    def button(row,title,action):
        button = QPushButton(title);button.clicked.connect(action);row.addWidget(button)
        return button

    def load(self,state,save=True):
        self.state = deepcopy(state)
        self.image = None
        self.note.setText('图片 + 手动配色' if not state['auto'] else '自动智能配色')
        if state['path']:
            try:
                self.image = read_image(state['path'])
            except (ValueError,OSError):
                self.note.setText('背景不可用，已使用纯色背景')
                self.state['path'] = ''
        self.mode.blockSignals(True);self.mode.setChecked(state['auto']);self.mode.blockSignals(False)
        for k,(slider,number) in self.sliders.items():
            slider.blockSignals(True);slider.setValue(state[k]);slider.blockSignals(False)
            number.setText(str(state[k])+('' if k=='blur' else '%'))
        self.render(True,save)

    def render(self,rebuild=False,save=True):
        w = self.window
        active = self.image is not None
        if rebuild:
            w.backdrop = Backdrop(self.image,self.state) if active else None
        for slider,_ in self.sliders.values():
            slider.setEnabled(active)
        self.clear.setEnabled(active);self.regenerate.setEnabled(active)
        self.choose.setText('更换图片' if active else '选择图片')
        self.choose.setToolTip(self.state['path'])
        c = self.state['colors']
        for name,button in self.presets.items():
            button.setChecked(PRESETS[name]==c)
        for k,(button,edit) in self.fields.items():
            button.setStyleSheet(f'background:{c[k]};padding:0')
            if edit.text()!=c[k]:
                edit.setText(c[k])
        apply_style(w,c)
        if save:
            self.timer.start()

    def preset(self,name):
        self.state['colors'] = PRESETS[name].copy()
        self.mode.setChecked(False)
        self.render()

    def adjust(self,k,value):
        self.state[k] = value
        self.sliders[k][1].setText(str(value)+('' if k=='blur' else '%'))
        if k=='blur' and self.image is not None:
            self.window.backdrop = Backdrop(self.image,self.state)
        self.window.update();self.timer.start()

    def set_mode(self,auto):
        self.state['auto'] = auto
        self.note.setText('自动智能配色' if auto else '图片 + 手动配色')
        if auto and self.image is not None:
            self.generate()
        self.timer.start()

    def pick(self):
        path,_ = QFileDialog.getOpenFileName(self.window,'选择背景图片','','图片 (*.jpg *.jpeg *.png *.webp)')
        if path:
            self.picture(path)

    def picture(self,path):
        try:
            self.image = read_image(path) if path else None
        except (ValueError,OSError):
            self.note.setText('无法打开图片，已保留原背景和配色');return
        self.state['path'] = path
        self.note.setText(Path(path).name[:32] if path else '已清除背景')
        if path and self.state['auto']:
            self.generate(rebuild=True)
        else:
            self.render(True)

    def generate(self,checked=False,rebuild=False):
        try:
            self.state['colors'] = extract(self.image)
            self.note.setText('已从图片生成配色，可继续微调')
        except (cv2.error,ValueError,ArithmeticError):
            self.note.setText('无法提取配色，已保留原主题')
        self.render(rebuild)

    def color_dialog(self,k):
        dialog = QColorDialog(QColor(self.state['colors'][k]),self.window)
        dialog.setOption(QColorDialog.DontUseNativeDialog)
        original = deepcopy(self.state)
        dialog.currentColorChanged.connect(lambda c:self.color(k,c.name()))
        if not dialog.exec():
            self.load(original)
        dialog.deleteLater()

    def color(self,k,value):
        if HEX.fullmatch(value):
            self.state['colors'][k] = value
            self.mode.setChecked(False)
            self.render()

    def refresh_names(self,name=''):
        self.names.clear();self.names.addItem('我的主题');self.names.addItems(list(self.store.saved))
        self.names.setCurrentIndex(self.names.findText(name) if name else 0)
        self.rename_button.setEnabled(bool(name));self.delete_button.setEnabled(bool(name))

    def select(self,index):
        name = self.names.itemText(index) if index else ''
        self.refresh_names(name)
        if name:
            self.load(self.store.saved[name])

    def ask(self,old=''):
        name,ok = QInputDialog.getText(self.window,'自定义主题','主题名称',text=old)
        name = name.strip()
        if ok and name and name!=old:
            if len(name)<=32 and name not in self.store.saved and name!='我的主题':
                return name
            self.note.setText('名称重复或超过 32 个字符')

    def save_as(self):
        name = self.ask()
        if name:
            self.store.saved[name] = deepcopy(self.state)
            self.refresh_names(name);self.commit()

    def rename(self):
        old = self.names.currentText();name = self.ask(old)
        if name:
            self.store.saved[name] = self.store.saved.pop(old)
            self.refresh_names(name);self.commit()

    def delete(self):
        name = self.names.currentText()
        if QMessageBox.question(self.window,'删除主题',f'删除「{name}」？当前外观会保留。') == QMessageBox.Yes:
            del self.store.saved[name]
            self.refresh_names();self.commit()

    def commit(self):
        self.note.setText('已应用并保存')
        self.write()

    def write(self):
        self.timer.stop()
        self.store.current = deepcopy(self.state)
        try:
            self.store.write()
        except OSError:
            self.note.setText('写入失败，请检查配置目录权限')
