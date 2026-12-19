import json

from src.adapters.aramhex import ROOT
from src.recommendation.advice import routes_for


def test_routes_for_current_roster():
    def load(name):
        return json.loads((ROOT / f'{name}.json').read_text(encoding='utf8'))

    items = {item['name'] for item in load('item_metadata').values()}
    augments = load('augments')
    stats = load('hero_augments')
    for cid, hero in load('heroes').items():
        routes = routes_for(hero['name'])
        assert len({route.name for route in routes}) == 3, hero
        assert len({route.items for route in routes}) == 3, hero
        available = {augments[aid]['name'] for aid in stats[cid]}
        for route in routes:
            assert set(route.items.split()) <= items
            assert len(available.intersection(route.augments.split())) >= 3, (hero, route)


def test_switch_routes(tmp_path):
    from PySide6.QtCore import QSettings, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from src.ui.builds import BuildPanel

    app = QApplication.instance() or QApplication([])
    panel = BuildPanel(QSettings(str(tmp_path / 'build.ini'), QSettings.IniFormat))
    names = {'灵魂虹吸', '灵巧', '重量级打击手'}
    panel.present('佛耶戈', '收集者    55.5%', '狂妄  50.1%', None, names)
    app.processEvents()
    assert '无尽之刃' in panel.summary.text() and '灵魂虹吸' in panel.summary.text()
    QTest.mouseClick(panel.tabs.button(2), Qt.LeftButton)
    assert '巨型九头蛇' in panel.summary.text() and '重量级打击手' in panel.summary.text()
    assert '灵魂虹吸' not in panel.summary.text()
    assert '55.5%' in panel.builds.text() and '50.1%' in panel.weapons.text()
    panel.fold()
    panel.present('佛耶戈', '', '', None, names)
    panel.fold()
    assert panel.tabs.checkedId() == 2
    panel.present('普朗克', '', '', None)
    assert panel.tabs.checkedId() == 0
    assert '夺萃之镰' in panel.summary.text() and '暂无匹配数据' in panel.summary.text()
    panel.present('未知', '', '', None)
    assert all(button.isHidden() for button in panel.tabs.buttons())
    panel.close()
