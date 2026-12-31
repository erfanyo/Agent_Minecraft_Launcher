"""Motion tests for PreferenceSwitch and segmented accent-pill groups."""
from PySide6.QtCore import QMetaObject, QObject, QUrl
from PySide6.QtQml import QQmlComponent, QQmlEngine
from PySide6.QtQuick import QQuickWindow

import pytest

from launcher_app.ui.workspace.quick_theme import QML_DIR

pytestmark = pytest.mark.ui

_SWITCH_HOST = b"""
import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic
Window {
    id: w
    width: 400
    height: 200
    visible: true
    property var colors: ({'text': '#ffffff', 'bg1': '#202530', 'accent': '#4f9cf7', 'accent_bg': '#2f7de1', 'muted': '#888888', 'motion': true})
    SettingsPage.PreferenceSwitch {
        id: sw
        objectName: "testSwitch"
        x: 20; y: 20
        colors: w.colors
        text: "Toggle"
    }
}
"""

_TOOLBAR_HOST = b"""
import QtQuick
import QtQuick.Window
Window {
    id: w
    width: 900
    height: 80
    visible: true
    property string lastAction: ""
    property var colors: ({'text': '#ffffff', 'bg1': '#202530', 'btn_bg': '#2b3240', 'accent': '#4f9cf7', 'accent_bg': '#2f7de1', 'muted': '#888888', 'motion': true})
    SkinToolbar {
        id: bar
        objectName: "skinBar"
        width: parent.width
        colors: w.colors
        labels: ({'back': 'back', 'atlas': 'atlas', 'model': 'model', 'brush': 'brush', 'erase': 'erase', 'mirror': 'mirror', 'undo': 'undo', 'redo': 'redo', 'classic': 'classic', 'slim': 'slim'})
        onAction: key => w.lastAction = key
    }
}
"""


def _walk(item):
    if item is None:
        return
    yield item
    for child in item.childItems():
        if child is not None:
            yield from _walk(child)


def _find_by_name(item, name):
    return next((it for it in _walk(item) if it.objectName() == name), None)


def _make_window(qtbot, request, qml_bytes, filename):
    engine = QQmlEngine()
    request.addfinalizer(engine.deleteLater)
    engine.addImportPath(str(QML_DIR))
    comp = QQmlComponent(engine)
    comp.setData(qml_bytes, QUrl.fromLocalFile(str(QML_DIR / filename)))
    win = comp.create()
    assert isinstance(win, QQuickWindow), comp.errorString()
    win._keep_refs = (engine, comp)
    content_item = win.contentItem()
    content_item._keep_win = win

    def cleanup():
        import shiboken6
        content_item._keep_win = None
        win._keep_refs = None
        if shiboken6.isValid(win):
            win.close()
            win.deleteLater()

    request.addfinalizer(cleanup)
    qtbot.wait(150)
    return win, content_item


def test_switch_knob_slides_smoothly(qtbot, request):
    _window, win = _make_window(qtbot, request, _SWITCH_HOST, "_knob_motion_test.qml")
    sw = _find_by_name(win, "testSwitch")
    assert sw is not None
    knob = next((it for it in _walk(sw) if it.property("radius") == 7
                 and abs(float(it.property("width") or 0) - 14.0) < 0.5), None)
    assert knob is not None

    start_x = float(knob.property("x"))
    QMetaObject.invokeMethod(sw, "click")
    positions = [float(knob.property("x"))]
    for _ in range(8):
        qtbot.wait(20)
        positions.append(float(knob.property("x")))

    assert positions[-1] != pytest.approx(start_x), positions
    assert len({round(p, 1) for p in positions}) >= 3, positions


def test_arm_pill_slides_and_button_emits_action(qtbot, request):
    win, root = _make_window(qtbot, request, _TOOLBAR_HOST, "_toolbar_motion_test.qml")
    classic = _find_by_name(root, "classic")
    slim = _find_by_name(root, "slim")
    assert classic is not None and slim is not None
    inner_row = classic.parentItem()
    group = inner_row.parentItem()
    pill = next(c for c in group.childItems() if c is not inner_row)

    QMetaObject.invokeMethod(slim, "click")
    qtbot.wait(30)
    assert win.property("lastAction") == "slim"

    start_x = float(pill.property("x"))
    bar = _find_by_name(root, "skinBar")
    bar.setProperty("arm", "slim")
    positions = [start_x]
    for _ in range(10):
        qtbot.wait(20)
        positions.append(float(pill.property("x")))

    assert positions[-1] > start_x, positions
    assert len({round(p, 1) for p in positions}) >= 3, positions
