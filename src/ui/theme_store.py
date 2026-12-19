"""Theme schema, persistence and widget styling; independent of OCR and game settings."""
import json
import re
from pathlib import Path
from PySide6.QtCore import QStandardPaths, QSize
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QLabel, QPushButton
from .console import STYLE, icon

FIELDS = dict(bg='主背景',side='次级背景',card='卡片背景',primary='按钮主色',secondary='按钮辅助色',
              accent='强调色',border='边框',ink='主文字',muted='次级文字')
PRESETS = {name:dict(zip(FIELDS, ('#'+x for x in values.split()))) for name,values in {
    '极夜蓝':'0b1020 10172b 171f38 2265cc 7341dc 39c8ff 30405e e8eeff aab8d6',
    '幻影紫':'100b1e 1b102f 281845 7031bb a02a94 c991ff 52366d f5eaff bfa9db',
    '翡翠绿':'061815 0d2521 11332c 007568 126844 60efbd 29594e e2fff4 a1cbbc',
    '赤焰红':'180c12 25111a 371622 b5273d 992548 ff787b 643443 ffeef0 dcb0b3',
    '冰霜青':'0c1722 122534 193344 08648c 226976 82e8ff 395c72 edfbff afcedf',
    '鎏金黑':'0f0e0c 1b1915 29251f 886124 725024 f2ce88 594a35 fff5e3 d2bfa1'}.items()}
RANGES = dict(opacity=('图片不透明度',0,100,65),blur=('模糊',0,32,4),zoom=('缩放',100,250,110),
              x=('水平位置',0,100,50),y=('垂直位置',0,100,50))
HEX = re.compile(r'#[0-9a-fA-F]{6}')


def defaults():
    return dict(colors=PRESETS['极夜蓝'].copy(),path='',auto=False,**{k:v[-1] for k,v in RANGES.items()})


def validate(raw):
    state = defaults()
    if not isinstance(raw,dict):
        return state
    for k,(_,low,high,_) in RANGES.items():
        if type(raw.get(k)) is int:
            state[k] = min(high,max(low,raw[k]))
    if isinstance(raw.get('colors'),dict):
        for k,v in raw['colors'].items():
            if k in FIELDS and isinstance(v,str) and HEX.fullmatch(v):
                state['colors'][k] = v
    if isinstance(raw.get('path'),str):
        state['path'] = raw['path']
    state['auto'] = raw.get('auto') is True
    return state


class Store:
    def __init__(self,path=None):
        self.path = path or Path(QStandardPaths.writableLocation(QStandardPaths.GenericConfigLocation))/'HexLab'/'themes.json'
        self.current, self.saved = defaults(), {}
        try:
            obj = json.loads(self.path.read_text('utf8'))
            if isinstance(obj,dict) and isinstance(obj.get('saved'),dict):
                self.current = validate(obj.get('current'))
                self.saved = {name:validate(s) for name,s in obj['saved'].items() if name.strip()}
        except (OSError,ValueError):
            pass

    def write(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        tmp = self.path.with_suffix('.tmp')
        tmp.write_text(json.dumps(dict(version=1,current=self.current,saved=self.saved),
                                  ensure_ascii=False,indent=2),'utf8')
        tmp.replace(self.path)


def tokens(c, picture):
    def mix(a,b):
        return QColor(*[(i*3+j)//4 for i,j in zip(QColor(c[a]).getRgb()[:3],QColor(c[b]).getRgb()[:3])]).name()
    def glass(value):
        return '#da'+value[1:] if picture else value
    return dict(c,hover=mix('card','border'),surface=glass(c['card']),shade=glass(mix('card','side')),
                on='#10121a' if QColor(c['primary']).lightness()>155 else '#ffffff')


def apply_style(w, colors):
    values = tokens(colors, bool(w.backdrop))
    for key,value in values.items():
        w.setProperty(key,value)
    w.setStyleSheet(re.sub('@([a-z]+)',lambda m:values[m[1]],STYLE))
    for label in w.findChildren(QLabel):
        if hasattr(label,'symbol'):
            name,size = label.symbol
            label.setPixmap(icon(name,values['accent'],size).pixmap(QSize(size,size),2.0))
            if label.property('badge'):
                label.setStyleSheet('background:#22'+values['accent'][1:]+';border-radius:12px')
    for control in w.findChildren(QPushButton):
        if hasattr(control,'symbol'):
            control.setIcon(icon(control.symbol,values['muted']))
    for i,name in enumerate(('grid','chart','hud','data','theme')):
        w.nav.item(i).setIcon(icon(name,values['ink']))
    for control,name in [(w.preview_button,'eye'),(w.search_icon,'search'),(w.scan_pool,'scan'),(w.pool_image,'photo')]:
        control.setIcon(icon(name,values['accent']))
    for control,name in [(w.open_image,'photo'),(w.loading_button,'scan')]:
        control.setIcon(icon(name,values['on']))
    w.setWindowIcon(icon('logo',values['accent'],32))
    w.build_panel.apply_theme(values)
    if w.tray:
        w.tray.setIcon(w.windowIcon())
    w.update()
