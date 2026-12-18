import subprocess
import sys
import uuid
from types import SimpleNamespace

from PySide6.QtCore import QObject, QCoreApplication, QEventLoop, QTimer
from src.ui import lifetime as life


def test_single_instance_and_shutdown(monkeypatch):
    # Isolate the test from a real tray instance in this session.
    prefix = uuid.uuid4().hex
    create, event = life.create, life.event
    monkeypatch.setattr(life, 'create', lambda a,b,n: create(a,b,prefix+n))
    monkeypatch.setattr(life, 'event', lambda a,b,c,n: event(a,b,c,prefix+n))
    assert life.acquire()
    subprocess.run([sys.executable, '-c', f'''
from src.ui import lifetime as l
create, event = l.create, l.event
l.create = lambda a,b,n: create(a,b,'{prefix}'+n)
l.event = lambda a,b,c,n: event(a,b,c,'{prefix}'+n)
assert not l.acquire()
'''], check=True, timeout=10)
    from PySide6.QtWidgets import QApplication
    app = QCoreApplication.instance() or QApplication([])
    loop = QEventLoop()
    w = QObject()
    w.exiting = False
    w.job = object()
    seen = []
    w.restore = lambda: (seen.append('show'), life.kernel.SetEvent(life.stop))
    w.watch = SimpleNamespace(setChecked=lambda value: seen.append(value))
    w.worker = SimpleNamespace(isRunning=lambda: False)
    w.open_image = SimpleNamespace(isEnabled=lambda: True)
    w.exit_app = lambda: (seen.append('exit'), loop.quit())
    life.monitor(w)
    QTimer.singleShot(950, loop.quit)
    loop.exec()
    assert seen == ['show', False] and w.exiting
    w.job = None
    QTimer.singleShot(1000, loop.quit)
    loop.exec()
    assert seen[-1] == 'exit'
