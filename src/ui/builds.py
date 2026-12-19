from PySide6.QtCore import Qt, QPoint, QRectF, QSize
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLayout, QButtonGroup, QFrame

from src.ui.console import icon
from src.ui.theme_store import defaults, tokens
from src.ui.overlay import display_area
from src.recommendation.advice import routes_for

GOLD = '#ffcf77'
WIDTH = 384


def painter(widget):
    brush = QPainter(widget)
    brush.setRenderHint(QPainter.Antialiasing)
    return brush


def box(p, rect, radius, fill, border=None):
    p.setPen(QPen(QColor(border), 1) if border else Qt.NoPen)
    p.setBrush(QColor(fill))
    p.drawRoundedRect(rect, radius, radius)


def label(p, rect, text, size, color, bold=False, align=Qt.AlignLeft, mono=False):
    font = QFont('Consolas' if mono else 'Microsoft YaHei UI')
    font.setBold(bold)
    font.setPixelSize(size)
    p.setFont(font)
    while size > 10 and p.fontMetrics().horizontalAdvance(text) > rect.width():
        size -= 1
        font.setPixelSize(size)
        p.setFont(font)
    p.setPen(QColor(color))
    p.drawText(rect, align | Qt.AlignVCenter, text)


class RouteCard(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedWidth(WIDTH)
        self.set_route(None, [])

    def set_route(self, route, augments):
        self.route = route
        self.augments = augments
        self.setFixedHeight(137 if route else 42)
        self.setAccessibleName(self.text())
        self.update()

    def text(self):
        if not self.route:
            return '暂无该英雄的流派配置'
        return '\n'.join([self.route.items, self.route.reason, '、'.join(self.augments) or '暂无匹配数据'])

    def chips(self, p, words, y, equipment=False):
        gap = 21 if equipment else 6
        available = WIDTH - 26 - gap * (len(words) - 1)
        units = sum(map(len, words))
        padding = min(16, max(4, (available - 13 * units) / len(words)))
        scale = min(13.5, (available - padding * len(words)) / units)
        x = 13
        for i, word in enumerate(words):
            if i and equipment:
                label(p, QRectF(x - gap, y, gap, 26), '→', 14, self.colors['accent'], align=Qt.AlignCenter)
            width = len(word) * scale + padding
            rect = QRectF(x, y, width, 26)
            box(p, rect, 6 if equipment else 13, self.colors['side'] if equipment else self.colors['hover'],
                self.colors['border'] if equipment else None)
            label(p, rect.adjusted(2, 0, -2, 0), word, 13 if equipment else 12,
                  self.colors['accent'] if equipment else self.colors['ink'], equipment, Qt.AlignCenter)
            x += width + gap

    def paintEvent(self, event):
        with painter(self) as p:
            box(p, QRectF(1, 1, WIDTH - 2, self.height() - 2), 12, self.colors['card'], self.colors['border'])
            if not self.route:
                label(p, QRectF(14, 0, 350, 42), self.text(), size=13, color=self.colors['muted'])
                return
            self.chips(p, self.route.items.split(), 13, True)
            label(p, QRectF(14, 44, 356, 21), self.route.reason, 12, self.colors['muted'])
            p.setPen(QColor(self.colors['border']))
            p.drawLine(14, 70, 369, 70)
            label(p, QRectF(14, 74, 356, 21), '推荐海克斯  ·  机制搭配', 12, self.colors['ink'], True)
            if self.augments:
                self.chips(p, self.augments, 99)
            else:
                label(p, QRectF(14, 99, 356, 26), '暂无匹配数据', 12, self.colors['muted'])


class WinRates(QWidget):
    def __init__(self, title, grid=False):
        super().__init__()
        self.title = title
        self.grid = grid
        self.setFixedWidth(WIDTH)
        self.set_rows([])

    def set_rows(self, rows):
        values = []
        for row in rows:
            name, _, percent = row.strip().rpartition(' ')
            if not name or not percent.endswith('%'):
                continue
            try:
                rate = float(percent[:-1])
            except ValueError:
                continue
            if 0 <= rate <= 100:
                values.append((name.strip(), rate))
        values.sort(key=lambda pair: pair[1], reverse=True)
        self.rows = values[:2 if self.grid else 3]
        height = 54 if self.grid else 40 * len(self.rows)
        self.setFixedHeight(29 + (height if self.rows else 24))
        self.setAccessibleName(self.title + '\n' + self.text())
        self.update()

    def text(self):
        return '\n'.join(f'{name} {rate:.1f}%' for name, rate in self.rows) or '暂无推荐'

    def paintEvent(self, event):
        with painter(self) as p:
            box(p, QRectF(1, 5, 3, 13), 1.5, self.colors['accent'])
            label(p, QRectF(12, 0, 350, 23), self.title, 14, self.colors['ink'], True)
            if not self.rows:
                label(p, QRectF(12, 29, 350, 24), '暂无推荐', 12, self.colors['muted'])
            for i, (name, rate) in enumerate(self.rows):
                best = not self.grid and i == 0
                color = GOLD if best else self.colors['accent']
                if self.grid:
                    x, y, width = i * 197 + 10, 37, 167
                    box(p, QRectF(x - 9, 30, 185, 52), 9, self.colors['card'], self.colors['border'])
                else:
                    x, y, width = 28, 29 + i * 40, WIDTH - 29
                    rank = QRectF(1, y + 1, 19, 19)
                    box(p, rank, 5, '#473924' if best else self.colors['hover'])
                    label(p, rank, str(i + 1), 13, GOLD if best else self.colors['muted'], True, Qt.AlignCenter, True)
                label(p, QRectF(x, y, width - 60, 22), name, 13, self.colors['ink'])
                label(p, QRectF(x + width - 58, y, 58, 22), f'{rate:.1f}%', 16,
                      color, True, Qt.AlignRight, True)
                box(p, QRectF(x, y + 28, width, 3), 1.5, self.colors['border'])
                box(p, QRectF(x, y + 28, width * rate / 100, 3), 1.5, color)


class BuildPanel(QWidget):
    def __init__(self, settings):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.settings = settings
        self.offset = settings.value('build/offset', QPoint(16, 16), type=QPoint)
        self.region = None
        self.drag = None
        self.hero = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSizeConstraint(QLayout.SetFixedSize)
        layout.setSpacing(13)
        header = QHBoxLayout()
        header.setSpacing(9)
        self.logo = QLabel()
        self.logo.setFixedSize(32, 32)
        header.addWidget(self.logo)
        self.title = QLabel(objectName='hero')
        self.title.setCursor(Qt.SizeAllCursor)
        header.addWidget(self.title)
        header.addWidget(QLabel('海克斯实验室', objectName='mode'))
        header.addStretch()
        self.toggle = QPushButton(objectName='toggle')
        self.toggle.setFixedSize(59, 26)
        self.toggle.clicked.connect(self.fold)
        header.addWidget(self.toggle)
        layout.addLayout(header)
        self.body = QWidget()
        content = QVBoxLayout(self.body)
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(13)
        self.tabs = QButtonGroup(self)
        self.track = QFrame(objectName='track')
        row = QHBoxLayout(self.track)
        row.setContentsMargins(3, 3, 3, 3)
        row.setSpacing(3)
        for index in range(3):
            button = QPushButton()
            button.setFixedHeight(30)
            button.setCheckable(True)
            self.tabs.addButton(button, index)
            row.addWidget(button, 1)
        self.tabs.idClicked.connect(self.select_route)
        self.summary = RouteCard()
        self.builds = WinRates('英雄统计  ·  核心三件套胜率')
        self.weapons = WinRates('命运之武器  ·  首件胜率', grid=True)
        for section in (self.track, self.summary, self.builds, self.weapons):
            content.addWidget(section)
        layout.addWidget(self.body)
        self.folded = settings.value('build/folded', False, type=bool)
        self.apply_theme(tokens(defaults()['colors'], False))
        self.render()

    def apply_theme(self, colors):
        self.colors = colors
        self.logo.setPixmap(icon('logo', colors['accent'], 32).pixmap(QSize(32, 32), 2.0))
        self.setStyleSheet("""
            QLabel, QPushButton { color:%(ink)s; font:13px 'Microsoft YaHei UI'; background:transparent; }
            QLabel#hero { font-size:17px; font-weight:bold; }
            QLabel#mode { color:%(muted)s; font-size:11px; }
            QFrame#track { background:%(bg)s; border:1px solid %(border)s; border-radius:19px; }
            QPushButton { color:%(muted)s; border:1px solid transparent; border-radius:15px; }
            QPushButton:hover { background:%(hover)s; color:%(ink)s; }
            QPushButton:checked { background:%(primary)s; border-color:%(accent)s; color:%(on)s; font-weight:bold; }
            QPushButton#toggle { border:1px solid %(border)s; font-size:12px; border-radius:12px; }
        """ % colors)
        for section in (self.summary, self.builds, self.weapons):
            section.colors = colors
            section.update()
        self.update()

    def paintEvent(self, event):
        with painter(self) as p:
            card = QRectF(self.rect()).adjusted(8, 8, -8, -8)
            for margin in range(7, 0, -1):
                box(p, card.adjusted(-margin, -margin, margin, margin), 17 + margin, '#09000915')
            gradient = QLinearGradient(card.topLeft(), card.bottomRight())
            for stop, key in ((0, 'card'), (0.45, 'side'), (1, 'bg')):
                color = QColor(self.colors[key])
                color.setAlpha(240)
                gradient.setColorAt(stop, color)
            p.setBrush(gradient)
            p.setPen(QPen(QColor(self.colors['border']), 1))
            p.drawRoundedRect(card, 17, 17)

    def reset_route(self):
        self.hero = None

    def present(self, hero, builds, weapons, region, names=()):
        index = self.tabs.checkedId() if self.hero == hero else 0
        self.hero = hero
        self.title.setText(hero + ' · 出装')
        self.routes = routes_for(hero)
        self.names = set(names)
        self.track.setVisible(bool(self.routes))
        for i, button in enumerate(self.tabs.buttons()):
            button.setVisible(i < len(self.routes))
            if i < len(self.routes):
                button.setText(self.routes[i].name)
        self.builds.set_rows((builds or '').splitlines())
        self.weapons.set_rows((weapons or '').split('    '))
        self.region = region
        self.select_route(index)
        self.show()

    def select_route(self, index):
        if self.routes:
            self.tabs.button(index).setChecked(True)
            route = self.routes[index]
            matches = [name for name in route.augments.split() if name in self.names]
            self.summary.set_route(route, matches[:3])
        else:
            self.summary.set_route(None, [])
        self.render()

    def fold(self):
        self.folded = not self.folded
        self.settings.setValue('build/folded', self.folded)
        self.render()

    def render(self):
        self.toggle.setText('展开' if self.folded else '收起')
        self.body.setVisible(not self.folded)
        self.layout().activate()
        self.adjustSize()
        self.place(self.region)

    def place(self, region):
        self.region = region
        area = display_area(region)
        x = max(0, min(self.offset.x(), area.width() - self.width()))
        y = max(0, min(self.offset.y(), area.height() - self.height()))
        self.move(area.topLeft() + QPoint(x, y))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event):
        if self.drag is not None:
            self.offset = event.globalPosition().toPoint() - self.drag - display_area(self.region).topLeft()
            self.place(self.region)

    def mouseReleaseEvent(self, event):
        if self.drag is not None:
            self.drag = None
            self.offset = self.pos() - display_area(self.region).topLeft()
            self.settings.setValue('build/offset', self.offset)
