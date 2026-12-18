import sys
import ctypes
if __name__=='__main__':
    from src.ui.lifetime import acquire, monitor
    if not acquire():
        sys.exit(0)
from PySide6.QtWidgets import QApplication
from init_db import initialize
from src.ui.window import Window

if __name__=='__main__':
    if hasattr(ctypes.windll.user32,'SetProcessDpiAwarenessContext'):
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    app = QApplication(sys.argv)
    db = initialize()
    from src.adapters.aramhex import install_snapshot, ROOT
    if (ROOT/'latest.json').exists():
        try:
            install_snapshot(db)
        except Exception as exc:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(None,'统计快照加载失败',str(exc))
    window = Window(db,desktop=True)
    monitor(window)
    window.show()
    app.exec()
    db.close()
