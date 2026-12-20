"""Shared visual components. No game state or database dependencies."""
from pathlib import Path

from PySide6.QtCore import Qt,QSize,QRectF,QByteArray
from PySide6.QtGui import QIcon,QPainter,QPixmap,QColor,QPen
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QFrame,QLabel,QHBoxLayout,QVBoxLayout,QCheckBox,
    QListWidget,QListWidgetItem,QWidget,QComboBox)

STYLE='''
QWidget {color:@ink;font:14px "Microsoft YaHei UI";background:transparent}
QWidget#root,QDialog {background:@bg}
QFrame#rail {background:@side;border-right:1px solid @border}
QFrame#footer {background:@side;border-top:1px solid @border}
QFrame#panel {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 @surface,stop:1 @shade);border:1px solid @border;border-radius:13px}
QListWidget {border:none;outline:0}
QListWidget#nav::item {padding:12px 10px;color:@muted;border-radius:10px;margin:3px 0}
QListWidget#nav::item:hover {background:@hover;color:@ink}
QListWidget#nav::item:selected {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 @primary,stop:1 @secondary);border:1px solid @accent;color:@on}
QPushButton,QComboBox,QLineEdit,QSpinBox {background:@side;border:1px solid @border;border-radius:8px;min-height:35px;padding:0 10px;selection-background-color:@primary}
QComboBox {padding-right:23px} QComboBox::drop-down {width:22px;border:none}
QPushButton {background:@hover;color:@ink;padding:0 13px}
QPushButton#quiet {background:transparent;border-color:transparent;text-align:left;color:@muted}
QPushButton:hover,QPushButton#quiet:hover,QComboBox:hover,QSpinBox:hover,QLineEdit:hover {border-color:@accent;background:@hover;color:@ink}
QPushButton#primary,QPushButton:checked {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 @primary,stop:1 @secondary);border:1px solid @accent;color:@on;font-weight:600}
QPushButton#primary:hover,QPushButton:checked:hover {background:@secondary;border-color:@accent}
QPushButton:pressed,QPushButton#primary:pressed,QPushButton#quiet:pressed {background:@secondary;border-color:@accent}
QPushButton:disabled,QPushButton#primary:disabled,QPushButton#quiet:disabled,QComboBox:disabled,QLineEdit:disabled {background:@card;border-color:@border;color:@muted}
QLineEdit:focus,QComboBox:focus,QSpinBox:focus,QPushButton:focus {border-color:@accent}
QComboBox QAbstractItemView,QMenu,QToolTip,QTableWidget {background:@side;border:1px solid @border;color:@ink;selection-background-color:@primary;gridline-color:@border}
QHeaderView::section,QTableCornerButton::section {background:@hover;color:@accent;padding:6px;border:0}
QScrollBar:vertical {width:9px;background:transparent} QScrollBar:horizontal {height:9px;background:transparent}
QScrollBar::handle {background:@border;border-radius:4px;min-height:28px;min-width:28px}
QScrollBar::add-line,QScrollBar::sub-line {width:0;height:0} QScrollBar::add-page,QScrollBar::sub-page {background:transparent}
QCheckBox {spacing:9px} QCheckBox::indicator {width:34px;height:20px}
QFrame#titleBar {background:@side;border-bottom:1px solid @border}
QToolButton {border:none;color:@ink;font-size:17px}
QToolButton:hover {background:@hover} QToolButton:pressed {background:@primary}
QToolButton#closeButton:hover {background:#cb3049;color:white} QToolButton#closeButton:pressed {background:#952438}
QFrame#card,QFrame#rank {background:@surface;border-radius:12px}
QLabel[tone="ink"] {color:@ink} QLabel[tone="muted"] {color:@muted} QLabel[tone="accent"] {color:@accent}
QSlider::groove:horizontal {height:5px;background:@border;border-radius:2px}
QSlider::sub-page:horizontal {background:@primary} QSlider::handle:horizontal {background:@accent;width:14px;margin:-5px 0;border-radius:7px}
'''
PATHS={
 'theme':'M12 3A9 9 0 1 0 12 21Q16 21 14 17T18 13Q23 13 20 7Q17 3 12 3 M7 10H8 M10 6H11 M15 7H16',
 'grid':'M3 3H10V10H3Z M14 3H21V10H14Z M3 14H10V21H3Z M14 14H21V21H14Z',
 'chart':'M3 3V21H22 M8 16V11 M13 16V5 M18 16V8',
 'hud':'M3 4H21V17H3Z M8 21H16 M12 17V21 M7 8H12V12H7Z',
 'data':'M3 4H21V10H3Z M3 14H21V20H3Z M7 7H8 M7 17H8',
 'tray':'M4 14V20H20V14 M12 3V15 M7 10 12 15 17 10',
 'exit':'M12 2V11 M6 5A9 9 0 1 0 18 5',
 'hero':'M12 3A4 4 0 1 0 12.01 3 M4 21V19Q4 14 12 14T20 19V21Z',
 'hex':'M12 2 21 7V17L12 22 3 17V7Z M3 7 12 12 21 7 M12 12V22',
 'key':'M2 5H22V19H2Z M6 9H7 M11 9H12 M16 9H17 M6 12H7 M11 12H12 M16 12H17 M8 15H16',
 'scan':'M3 9V3H9 M15 3H21V9 M21 15V21H15 M9 21H3V15 M3 12H21',
 'photo':'M3 4H21V20H3Z M3 17 9 11 14 16 17 13 21 17 M15 8H16',
 'cup':'M7 3H17V10A5 5 0 0 1 7 10Z M7 5H3Q3 12 7 12 M17 5H21Q21 12 17 12 M12 15V20 M7 21H17',
 'globe':'M12 2A10 10 0 1 0 12.01 2 M2 12H22 M12 2Q3 12 12 22Q21 12 12 2',
 'search':'M10 3A7 7 0 1 0 10.01 3 M15 15 21 21',
 'eye':'M2 12Q12 -3 22 12Q12 27 2 12Z M12 9A3 3 0 1 0 12.01 9'}


