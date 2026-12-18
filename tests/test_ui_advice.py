from src.recommendation.advice import advice


def test_synergy():
    result = advice(['灵巧', '歌利亚巨人'], '心之钢')
    assert result.splitlines()[1].startswith('巨型九头蛇')
    assert '灵巧 + 歌利亚巨人' in result
    assert '暂无适配规则' in advice(['未知'], '')


def test_record_and_correct(monkeypatch):
    from PySide6.QtWidgets import QApplication, QComboBox, QDialogButtonBox
    from PySide6.QtCore import QTimer, QSettings
    from src.ui.window import Window, BuildPanel
    from types import SimpleNamespace
    app = QApplication.instance() or QApplication([])
    panel = BuildPanel(QSettings('HexLab', 'TestBuilds'))
    panel.names = ['灵巧', '易损']
    monkeypatch.setattr('src.ui.window.foreground_phase', lambda: 'game')
    state = SimpleNamespace(build_panel=panel, locked=True, offers=[(480,'灵巧')],
                            pending_pick=('灵巧', 1), click_timer=QTimer(), missing_since=None,
                            status=panel.title)
    state.cancel_pick = lambda: Window.cancel_pick(state)
    Window.track_pick(state, None, 1.1)
    assert not panel.picks
    Window.track_pick(state, None, 1.9)
    assert panel.picks == ['灵巧']

    def correct():
        dialog = app.activeModalWidget()
        dialog.findChild(QComboBox).setCurrentText('易损')
        dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Ok).click()

    QTimer.singleShot(30, correct)
    panel.correct()
    assert panel.picks == ['易损']
    panel.close()
