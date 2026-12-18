from src.adapters.aramhex import install_snapshot
from src.database.store import connect,compare
from src.recommendation.score import preferred
from src.ui.window import Window
from PySide6.QtWidgets import QApplication
from src.recognition.ocr import Hit
from src.database.library import collect


def test_snapshot():
    db = connect(':memory:')
    v = install_snapshot(db)
    assert install_snapshot(db)==v
    row = compare(db,v,'1',0,'1002')
    assert row['game_count']==3808 and row['win_rate']==1719/3808
    assert row['pick_rate'] is None and row['baseline']==172121/346299
    app = QApplication.instance() or QApplication([])
    window = Window(db)
    window.hero.setCurrentIndex(window.hero.findData('1'))
    card = window.cards[0]
    card.choice.setCurrentIndex(card.choice.findData('1002'))
    assert '45.14%' in card.stats.text()
    assert card.score.text()=='45.14%' and card.option[1]==1719/3808
    window.close()


def test_preferred():
    assert preferred([('a',.7,2999),('b',.51,5000)]) is None
    assert preferred([('a',.512,3000),('b',.51,5000)]) is None
    assert preferred([('a',.52,3000),('b',.51,5000)])=='a'


def test_text_backfill():
    db = connect(':memory:')
    collect(db,[Hit(0,None,'台风','未入库',.99)],b'x','离线图片')
    hit = Hit(0,'1087','台风','白银',.99,'伤害','测试效果',.99)
    assert collect(db,[hit],b'x','离线图片')==(0,0)
    assert tuple(db.execute('SELECT rarity,tags,effect FROM card_text').fetchone())==('白银','伤害','测试效果')
