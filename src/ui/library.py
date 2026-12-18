from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLineEdit,QTableWidget,
    QTableWidgetItem,QAbstractItemView,QPushButton,QMessageBox,QInputDialog,QLabel)
from src.database.library import entries,confirm
import sqlite3


class Library(QDialog):
    def __init__(self,parent):
        super().__init__(parent)
        self.db = parent.db
        self.setWindowTitle('本地名称库 · 不参与胜率计算')
        self.resize(940,485)
        box = QVBoxLayout(self)
        self.summary = QLabel()
        box.addWidget(self.summary)
        self.query = QLineEdit()
        self.query.setPlaceholderText('搜索已收录名称')
        box.addWidget(self.query)
        self.table = QTableWidget(0,7)
        self.table.setHorizontalHeaderLabels(['名称','状态','不同画面','最高置信度','来源','首次收录','最近新增'])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        box.addWidget(self.table)
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.table.itemSelectionChanged.connect(self.details)
        box.addWidget(self.info)
        bar = QHBoxLayout()
        box.addLayout(bar)
        for action in ('确认名称','更正并确认','删除误识别'):
            btn = QPushButton(action)
            btn.clicked.connect(lambda _,a=action:self.change(a))
            bar.addWidget(btn)
        self.query.textChanged.connect(self.refresh)
        self.refresh()

    def details(self):
        self.info.clear()
        i = self.table.currentRow()
        if not self.table.selectedItems() or not 0 <= i < len(self.rows):
            return
        row = self.db.execute('SELECT rarity,tags,effect FROM card_text WHERE entry=?',(self.rows[i]['id'],)).fetchone()
        if row:
            self.info.setText('历史截图 · '+ ' · '.join(filter(None,row)))
        else:
            self.info.setText('暂无详情，重新识别原图可补录。')

    def refresh(self):
        rows = entries(self.db)
        pending = sum(not r['confirmed'] for r in rows)
        self.summary.setText(f'共 {len(rows)} 种  ·  待确认 {pending}  ·  已确认 {len(rows)-pending}    |    同一画面只计一次，不代表对局数')
        self.rows = [r for r in rows if self.query.text().casefold() in r['name'].casefold()]
        self.table.setRowCount(len(self.rows))
        for i,r in enumerate(self.rows):
            for j,text in enumerate((r['name'],'已确认' if r['confirmed'] else '待确认',str(r['n']),
                                      f"{r['best']:.1%}",r['sources'],r['first'],r['last'])):
                self.table.setItem(i,j,QTableWidgetItem(text))
        self.table.resizeColumnsToContents()
        self.table.clearSelection()

    def change(self,action):
        if not self.table.selectedItems():
            QMessageBox.information(self,'名称库','请先选中一行')
            return
        row = self.rows[self.table.currentRow()]
        entry,name = row['id'],row['name']
        try:
            if action=='删除误识别':
                if QMessageBox.question(self,'删除',f'删除「{name}」及其记录？')!=QMessageBox.Yes:
                    return
                with self.db:
                    self.db.execute('DELETE FROM learned_names WHERE id=?',(entry,))
            else:
                if action=='更正并确认':
                    name,ok = QInputDialog.getText(self,action,'正确名称（原文字保留为识别别名）',text=name)
                    if not ok:
                        return
                try:
                    confirm(self.db,entry,name)
                except FileExistsError as e:
                    if QMessageBox.question(self,'名称已存在',f'合并到「{e}」并确认？')==QMessageBox.Yes:
                        confirm(self.db,entry,name,merge=True)
            self.refresh()
        except (ValueError,sqlite3.Error) as e:
            QMessageBox.warning(self,'未保存',str(e))
