from init_db import initialize
from src.ui.window import Window
from PySide6.QtWidgets import QApplication
from time import perf_counter
import os


def test_desktop():
    app = QApplication.instance() or QApplication([])
    w = Window(initialize(':memory:'))
    w.show()
    app.processEvents()
    assert w.cards[1].score.text().endswith('%')
    for term in ['火女','黑暗','anni','法师']:
        w.search.setText(term)
        assert w.hero.currentText()=='安妮'
    w.search.clear()
    start = perf_counter()
    for _ in range(100):
        w.refresh()
    print('refresh ms', (perf_counter()-start)*10)
    if os.getenv('NATIVE_TEST'):
        w.hotkey.set(8)
        w.hotkey.release()
        w.grab().save('docs/preview.png')

    w.cards[0].choice.setCurrentIndex(0)
    assert w.cards[0].score.text()=='—'
    if os.getenv('RUN_OCR'):
        from PySide6.QtCore import QEventLoop, QTimer
        loop = QEventLoop()
        w.worker.finished.connect(loop.quit)
        QTimer.singleShot(30000,loop.quit)
        w.start('assets/sample.png')
        loop.exec()
        app.processEvents()
        assert [card.choice.currentData() for card in w.cards]==list('ABC'), w.status.text()
        assert w.open_image.isEnabled()
    w.close()


def test_game_images():
    from pathlib import Path
    from PySide6.QtCore import QEventLoop, QTimer
    import pytest
    cases = {'海斗.png':'珠光手镯 循环往复 鲨鱼诱饵 急急小子',
             '海斗2.png':'咏叹奏鸣 会心治疗 祖母的辣椒油',
             '海斗3.png':'闪光弹 升级：弯刀 山脉龙魂',
             '海斗4.png':'台风 刃下生风 魔法转物理',
             '海斗5.png':'台风 重量级打击手 灵巧'}
    if not os.getenv('RUN_OCR') or not all((Path('..')/f).exists() for f in cases):
        pytest.skip('本地截图集未启用')
    app = QApplication.instance() or QApplication([])
    w = Window(initialize(':memory:'))
    w.show()
    w.nav.setCurrentRow(1)
    loop = QEventLoop()
    w.worker.finished.connect(loop.quit)
    w.auto.blockSignals(True)
    w.auto.setChecked(True)
    for f,names in list(cases.items())*2:
        QTimer.singleShot(30000,loop.quit)
        w.start(str(Path('..')/f))
        loop.exec()
        app.processEvents()
        actual = [c.choice.currentText() for c in w.pool if c.isVisible()]
        print(f,actual,w.status.text())
        assert actual==names.split()
        assert all(c.score.text()=='—' for c in w.cards)
    from src.ui.library import Library
    lib = Library(w)
    assert len(lib.rows)==15
    assert sum(r['n'] for r in lib.rows)==16
    lib.query.setText('台风')
    assert len(lib.rows)==1 and lib.rows[0]['n']==2
    lib.table.selectRow(0)
    lib.change('确认名称')
    assert lib.rows[0]['confirmed']
    w.close()
