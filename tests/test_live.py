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
    assert w.locked == w.hero.currentData() == a
    assert not w.hero.isEnabled()
    w.release_hero()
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
def test_live(monkeypatch):
    paths=[Path('..') / f'海斗{i}.png' for i in ('',2,3,4,5,6,7,8)]
    if not all(p.exists() for p in paths):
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
    gate=w.gate
    monkeypatch.setattr(w, 'locate', lambda: {'width': 1280, 'height': 720})
    monkeypatch.setattr(window.ScreenshotService, 'capture', lambda region: f)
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
    monkeypatch.setattr(window, 'game_window', lambda: None)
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


def test_short_loading(monkeypatch):
    app = window.QApplication.instance() or window.QApplication([])
    db = initialize(':memory:')
    install_snapshot(db)
    w = window.Window(db)
    title = np.zeros((111, 990, 3), np.uint8)
    frames = iter([('loading', title), ('loading', title)])
    calls = []
    monkeypatch.setattr(window, 'game_window', lambda: None)
    monkeypatch.setattr(w, 'locate', lambda: dict(width=1280, height=720))
    monkeypatch.setattr(window, 'foreground_phase', lambda: 'game')
    monkeypatch.setattr(window.ScreenshotService, 'capture', lambda region: None)
    monkeypatch.setattr(window, 'scene', lambda *args, **kwargs: next(frames))
    monkeypatch.setattr(window, 'perf_counter', lambda: 10)
    monkeypatch.setattr(w, 'start', lambda **kwargs: calls.append(kwargs))
    w.poll_scene()
    assert len(calls) == 1 and calls[0]['frame'] is title
    w.auto_frame = True
    w.choose_loading(([], None))
    assert w.loading_retry_at == 10.25
    w.worker.task = 'warm'
    w.open_image.setEnabled(False)
    w.poll_scene()
    assert len(calls) == 1 and w.pending_title[1] is title
    w.unlock()
    monkeypatch.setattr(window, 'perf_counter', lambda: 10.3)
    w.poll_scene()
    assert len(calls) == 2 and calls[1]['loading'] and calls[1]['frame'] is title
    assert w.pending_title is None
    w.close()


def test_idle_and_lobby_skip_game_ocr(monkeypatch):
    app = window.QApplication.instance() or window.QApplication([])
    w = window.Window(initialize(':memory:'))
    calls = []
    monkeypatch.setattr(w, 'start', lambda **kwargs: calls.append(kwargs))
    monkeypatch.setattr(window, 'game_window', lambda: None)
    monkeypatch.setattr(window, 'foreground_phase', lambda: 'other')
    monkeypatch.setattr(window, 'perf_counter', lambda: 10)
    monkeypatch.setattr(w, 'locate', lambda: None)
    captures = []
    monkeypatch.setattr(window.ScreenshotService, 'capture', lambda region: captures.append(region))
    monkeypatch.setattr('src.recognition.scenes.candidates', lambda frame: ((), (), -1))
    w.pending_title = (9, object())
    status = w.status.text()
    w.poll_scene()
    assert w.pending_title is None and not captures
    monkeypatch.setattr(w, 'locate', lambda: {'hwnd': 42})
    for _ in range(3):
        w.poll_scene()
    assert len(captures) == 3 and not calls
    assert w.status.text() == status
    w.close()


def test_minimized_loading_retry_and_new_window(monkeypatch):
    app = window.QApplication.instance() or window.QApplication([])
    w = window.Window(initialize(':memory:'))
    monkeypatch.setattr(w.follow, 'isChecked', lambda: True)
    monkeypatch.setattr(window, 'game_window', lambda: 42)
    monkeypatch.setattr(w, 'locate', lambda: None)
    monkeypatch.setattr(window, 'perf_counter', lambda: 20)
    calls = []
    monkeypatch.setattr(w, 'start', lambda **kw: calls.append(kw['frame']))
    w.match_hwnd = 42
    w.pending_title = (10, 'new')
    w.titles.append((9, 'old'))
    w.poll_scene()
    assert calls == ['new'] and w.pending_title == (9, 'old')
    monkeypatch.setattr(window, 'game_window', lambda: 43)
    w.poll_scene()
    assert calls == ['new'] and w.pending_title is None
    w.close()


def test_local_without_frames(monkeypatch):
    from concurrent.futures import Future
    from src.recognition.local_game import own_champion
    app = window.QApplication.instance() or window.QApplication([])
    db = initialize(':memory:')
    install_snapshot(db)
    w = window.Window(db)
    name, cid, _ = w.heroes[0]
    data = dict(activePlayer=dict(riotId='me#1'), allPlayers=[dict(riotId='x',championName='other'),dict(riotId='me#1',championName=name)])
    assert own_champion(data) == name
    assert not own_champion(dict(activePlayer={},allPlayers=data['allPlayers']))
    monkeypatch.setattr(w.watch,'isChecked',lambda:True)
    monkeypatch.setattr(window,'game_window',lambda:42)
    result = Future()
    result.set_result(w.directory[cid][1])
    w.lookup_job = (42, result)
    w.poll_local()
    assert w.locked == cid
    w.release_hero()
    w.poll_local()
    assert not w.locked and not w.lookup_job
    w.close()
