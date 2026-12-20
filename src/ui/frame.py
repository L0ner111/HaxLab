"""Qt delegates interactive movement and resizing to the window manager."""
from PySide6.QtCore import Qt, QEvent
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QWidget, QFrame, QHBoxLayout, QVBoxLayout, QToolButton, QLabel
from .console import glyph, text


class Title(QFrame):
    def __init__(self, owner):
        super().__init__(owner)
        self.setObjectName('titleBar')
        row = QHBoxLayout(self)
        row.setContentsMargins(16, 0, 0, 0)
        row.setSpacing(0)
        row.addWidget(glyph('logo', size=21))
        row.addWidget(text('   HexLab  ·  海克斯实验室   ', 13, 'ink', True))
        row.addWidget(text('v0.2.6', 12))
        row.addStretch()
        for label in self.findChildren(QLabel):
            label.setAttribute(Qt.WA_TransparentForMouseEvents)
        for name, symbol, tip, action in [('min', '─', '最小化', owner.showMinimized),
                ('maximize', '□', '最大化', self.toggle), ('closeButton', '×', '关闭', owner.close)]:
            button = QToolButton()
            button.setObjectName(name)
            button.setFixedSize(48, 40)
            button.setText(symbol)
            button.setToolTip(tip)
            button.clicked.connect(action)
            row.addWidget(button)
            if name == 'maximize':
                self.maximum = button

    def toggle(self):
        w = self.window()
        w.showNormal() if w.isMaximized() else w.showMaximized()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.toggle()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.window().windowHandle().startSystemMove()


class Grip(QWidget):
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.window().windowHandle().startSystemResize(self.edges)


class DesktopFrame(QWidget):
    backdrop = None

    def __init__(self):
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint | Qt.WindowMinMaxButtonsHint | Qt.WindowSystemMenuHint)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.title = Title(self)
        outer.addWidget(self.title)
        self.shell = QHBoxLayout()
        outer.addLayout(self.shell, 1)
        self.grips = [Grip(self) for _ in range(8)]

    def position_edges(self):
        w, h, d = self.width(), self.height(), 6
        L, R, T, B = Qt.LeftEdge, Qt.RightEdge, Qt.TopEdge, Qt.BottomEdge
        for grip, (edge, cursor, rect) in zip(self.grips, [
                (L, Qt.SizeHorCursor, (0,d,d,h-2*d)), (R, Qt.SizeHorCursor, (w-d,d,d,h-2*d)),
                (T, Qt.SizeVerCursor, (d,0,w-2*d,d)), (B, Qt.SizeVerCursor, (d,h-d,w-2*d,d)),
                (L|T, Qt.SizeFDiagCursor, (0,0,d,d)), (R|B, Qt.SizeFDiagCursor, (w-d,h-d,d,d)),
                (L|B, Qt.SizeBDiagCursor, (0,h-d,d,d)), (R|T, Qt.SizeBDiagCursor, (w-d,0,d,d))]):
            grip.edges = edge
            grip.setCursor(cursor)
            grip.setGeometry(*rect)
            grip.setVisible(not self.isMaximized())
            grip.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.position_edges()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.WindowStateChange and hasattr(self, 'grips'):
            self.title.maximum.setText('❐' if self.isMaximized() else '□')
            self.title.maximum.setToolTip('还原' if self.isMaximized() else '最大化')
            self.position_edges()

    def paintEvent(self, event):
        if self.backdrop:
            painter = QPainter(self)
            self.backdrop.draw(painter, self.rect())
            painter.end()
