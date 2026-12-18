from pathlib import Path
import cv2
import numpy as np
from src.recognition.scenes import Gate,scene


def test_gate():
    gate=Gate()
    for pattern,kind in [('加载界面*.png','loading'),('海斗*.png','cards')]:
        for path in sorted(Path('..').glob(pattern)):
            item=scene(cv2.imdecode(np.fromfile(path,np.uint8),1))
            assert item and item[0]==kind
            assert not gate.accept(item)
            assert gate.accept(item)
            assert not gate.accept(item)
    assert scene(np.zeros((720,1280,3),np.uint8)) is None


def test_pool():
    from src.ui.window import Window,QApplication
    from src.adapters.aramhex import install_snapshot
    from init_db import initialize
    app=QApplication.instance() or QApplication([])
    db=initialize(':memory:'); install_snapshot(db)
    w=Window(db)
    w.show_pool(['1','10'])
    assert w.ranklist.count()==2
    w.close()


def test_bench_images():
    import pytest
    from src.ui.window import Window,QApplication
    from PySide6.QtCore import QEventLoop,QTimer
    from src.adapters.aramhex import install_snapshot
    from init_db import initialize
    cases=['16','268 28 89 2 34 37 90','147 85 268 61 876 142','234 77 92 29 98 83 555 61 44']
    paths=[Path('..')/f'选人{i}.png' for i in ('',2,3,4)]
    if not all(p.exists() for p in paths):
        pytest.skip('需要选人截图集')
    app=QApplication.instance() or QApplication([])
    db=initialize(':memory:');install_snapshot(db)
    w=Window(db); gate=Gate()
    loop=QEventLoop();w.worker.finished.connect(loop.quit)
    teams=['145 48 901 115 120','59 43 76 25 92','420 79 145 12 800','26 901 69 45 84']
    for path,expected,team,me in zip(paths,cases,teams,[3,4,2,1]):
        frame=cv2.imdecode(np.fromfile(path,np.uint8),1)
        assert not (blocked:=scene(frame,allow_pool=False)) or blocked[0]!='pool'
        item=scene(frame)
        assert item[0]=='pool'
        assert tuple(filter(None,item[1][0]))==tuple(expected.split())
        assert item[1][1:]==(tuple(team.split()),me)
        assert not gate.accept(item) and gate.accept(item) and not gate.accept(item)
        w.start(path=str(path),ranking=True)
        QTimer.singleShot(5000,loop.quit);loop.exec();app.processEvents()
        rows=w.overlay.rows
        assert w.overlay.ranking and len(rows)==w.ranklist.count()==len(expected.split())+5,w.status.text()
        assert sum('本人已选' in r[2] for r in rows)==1
        rates=[float(row[1][:-1]) for row in rows]
        assert rates==sorted(rates,reverse=True)
        print(path,rows[0])
    w.close()
