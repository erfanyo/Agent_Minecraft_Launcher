from unittest.mock import Mock

from PySide6.QtCore import QTimer
from PySide6.QtQuick import QQuickView


def test_changelog_window_shows_entries_and_closes(qtbot, monkeypatch):
    from launcher_app.ui import changelog_dialog as log
    monkeypatch.setattr(log, "load_changelog", lambda: [{
        "version": "1.0", "date": "2026-12-05",
        "groups": [{"title": "界面", "items": ["原生 **更新日志** 列表"]}],
    }])
    view = log.ChangelogDialog()
    assert isinstance(view, QQuickView)
    qtbot.waitUntil(lambda: not view.content.property("loading"))
    rows = view.content.property("rows")
    assert [row["kind"] for row in rows] == ["version", "group", "item"]
    assert rows[0]["text"] == "1.0" and rows[0]["date"] == "2026-12-05"
    assert rows[2]["text"] == "原生 <b>更新日志</b> 列表"
    QTimer.singleShot(10, view.content.dismiss.emit)
    view.exec()
    assert not view.isVisible()


def test_changelog_failure_can_refresh(qtbot, monkeypatch):
    from launcher_app.ui import changelog_dialog as log
    attempts = []

    def load():
        attempts.append(True)
        if len(attempts) == 1:
            raise OSError("offline")
        return [{"version": "恢复", "date": "", "groups": []}]

    monkeypatch.setattr(log, "load_changelog", load)
    view = log.ChangelogDialog()
    qtbot.waitUntil(lambda: not view.content.property("loading"))
    assert view.content.property("rows") == []
    assert "重试" in view.content.property("statusText")
    view.content.refresh.emit()
    qtbot.waitUntil(lambda: len(attempts) == 2 and not view.content.property("loading"))
    assert view.content.property("rows")[0]["text"] == "恢复"
    view.reject()


def test_updater_requires_acknowledgement_before_restart(qtbot, monkeypatch):
    from launcher_app.ui import updater_dialog as update
    monkeypatch.setattr(update.updater, "check_launcher_update", lambda: {"version": "99.0"})
    monkeypatch.setattr(update.updater, "check_bridge_mod_update", lambda: None)
    restart = Mock(side_effect=OSError("test"))
    monkeypatch.setattr(update.updater, "run_update_bat", restart)
    view = update.UpdateDialog()
    qtbot.waitUntil(lambda: view.content.property("available"))
    view._on_downloaded()
    assert view.content.property("ready")
    restart.assert_not_called()
    view.content.applyUpdate.emit()
    restart.assert_called_once()
    assert "test" in view.content.property("message")
    assert not view.content.property("busy")
    view.close()
