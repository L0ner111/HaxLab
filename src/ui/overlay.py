from PySide6.QtCore import Signal,Qt,QTimer,QRectF
from PySide6.QtGui import QGuiApplication,QPainter,QColor,QFont
from PySide6.QtWidgets import QWidget


class Overlay(QWidget):
    manual_changed = Signal(bool)

    def __init__(self,settings):
        super().__init__(None,Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                         Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.region=None
        self.settings=settings
        self.timer=QTimer(self,singleShot=True)
        self.timer.timeout.connect(self.collapse)
        self.ranking=False
        self.live_cards=False
        self.confirmation = None
        self.manual = False
        self.rows=[]
        self.hero='等待识别'
        self.suspended=False
        self.enabled=False

    def collapse(self):
        self.timer.stop()
        self.ranking=False
        self.live_cards=False
        self.confirmation = None
        self.manual = False
        self.rows=[]
        self.render_state()

    def show_ranking(self,rows,demo,automatic):
        self.demo=demo
        self.timer.stop()
        self.manual = not automatic
        self.live_cards=False
        self.ranking=True
        self.confirmation = None
        self.rows=rows
        self.render_state()

    def expand(self,rows,live=False):
        self.live_cards=live
        self.ranking=False
        self.confirmation = None
        self.rows=rows
        self.timer.stop()
        self.manual = not live
        self.render_state()

    def show_confirmation(self, message):
        self.collapse()
        self.confirmation = message
        self.timer.start(5000)
        self.render_state()

    def render_state(self):
        self.manual_changed.emit(self.manual)
        if self.suspended or not self.enabled or not (self.rows or self.confirmation):
            self.hide()
            return
        area = display_area(self.region)
        n=len(self.rows)
        width,height=n*186+20,120
        if self.confirmation:
            width,height=380,52
        if self.ranking:
            width,height=286,90+len(self.rows)*50
        self.factor=min(self.scale/100,(area.width()-16)/width,(area.height()-16)/height)
        self.resize(round(width*self.factor),round(height*self.factor))
        x=area.left()+round((area.width()-self.width())*self.horizontal/100)
        y=area.top()+round((area.height()-self.height())*self.vertical/100)
        if self.ranking:
            x=area.right()-self.width()-12
            y=max(y,area.top()+min(area.height()//9,area.height()-self.height()))
        self.move(x,y)
        self.update()
        self.show()

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(self.factor,self.factor)
        w,h=self.width()/self.factor,self.height()/self.factor
        p.setPen(QColor('#44536b'))
        p.setBrush(QColor(10,16,27,round(self.opacity*2.55)))
        p.drawRoundedRect(QRectF(1,1,w-2,h-2),12,12)
        def text(x,y,width,height,value,size,color,bold=False):
            font=QFont('Microsoft YaHei UI')
            font.setPixelSize(size)
            font.setBold(bold)
            p.setFont(font)
            p.setPen(QColor(color))
            p.drawText(QRectF(x,y,width,height),Qt.AlignCenter,p.fontMetrics().elidedText(value,Qt.ElideRight,int(width)))
        if self.confirmation:
            text(12,0,w-24,h,self.confirmation,16,'#94e5d4',True)
            return
        if self.ranking:
            text(12,7,w-24,26,'英雄 · 胜率排行',15,'#94e5d4',True)
            text(12,31,w-24,22,'模拟数据' if self.demo else '当前数据快照 / 英雄总体胜率',11,'#b7c7df')
            for i,(name,score,info,best) in enumerate(self.rows):
                y=59+i*50
                color='#ffd681' if best else '#edf3ff'
                if best:
                    p.setBrush(QColor(245,203,114,25))
                    p.setPen(QColor('#5e5138'))
                    p.drawRoundedRect(QRectF(9,y-2,w-18,46),7,7)
                text(13,y,27,24,f'{i+1:02}',12,color,True)
                text(43,y,135,24,name,14,color,True)
                text(181,y,90,24,score,17,color,True)
                text(44,y+24,220,18,info,11,'#b7c7df')
            text(10,h-25,w-20,19,'可用及已选 · 统计不保证单局结果',10,'#b7c7df')
            p.end()
            return
        text(8,2,w-16,32,'◆  HEXLAB    /    '+self.hero,14,'#94e5d4',True)
        for i,(name,score,info,best) in enumerate(self.rows):
            x=10+i*186
            if best:
                p.setBrush(QColor(245,203,114,28))
                p.setPen(QColor('#f5cb72'))
                p.drawRoundedRect(QRectF(x+2,34,182,77),8,8)
            color='#ffd681' if best else '#edf3ff'
            text(x+5,36,176,23,('★ ' if best else '')+f'{i+1}  {name}',14,color,True)
            text(x,58,186,28,score,18,color,True)
            text(x,85,186,22,info,12,'#b7c7df')
        p.end()


def display_area(region):
    area=QGuiApplication.primaryScreen().availableGeometry()
    if region:
        from PySide6.QtCore import QRect
        r=region
        for screen in QGuiApplication.screens():
            geo=screen.geometry()
            k=screen.devicePixelRatio()
            x=geo.x()+round((r['left']-geo.x())/k)
            y=geo.y()+round((r['top']-geo.y())/k)
            box=QRect(x,y,round(r['width']/k),round(r['height']/k))
            if geo.contains(box.center()):
                area=box.intersected(screen.availableGeometry())
                break
    return area
