"""One WGC session per game window. Only the GUI thread reads or closes it."""
import ctypes
import logging
from ctypes import wintypes as wt
from time import monotonic

import cv2


class GameStream:
    def __init__(self):
        self.key = self.control = self.latest = None
        self.retry_at = 0
        self.closed = False

    def close(self):
        self.key = None
        if self.control is not None:
            try:
                self.control.stop()
            except Exception:
                logging.exception('WGC stop failed')
        self.control = self.latest = None
        self.closed = False
        self.retry_at = 0

    def _start(self, hwnd):
        from windows_capture import WindowsCapture
        capture = WindowsCapture(window_hwnd=hwnd, cursor_capture=False)
        self.updated = monotonic()

        @capture.event
        def on_frame_arrived(frame, control):
            now = monotonic()
            if self.latest is not None and now - self.updated < .05:
                return
            pixels = frame.frame_buffer
            if pixels.size and pixels[::16, ::16, :3].max() >= 10:
                # The mapped texture expires when this callback returns.
                self.latest = (now, cv2.cvtColor(pixels, cv2.COLOR_BGRA2BGR))
                self.updated = now

        @capture.event
        def on_closed():
            self.closed = True

        self.control = capture.start_free_threaded()

    def read(self, region):
        hwnd, width, height = (region[k] for k in ('hwnd', 'width', 'height'))
        key = hwnd, width, height
        now = monotonic()
        if self.key != key or self.closed or (self.control is not None and now - self.updated > 5):
            self.close()
            self.key = key
        if self.control is None and now >= self.retry_at:
            try:
                self._start(hwnd)
            except Exception:
                logging.exception('WGC unavailable; using screenshot fallback')
                self.retry_at = now + 30
        latest = self.latest
        if latest is None or now - latest[0] > 1:
            return None
        frame = latest[1]
        if frame.shape[:2] == (height, width):
            return frame
        # WGC may include the non-client area, excluding invisible resize borders.
        bounds = wt.RECT()
        if ctypes.windll.dwmapi.DwmGetWindowAttribute(wt.HWND(hwnd), 9, ctypes.byref(bounds), ctypes.sizeof(bounds)):
            return None
        x, y = region['left'] - bounds.left, region['top'] - bounds.top
        if x < 0 or y < 0 or x + width > frame.shape[1] or y + height > frame.shape[0]:
            return None
        return frame[y:y+height, x:x+width]
