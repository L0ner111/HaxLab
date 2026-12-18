from src.ui.console import icon as make_icon
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QSystemTrayIcon,QMenu


def install_tray(window):
    icon=make_icon('logo',size=32)
    window.setWindowIcon(QIcon(icon))
    if not QSystemTrayIcon.isSystemTrayAvailable():
        return
    tray=QSystemTrayIcon(window.windowIcon(),window)
    window.tray=tray
    tray.setToolTip('HexLab · 海克斯实验室')
    menu=QMenu(window)
    menu.addAction('打开控制中心',window.restore)
    menu.addAction('显示 / 隐藏悬浮窗',window.pin.toggle)
    menu.addAction('下次截英雄',window.next_loading.toggle)
    menu.addAction('启用 / 停止截图快捷键',window.enable.click)
    menu.addAction('开启 / 停止自动检测',window.watch.toggle)
    menu.addSeparator()
    menu.addAction('退出 HexLab',window.exit_app)
    tray.setContextMenu(menu)
    tray.activated.connect(lambda reason: window.restore() if reason==QSystemTrayIcon.Trigger else None)
    tray.show()
    window.to_tray.setEnabled(True)
