import ctypes
import numpy as np


class ScreenshotService:
    @staticmethod
    def capture(region=None):
        import mss
        with mss.mss() as screen:
            return np.array(screen.grab(region or screen.monitors[1]))[:,:,:3].copy()


class Hotkey:
    def __init__(self, hwnd):
        self.hwnd = ctypes.c_void_p(hwnd)
        self.active = False

    def set(self, number):
        self.release()
        if number:
            self.active = bool(ctypes.windll.user32.RegisterHotKey(self.hwnd, 812, 0x4000, 111+number))
            if not self.active:
                raise RuntimeError('系统无法注册快捷键，请更换按键')

    def release(self):
        if self.active:
            ctypes.windll.user32.UnregisterHotKey(self.hwnd,812)
            self.active = False
from ctypes import wintypes as wt


def client_rect():
    """Physical screen coordinates of the visible client, without OS borders."""
    u=ctypes.windll.user32
    u.FindWindowW.restype=wt.HWND
    u.GetForegroundWindow.restype=wt.HWND
    foreground=u.GetForegroundWindow()
    for title in (None,'League of Legends (TM) Client','League of Legends','英雄联盟'):
        if title is None and foreground_phase()=='other':
            continue
        handle=foreground if title is None else u.FindWindowW(None,title)
        if not handle:
            continue
        hwnd=wt.HWND(handle)
        if not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd):
            continue
        rect,origin=wt.RECT(),wt.POINT()
        if u.GetClientRect(hwnd,ctypes.byref(rect)) and u.ClientToScreen(hwnd,ctypes.byref(origin)):
            if rect.right>=640 and rect.bottom>=360:
                return dict(left=origin.x,top=origin.y,width=rect.right,height=rect.bottom)
    return None


def foreground_phase():
    u=ctypes.windll.user32
    u.GetForegroundWindow.restype=wt.HWND
    hwnd=wt.HWND(u.GetForegroundWindow())
    title,kind=ctypes.create_unicode_buffer(256),ctypes.create_unicode_buffer(128)
    u.GetWindowTextW(hwnd,title,256)
    u.GetClassNameW(hwnd,kind,128)
    if kind.value=='RiotWindowClass' or '(TM) Client' in title.value:
        return 'game'
    if title.value in ('League of Legends','英雄联盟'):
        return 'lobby'
    return 'other'


def game_window():
    # FindWindow also finds minimized windows; focus is not a match boundary.
    find=ctypes.windll.user32.FindWindowW
    find.restype=wt.HWND
    return find('RiotWindowClass',None) or find(None,'League of Legends (TM) Client')
