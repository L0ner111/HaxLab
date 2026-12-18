from PySide6.QtCore import Qt, QPoint
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLayout
from src.ui.overlay import display_area


from PySide6.QtWidgets import QDialog, QDialogButtonBox, QComboBox
from src.recommendation.advice import advice


class BuildPanel(QWidget):
    def __init__(self, settings):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.settings = settings
        self.offset = settings.value('build/offset', QPoint(16, 16), type=QPoint)
        self.region = None
        self.drag = None
        self.setStyleSheet('''
            QWidget { background:#101927; color:#edf3ff; font:13px 'Microsoft YaHei UI'; }
            QLabel[heading="true"] { color:#94e5d4; font-weight:bold; }
            QPushButton { background:#25354a; border-radius:5px; padding:4px 10px; }
            QPushButton:hover { background:#365272; }
        ''')
        layout = QVBoxLayout(self)
        layout.setSizeConstraint(QLayout.SetFixedSize)
        header = QHBoxLayout()
        self.title = QLabel()
        self.title.setProperty('heading', True)
        self.title.setCursor(Qt.SizeAllCursor)
        header.addWidget(self.title, 1)
        self.toggle = QPushButton()
        self.toggle.clicked.connect(self.fold)
        header.addWidget(self.toggle)
        layout.addLayout(header)
        self.body = QWidget()
        content = QVBoxLayout(self.body)
        content.setContentsMargins(0, 0, 0, 0)
        self.picks = []
        self.names = []
        self.session = 0
        edit = QPushButton('本局纠错')
        edit.clicked.connect(self.correct)
        header.insertWidget(1, edit)
        self.summary = QLabel('本局 · 尚未记录')
        self.summary.setWordWrap(True)
        self.summary.setFixedWidth(330)
        content.addWidget(self.summary)
        self.builds = QLabel()
        self.weapons = QLabel()
        for heading, label in [('核心三件套 · 胜率', self.builds), ('命运之武器 · 首件胜率', self.weapons)]:
            caption = QLabel(heading)
            caption.setProperty('heading', True)
            label.setTextFormat(Qt.PlainText)
            content.addWidget(caption)
            content.addWidget(label)
        layout.addWidget(self.body)
        self.folded = settings.value('build/folded', False, type=bool)
        self.render()

    def present(self, hero, builds, weapons, region):
        self.title.setText(hero + '  ·  出装')
        self.builds.setText(builds or '暂无推荐')
        self.weapons.setText(weapons or '暂无推荐')
        self.region = region
        self.update_advice()
        self.show()

    def update_advice(self):
        summary = '本局 · ' + ('、'.join(self.picks) or '尚未记录')
        self.summary.setText((summary + '\n' + advice(self.picks, self.builds.text())).strip())
        self.render()

    def correct(self):
        session = self.session
        dialog = QDialog(self, Qt.Dialog | Qt.WindowStaysOnTopHint)
        dialog.setWindowTitle('本局海克斯 · 选择空位可删除')
        layout = QVBoxLayout(dialog)
        boxes = []
        for name in self.picks + [''] * max(1, 4 - len(self.picks)):
            box = QComboBox()
            box.addItems([''] + self.names)
            box.setEditable(True)
            box.setCurrentText(name)
            box.setPlaceholderText('补录海克斯')
            boxes.append(box)
            layout.addWidget(box)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        layout.addWidget(buttons)
        buttons.rejected.connect(dialog.reject)
        error = QLabel()
        layout.addWidget(error)

        def save():
            values = [box.currentText().strip() for box in boxes if box.currentText().strip()]
            if any(value not in self.names for value in values):
                error.setText('请从列表中选择有效名称')
                return
            if session == self.session:
                self.picks = list(dict.fromkeys(values))
                self.update_advice()
            dialog.accept()

        buttons.accepted.connect(save)
        dialog.exec()
        dialog.deleteLater()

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