def icon(name,color='#70d8ff',size=20):
    if name == "logo":
        return QIcon(str(Path(__file__).resolve().parents[2] / "assets" / "logo.png"))
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="none" stroke="{color}" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" d="{PATHS[name]}"/></svg>'
    pix=QPixmap(size*2,size*2);pix.fill(Qt.transparent)
    painter=QPainter(pix)
    QSvgRenderer(QByteArray(svg.encode())).render(painter)
    painter.end();pix.setDevicePixelRatio(2)
    return QIcon(pix)


def glyph(name,color='accent',size=21):
    lab=QLabel();lab.setFixedSize(size,size)
    lab.symbol = (name,size)
    lab.setPixmap(icon(name,size=size).pixmap(QSize(size,size),2.0))
    return lab


def text(value,size=13,color='muted',bold=False):
    lab=QLabel(value);lab.setTextFormat(Qt.PlainText)
    lab.setProperty('tone',color)
    lab.setStyleSheet(f'font-size:{size}px;font-weight:{600 if bold else 400}')
    return lab


class Combo(QComboBox):
    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(self.palette().windowText().color(),1.6))
        if not self.count() and getattr(self,'empty_hint',None):
            p.drawText(self.rect().adjusted(11,0,-22,0),Qt.AlignVCenter,self.empty_hint)
        x,y=self.width()-15,self.height()//2
        p.drawLine(x-4,y-2,x,y+2);p.drawLine(x,y+2,x+4,y-2);p.end()


class Switch(QCheckBox):
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled():p.setOpacity(.5)
        y=(self.height()-18)/2
        p.setPen(QColor(self.window().property('accent')) if self.hasFocus() or self.underMouse() else Qt.NoPen)
        p.setBrush(QColor(self.window().property('primary' if self.isChecked() else 'border')))
        p.drawRoundedRect(QRectF(1,y,33,18),9,9)
        p.setPen(Qt.NoPen);p.setBrush(QColor('#eef6ff'))
        p.drawEllipse(QRectF(18 if self.isChecked() else 4,y+3,12,12))
        p.setPen(self.palette().windowText().color());p.drawText(self.rect().adjusted(43,0,0,0),Qt.AlignVCenter,self.text());p.end()


def panel(parent,title,symbol,hint='',stretch=0):
    frame=QFrame();frame.setObjectName('panel');parent.addWidget(frame,stretch)
    box=QVBoxLayout(frame);box.setContentsMargins(18,16,18,16);box.setSpacing(14)
    head=QHBoxLayout();head.setSpacing(9);box.addLayout(head)
    head.addWidget(glyph(symbol));head.addWidget(text(title,16,'ink',True));head.addStretch()
    if hint:head.addWidget(text(hint,12))
    return box


def line(box):
    row=QHBoxLayout();row.setSpacing(10);box.addLayout(row);return row


def metrics(box):
    row=line(box);values=[]
    for title,symbol,color in [('游戏版本','logo','accent'),('当前服务器','globe','accent'),('英雄数量','hero','accent'),('海克斯数量','hex','accent')]:
        frame=QFrame();frame.setObjectName('panel');row.addWidget(frame,1)
        inner=QHBoxLayout(frame);inner.setContentsMargins(17,11,17,11);inner.setSpacing(14)
        badge=glyph(symbol,color,26);badge.setFixedSize(45,45);badge.setAlignment(Qt.AlignCenter)
        badge.setProperty("badge",True)
        inner.addWidget(badge);stack=QVBoxLayout();stack.setSpacing(1);inner.addLayout(stack,1)
        stack.addWidget(text(title,12));value=text('',21,'ink',True);stack.addWidget(value);values.append(value)
    return values


class Rankings(QListWidget):
    def __init__(self):
        super().__init__();self.setMinimumHeight(155);self.setSpacing(2)
        self.empty=QWidget(self.viewport());self.empty.setAttribute(Qt.WA_TransparentForMouseEvents)
        box=QVBoxLayout(self.empty);box.setAlignment(Qt.AlignCenter);box.setSpacing(9)
        box.addWidget(glyph('cup','accent',48),0,Qt.AlignCenter)
        box.addWidget(text('等待选人画面',15,'ink',True),0,Qt.AlignCenter)
        box.addWidget(text('自动检测或导入选人截图',12),0,Qt.AlignCenter)
        self.model().modelReset.connect(self.empty.show)
        self.model().rowsInserted.connect(self.empty.hide)

    def resizeEvent(self,event):
        super().resizeEvent(event);self.empty.setGeometry(self.viewport().rect())

    def append_result(self,name,rate,tag,count):
        rank=self.count()+1
        item=QListWidgetItem(f'{rank:02}  {name} [{tag}]  {rate}  ·  {count}',self)
        item.setSizeHint(QSize(0,54));item.setForeground(Qt.transparent);item.setToolTip(item.text())
        row=QFrame()
        row.setObjectName('rank');layout=QHBoxLayout(row);layout.setContentsMargins(9,3,9,3)
        layout.addWidget(text(f'{rank:02}',13,'accent' if rank<=3 else 'muted',True))
        layout.addWidget(glyph('hero','accent',22));col=QVBoxLayout();col.setSpacing(0);layout.addLayout(col,1)
        col.addWidget(text(name,14,'ink',True));col.addWidget(text(tag+' · '+count,11))
        layout.addWidget(text(rate,16,'accent',True));self.setItemWidget(item,row)
