from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage,QColor
from PySide6.QtWidgets import QApplication,QToolButton,QMessageBox
from src.ui import themes
from src.ui.theme_store import Store,PRESETS,defaults
from src.ui.window import Window
from init_db import initialize


def test_theme_window(tmp_path,monkeypatch):
    app = QApplication.instance() or QApplication([])
    path = tmp_path/'themes.json'
    monkeypatch.setattr(themes,'Store',lambda:Store(path))
    w = Window(initialize(':memory:'))
    w.show();w.nav.setCurrentRow(4);app.processEvents()
    assert w.windowFlags() & Qt.FramelessWindowHint
    assert len(w.grips)==8 and all(g.isVisible() for g in w.grips)
    w.title.maximum.click();app.processEvents()
    assert w.isMaximized() and not any(g.isVisible() for g in w.grips)
    w.title.maximum.click();app.processEvents()
    assert not w.isMaximized()
    w.title.findChild(QToolButton,'min').click();app.processEvents()
    assert w.isMinimized()
    w.restore();app.processEvents()
    t = w.themes
    for name,c in PRESETS.items():
        t.presets[name].click();app.processEvents()
        assert w.property('accent')==c['accent'] and c['card'] in w.styleSheet()
    t.mode.setChecked(True)
    image = QImage(80,60,QImage.Format_RGBA8888)
    for ext in ('jpg','jpeg','png','webp'):
        file = tmp_path/('背景.'+ext)
        image.fill(QColor('#fa2010'));assert image.save(str(file))
        t.picture(str(file));app.processEvents()
        assert w.backdrop and QColor(t.state['colors']['bg']).value()<40
        assert QColor(t.state['colors']['accent']).red()>220
    colors=t.state['colors'].copy()
    image.fill(Qt.transparent);blank=tmp_path/'blank.png';image.save(str(blank))
    t.picture(str(blank));assert t.state['colors']==colors
    t.clear.click();assert w.backdrop is None
    t.mode.setChecked(False);t.picture(str(file));assert t.state['colors']==colors
    for slider,_ in t.sliders.values():
        slider.setValue(slider.maximum())
    t.color('accent','#fc6789');assert w.property('accent')=='#fc6789'
    names=iter(['first','second','renamed'])
    monkeypatch.setattr(t,'ask',lambda *args:next(names))
    t.save_as();t.preset('幻影紫');t.save_as();t.rename()
    assert set(t.store.saved)=={'first','renamed'}
    monkeypatch.setattr(QMessageBox,'question',lambda *a:QMessageBox.Yes)
    t.delete();t.select(1);assert w.property('accent')=='#fc6789'
    for i in range(5):
        w.nav.setCurrentRow(i);app.processEvents();assert not w.grab().isNull()
    w.title.findChild(QToolButton,'closeButton').click();app.processEvents()
    assert not w.isVisible() and path.stat().st_size<5000
    w2=Window(initialize(':memory:'))
    assert w2.backdrop and w2.themes.state==t.state
    file.unlink();w2.themes.load(t.state)
    assert not w2.backdrop and w2.property('accent')=='#fc6789'
    w2.close()


def test_invalid_config(tmp_path):
    path=tmp_path/'themes.json';path.write_text('{')
    assert Store(path).current==defaults()
