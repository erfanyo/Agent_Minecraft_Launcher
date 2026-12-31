"""Grouped, collapsible version list for the instance download picker."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from launcher_app.ui.install_version_picker import InstallVersionPicker
from launcher_app.ui.workspace.quick_window import QuickWindow

pytestmark = pytest.mark.ui


def test_version_groups_collapse_expand_and_highlight(qtbot, request):
    view = QuickWindow("InstallVersions.qml", {"labels": {"title": "选择游戏版本", "hint": "选择系列"}})
    request.addfinalizer(view.deleteLater)
    view.resize(500, 500)
    view.show()
    qtbot.wait(60)

    picker = InstallVersionPicker(view.rootObject(), view)
    manifest = {"versions": [
        {"id": "1.22.2", "type": "release", "releaseTime": "2026-03-01T00:00:00+00:00"},
        {"id": "1.22.1", "type": "release", "releaseTime": "2026-02-01T00:00:00+00:00"},
        {"id": "1.21.1", "type": "release", "releaseTime": "2024-08-08T00:00:00+00:00"},
    ]}
    picker.populate(manifest)

    # Initially collapsed groups only; each group shows its recommended version.
    assert all(r["group"] and not r["open"] for r in picker.rows)
    assert picker.rows[0]["recommended"] == "1.22.2"

    # Expand first group via its toggle (chevron click area).
    view.rootObject().toggle.emit(0)
    qtbot.wait(30)
    assert picker.rows[0]["open"] is True
    child_rows = [r for r in picker.rows if not r["group"]]
    assert any("1.22.1" in r["label"] for r in child_rows)

    # Collapse again.
    view.rootObject().toggle.emit(0)
    qtbot.wait(30)
    assert all(not r["open"] for r in picker.rows)

    # Choosing a specific version marks it as selected and collapses cleanly.
    view.rootObject().toggle.emit(0)
    qtbot.wait(20)
    child_index = next(i for i, r in enumerate(picker.rows) if not r["group"] and "1.22.1" in r["label"])
    view.rootObject().choose.emit(child_index)
    qtbot.wait(30)
    assert picker.selected_version == "1.22.1"
    chosen = [r for r in picker.rows if r.get("selected")]
    assert len(chosen) == 1 and chosen[0]["group"] is True
    assert chosen[0]["chosenVersion"] == "1.22.1"
