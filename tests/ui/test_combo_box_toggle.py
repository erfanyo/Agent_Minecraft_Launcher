"""ComboBox popups must close on a second click of the button (not reopen)."""
from PySide6.QtCore import QObject, QPoint, Qt, QUrl
from PySide6.QtQml import QQmlComponent, QQmlEngine, QQmlProperty
from PySide6.QtTest import QTest

import pytest

from launcher_app.ui.workspace.quick_theme import QML_DIR
from launcher_app.ui.workspace.quick_window import QuickWindow

pytestmark = pytest.mark.ui

_COMBO_WINDOW_QML = b"""
import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic

Window {
    id: root
    width: 800
    height: 600
    visible: true
    property var colors: ({'text': '#eeeeee', 'muted': '#aaaaaa', 'content_panel': '#333333', 'bg1': '#222222', 'btn_bg': '#333333'})
    AppComboBox {
        id: winCombo
        objectName: "winPopupCombo"
        x: 50; y: 40; width: 300
        model: ["Item A", "Item B", "Item C"]
        popup.popupType: Popup.Window
    }
    AppComboBox {
        id: itemCombo
        objectName: "itemPopupCombo"
        x: 50; y: 260; width: 300
        model: ["Item A", "Item B", "Item C"]
    }
}
"""


def _window_point(item):
    x = float(item.property("width")) / 2.0
    y = float(item.property("height")) / 2.0
    cur = item
    while cur is not None and hasattr(cur, "parentItem"):
        x += float(cur.property("x") or 0)
        y += float(cur.property("y") or 0)
        cur = cur.parentItem()
    return QPoint(round(x), round(y))


def test_combo_box_click_toggles_open_then_closed(qtbot, request):
    """Popup.Window popups used to close via outside-press on mouse-down and then
    reopen on release; clicking an open dropdown must close it instead."""
    engine = QQmlEngine()
    request.addfinalizer(engine.deleteLater)
    engine.addImportPath(str(QML_DIR))
    comp = QQmlComponent(engine)
    comp.setData(_COMBO_WINDOW_QML, QUrl.fromLocalFile(str(QML_DIR / "_combo_toggle_test.qml")))
    win = comp.create()
    assert win is not None, comp.errorString()

    def cleanup_window():
        import shiboken6
        if shiboken6.isValid(win):
            win.close()
            win.deleteLater()

    request.addfinalizer(cleanup_window)
    qtbot.wait(200)

    for object_name in ("winPopupCombo", "itemPopupCombo"):
        combo = win.findChild(QObject, object_name)
        assert combo is not None
        popup = QQmlProperty.read(combo, "popup")
        pos = _window_point(combo)

        # Open it (offscreen may drop the very first detached window on creation).
        for _ in range(3):
            if popup.property("visible"):
                break
            QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, pos)
            qtbot.wait(120)
        assert popup.property("visible") is True

        # Once open, each click on the button must alternate closed/open strictly.
        trace = [bool(popup.property("visible"))]
        for _ in range(4):
            QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, pos)
            qtbot.wait(120)
            trace.append(bool(popup.property("visible")))
        assert trace == [True, False, True, False, True]

        # Outside click closes (or leaves closed), never opens.
        if popup.property("visible"):
            QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, QPoint(650, 500))
            qtbot.wait(120)
        assert popup.property("visible") is False
        QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, QPoint(650, 500))
        qtbot.wait(100)
        assert popup.property("visible") is False


def test_storage_picker_combo_closes_on_second_click(qtbot, request):
    """Real .minecraft location selector behaves the same on repeated clicks."""
    view = QuickWindow("StorageSelector.qml", {
        "labels": {"caption": "Path", "remove": "Remove"},
        "paths": [
            {"label": "current .minecraft", "path": "E:/.minecraft"},
            {"label": "other .minecraft", "path": "D:/.minecraft"},
        ],
    })
    request.addfinalizer(view.deleteLater)
    view.resize(600, 80)
    view.show()
    qtbot.wait(200)
    combo = view.rootObject().findChild(QObject, "game_dir_combo")
    assert combo is not None
    popup = QQmlProperty.read(combo, "popup")
    pos = _window_point(combo)
    for _ in range(3):
        if popup.property("visible"):
            break
        QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, pos)
        qtbot.wait(120)
    assert popup.property("visible") is True

    seq = [bool(popup.property("visible"))]
    for _ in range(4):
        QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, pos)
        qtbot.wait(120)
        seq.append(bool(popup.property("visible")))
    assert seq == [True, False, True, False, True], seq
