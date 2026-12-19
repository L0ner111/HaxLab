import ctypes
import numpy as np


class ScreenshotService:
    @staticmethod
    def capture(region=None):
        if region and region.get('hwnd'):
            hwnd = region['hwnd']
            if hwnd != ctypes.windll.user32.GetForegroundWindow():
                return capture_background(hwnd, region)
            region = {k: region[k] for k in ('left','top','width','height')}
        import mss
        with mss.mss() as screen:
            return np.array(screen.grab(region or screen.monitors[1]))[:,:,:3].copy()


def capture_background(hwnd, region):
    from PIL import ImageGrab
    import cv2
    image = ImageGrab.grab(window=hwnd)
    width, height = region['width'], region['height']
    if image.size != (width, height):
        bounds = wt.RECT()
        if not ctypes.windll.user32.GetWindowRect(wt.HWND(hwnd), ctypes.byref(bounds)):
            raise ctypes.WinError()
        x = region['left'] - bounds.left
        y = region['top'] - bounds.top
        if x < 0 or y < 0 or x + width > image.width or y + height > image.height:
            raise RuntimeError('窗口尺寸变化，等待重新捕获')
        image = image.crop((x, y, x + width, y + height))
    frame = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
    if frame[::16, ::16].max() < 10:
        raise RuntimeError('后台窗口未提供画面，请恢复游戏窗口')
    return frame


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
    game = game_window()
    if game:
        return window_region(game)
    foreground=u.GetForegroundWindow()
    for title in (None,'League of Legends (TM) Client','League of Legends','英雄联盟'):
        if title is None and foreground_phase()=='other':
            continue
        handle=foreground if title is None else u.FindWindowW(None,title)
        if not handle:
            continue
        region = window_region(handle)
        if region:
            return region
    return None


def window_region(handle):
    u = ctypes.windll.user32
    hwnd = wt.HWND(handle)
    if not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd):
        return None
    rect, origin = wt.RECT(), wt.POINT()
    if u.GetClientRect(hwnd, ctypes.byref(rect)) and u.ClientToScreen(hwnd, ctypes.byref(origin)):
        if rect.right >= 640 and rect.bottom >= 360:
            return dict(hwnd=handle, left=origin.x, top=origin.y, width=rect.right, height=rect.bottom)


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
