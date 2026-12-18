"""Session-scoped Windows handles, released by Windows on process termination."""
import ctypes as c
from ctypes import wintypes as wt

kernel = c.WinDLL('kernel32', use_last_error=True)
create = kernel.CreateMutexW
create.argtypes = [wt.LPVOID, wt.BOOL, wt.LPCWSTR]
create.restype = wt.HANDLE
event = kernel.CreateEventW
event.argtypes = [wt.LPVOID, wt.BOOL, wt.BOOL, wt.LPCWSTR]
event.restype = wt.HANDLE
kernel.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
kernel.SetEvent.argtypes = [wt.HANDLE]


def acquire():
    global lifetime, stop, show
    lifetime = create(None, False, 'HexLab.Desktop.Active')
    duplicate = c.get_last_error() == 183
    stop = event(None, False, False, 'HexLab.Desktop.Stop')
    show = event(None, False, False, 'HexLab.Desktop.Show')
    if not all((lifetime, stop, show)):
        raise c.WinError(c.get_last_error())
    if duplicate:
        kernel.SetEvent(show)
    return not duplicate


def monitor(window):
    from PySide6.QtCore import QTimer
    def check():
        if kernel.WaitForSingleObject(stop, 0) == 0:
            window.watch.setChecked(False)
            window.exiting = True
        if window.exiting:
            if not window.worker.isRunning() and window.job is None and window.open_image.isEnabled():
                window.exit_app()
        elif kernel.WaitForSingleObject(show, 0) == 0:
            window.restore()
    timer = QTimer(window)
    timer.timeout.connect(check)
    timer.start(250)
