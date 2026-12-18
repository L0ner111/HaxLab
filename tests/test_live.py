import os
from pathlib import Path
from time import perf_counter
import cv2
import numpy as np
import pytest
from PySide6.QtCore import QEventLoop,QTimer
from init_db import initialize
from src.ui import window
from src.adapters.aramhex import install_snapshot
from src.recognition.scenes import scene,Gate


def test_match(monkeypatch):
    app=window.QApplication.instance() or window.QApplication([])
    db=initialize(':memory:');install_snapshot(db)
    w=window.Window(db)
    state=[9,'game',1]
    monkeypatch.setattr(window,'game_window',lambda:state[0])
    monkeypatch.setattr(window,'foreground_phase',lambda:state[1])
    monkeypatch.setattr(window,'perf_counter',lambda:state[2])
    a,b=list(w.directory)[:2]
    w.worker.path='offline.png'
    w.choose_loading(([a],a))
    assert not w.locked
    w.worker.path=None
    w.choose_loading(([a],a))
    state[1]='other'
    w.check_match();w.load();w.choose_loading(([b],b))
    assert w.locked==w.hero.currentData()==a
    state[0]=None
    w.check_match();state[2]+=3;w.check_match()
    assert w.locked==a
    state[2]+=3;w.check_match()
    assert not w.locked and w.hero.currentData() is None
    w.choose_loading(([b],b))
    assert w.locked==b
    w.close()


@pytest.mark.skipif(not os.getenv('RUN_OCR'),reason='本机模型')
def test_live():
    paths=sorted(Path('..').glob('海斗*.png'))
    if len(paths)!=8:
        pytest.skip('需要截图')
    app=window.QApplication.instance() or window.QApplication([])
    db=initialize(':memory:');install_snapshot(db)
    w=window.Window(db);w.auto.blockSignals(True);w.auto.setChecked(True)
    w.hero.setCurrentIndex(0)
    loop=QEventLoop();w.worker.finished.connect(loop.quit)
    timer=QTimer(singleShot=True);timer.timeout.connect(loop.quit)
    def wait():
        timer.start(30000);loop.exec();timer.stop();app.processEvents()
        assert not w.worker.isRunning() and w.open_image.isEnabled()
    w.background('warm');wait()
    frames=[cv2.imdecode(np.fromfile(p,np.uint8),1) for p in paths]
    mixed=frames[-1].copy();width=mixed.shape[1]
    mixed[:,width*2//5:width*3//5]=frames[-2][:,width*2//5:width*3//5]
    expected=['珠光手镯 循环往复 鲨鱼诱饵 急急小子','咏叹奏鸣 会心治疗 祖母的辣椒油','闪光弹 升级：弯刀 山脉龙魂','台风 刃下生风 魔法转物理','台风 重量级打击手 灵巧','面包和黄油 杀戮时间到了 基石法师','穿针引线 星界躯体 急急小子','无休回复 易损 魔鬼之舞','无休回复 星界躯体 魔鬼之舞']
    gate=Gate()
    for f,names in zip(frames+[mixed],expected):
        t=perf_counter();item=scene(f,False,False)
        assert not gate.accept(item) and gate.accept(scene(f,False,False))
        w.start(frame=f,layout=item[1]);wait()
        print(round(perf_counter()-t,3),w.worker.changed,w.overlay.rows)
        assert [window.clean(r[0]) for r in w.overlay.rows]==list(map(window.clean,names.split()))
    assert w.worker.changed==[1]
    w.background('detail');wait()
    assert db.execute("select count(*) from card_text where effect!=''").fetchone()[0]
    w.close()


def test_overlay_scene_exit(monkeypatch):
    app=window.QApplication.instance() or window.QApplication([])
    w=window.Window(initialize(':memory:'))
    hud=w.overlay
    hud.enabled=True
    hud.collapse()
    assert hud.isHidden()
    monkeypatch.setattr(w,'locate',lambda:dict(width=1280,height=720))
    monkeypatch.setattr(window,'foreground_phase',lambda:'game')
    monkeypatch.setattr(window.ScreenshotService,'capture',lambda region:None)
    monkeypatch.setattr(window,'scene',lambda *a,**kw:None)
    rows=[('A','50%','',True)]
    hud.expand(rows,live=True)
    w.poll_scene()
    assert hud.isVisible()
    w.poll_scene()
    assert hud.isHidden() and not hud.timer.isActive() and not hud.rows
    hud.expand(rows)
    w.poll_scene()
    assert hud.isVisible()
    w.close()
