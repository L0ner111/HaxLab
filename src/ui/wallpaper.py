"""Bounded decoding and deterministic Lab clustering for desktop wallpaper."""
import cv2
import numpy as np
from PySide6.QtCore import QSize, Qt, QRectF
from PySide6.QtGui import QImage, QImageReader, QColor, QPainter


def read_image(path):
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    size = reader.size()
    if not size.isValid() or size.width()*size.height() > 64000000:
        raise ValueError('无法读取图片或图片过大')
    if max(size.width(), size.height()) > 2048:
        reader.setScaledSize(size.scaled(2048, 2048, Qt.KeepAspectRatio))
    image = reader.read()
    if image.isNull():
        raise ValueError(reader.errorString())
    return image.convertToFormat(QImage.Format_RGBA8888)


def pixels(image):
    return np.frombuffer(image.constBits(), np.uint8).reshape(image.height(),image.width(),4)


def extract(image):
    sample = image.scaled(96,96,Qt.KeepAspectRatio,Qt.SmoothTransformation)
    rgba = pixels(sample).reshape(-1,4)
    rgb = rgba[rgba[:,3]>80,:3]
    if not len(rgb):
        raise ValueError('没有可用的颜色')
    data = cv2.cvtColor(rgb[:,None,:],cv2.COLOR_RGB2Lab).reshape(-1,3).astype(np.float32)
    centers = [data.mean(0)]
    for _ in range(5):
        distance = ((data[:,None]-centers)**2).sum(2).min(1)
        if distance.max()<16:
            break
        centers.append(data[distance.argmax()])
    for _ in range(10):
        groups = ((data[:,None]-centers)**2).sum(2).argmin(1)
        centers = [data[groups==i].mean(0) if (groups==i).any() else c for i,c in enumerate(centers)]
    colors = cv2.cvtColor(np.uint8([centers]),cv2.COLOR_Lab2RGB)[0]
    order = np.bincount(groups,minlength=len(colors)).argsort()[::-1]
    hues = []
    for i in order:
        c = QColor(*map(int,colors[i]))
        h = c.hsvHue()
        if c.value()>38 and c.saturation()>33 and all(abs((h-x+180)%360-180)>22 for x in hues):
            hues.append(h)
    a = hues[0] if hues else 212
    b = hues[1] if len(hues)>1 else (a+44)%360
    e = hues[2] if len(hues)>2 else a
    def tone(h,s,v):
        return QColor.fromHsv(h,s,v).name()
    return dict(bg=tone(a,125,24),side=tone(a,115,34),card=tone(a,103,47),
                primary=tone(a,180,124),secondary=tone(b,170,123),accent=tone(e,128,255),
                border=tone(b,90,94),ink=tone(a,15,255),muted=tone(b,42,217))


class Backdrop:
    def __init__(self, image, state):
        self.state = state
        self.image = image
        if state['blur']:
            small = image.scaled(900,900,Qt.KeepAspectRatio,Qt.SmoothTransformation)
            blurred = cv2.GaussianBlur(pixels(small),(0,0),state['blur']/2)
            self.image = QImage(blurred.data,small.width(),small.height(),QImage.Format_RGBA8888).copy()

    def draw(self,p,rect):
        s = self.state
        w,h = self.image.width(),self.image.height()
        scale = max(rect.width()/w,rect.height()/h)*s['zoom']/100
        target = QRectF(rect.x()+(rect.width()-w*scale)*s['x']/100,
                        rect.y()+(rect.height()-h*scale)*s['y']/100,w*scale,h*scale)
        p.save()
        p.setClipRect(rect)
        p.setOpacity(s['opacity']/100)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawImage(target,self.image)
        p.setOpacity(.72)
        p.fillRect(rect,QColor(s['colors']['bg']))
        p.restore()

