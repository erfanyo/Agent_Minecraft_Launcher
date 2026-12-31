"""Shared QML controls must follow theme colors even on pages without their own palette.

Regression: pages that did not bind palette used the system palette, so expanded
combo boxes and menus rendered black-on-white (or black-on-black in dark mode)
instead of the theme. The shared AppComboBox/AppMenu components now resolve the
nearest ancestor's ``colors`` object and bind their popup palette from it.
"""
import shutil

import pytest
from PySide6.QtCore import QUrl
from PySide6.QtGui import QColor
from PySide6.QtQuick import QQuickView

from launcher_app.ui.workspace.quick_theme import QML_DIR

pytestmark = pytest.mark.ui

_PROBE = '''import QtQuick
import QtQuick.Controls.Basic

Item {
    id: root
    property var colors: ({
        text: "#e7ecf5", muted: "#8b96a8", accent: "#ff0000",
        content_panel: "#123456", panel_border: "#00ff00",
        bg1: "#111111", btn_bg: "#222222"
    })
    AppComboBox { id: combo; objectName: "combo"; model: ["a", "b"] }
    AppMenu {
        id: menu
        objectName: "menu"
        popupType: Popup.Item
        AppMenuItem { text: "item" }
    }
    Button {
        id: tipButton
        objectName: "tipButton"
        text: "hover"
        AppToolTip {
            id: tip
            objectName: "tip"
            text: "hello-tip"
            visible: false
        }
    }
    property color comboWindow: combo.palette.window
    property color comboText: combo.palette.buttonText
    property color comboHighlight: combo.palette.highlight
    property color menuWindow: menu.palette.window
    property color menuText: menu.palette.windowText
    property color menuLight: menu.palette.light
    property color tipBase: tip.palette.toolTipBase
    property color tipTextColor: tip.palette.toolTipText
    property string tipTextValue: tip.contentItem.text
    property color tipContentColor: tip.contentItem.color
}
'''


def _argb(value):
    return QColor(value).name(QColor.NameFormat.HexArgb).lower()


def test_shared_controls_follow_theme_colors(qapp, request, tmp_path):
    for name in ("AppComboBox.qml", "AppMenu.qml", "AppMenuItem.qml", "AppToolTip.qml"):
        shutil.copyfile(QML_DIR / name, tmp_path / name)
    (tmp_path / "probe.qml").write_text(_PROBE, encoding="utf-8")
    view = QQuickView()
    request.addfinalizer(lambda: (view.close(), view.deleteLater()))
    view.setSource(QUrl.fromLocalFile(str(tmp_path / "probe.qml")))
    assert view.status() == QQuickView.Status.Ready, [e.toString() for e in view.errors()]
    app_root = view.rootObject()
    assert _argb(app_root.property("comboWindow")) == _argb("#123456")
    assert _argb(app_root.property("comboText")) == _argb("#e7ecf5")
    assert _argb(app_root.property("comboHighlight")) == _argb("#ff0000")
    assert _argb(app_root.property("menuWindow")) == _argb("#123456")
    assert _argb(app_root.property("menuText")) == _argb("#e7ecf5")
    expected_light = QColor("#ff0000")
    expected_light.setAlphaF(0.14)
    assert _argb(app_root.property("menuLight")) == expected_light.name(QColor.NameFormat.HexArgb).lower()
    assert _argb(app_root.property("tipBase")) == _argb("#123456")
    assert _argb(app_root.property("tipTextColor")) == _argb("#e7ecf5")
    assert app_root.property("tipTextValue") == "hello-tip"
    assert _argb(app_root.property("tipContentColor")) == _argb("#e7ecf5")
    # Replacing the theme snapshot (as refresh_surfaces does) must re-evaluate the
    # palette bindings instead of keeping the old colors.
    app_root.setProperty("colors", {
        "text": "#111111", "muted": "#222222", "accent": "#00ff00",
        "content_panel": "#ffffff", "panel_border": "#000000",
        "bg1": "#eeeeee", "btn_bg": "#dddddd",
    })
    qapp.processEvents()
    assert _argb(app_root.property("comboWindow")) == _argb("#ffffff")
    assert _argb(app_root.property("comboText")) == _argb("#111111")
    assert _argb(app_root.property("comboHighlight")) == _argb("#00ff00")
    assert _argb(app_root.property("menuWindow")) == _argb("#ffffff")
    assert _argb(app_root.property("menuText")) == _argb("#111111")
    assert _argb(app_root.property("tipBase")) == _argb("#ffffff")
    assert _argb(app_root.property("tipTextColor")) == _argb("#111111")
    assert _argb(app_root.property("tipContentColor")) == _argb("#111111")


def test_home_action_tooltips_are_filled_from_set_tool_tip(qapp, request):
    """启动按钮上方 HomeAction 的悬停描述:Python setToolTip 必须传到 QML,
    且右侧展开箭头不再显示空提示框(无 moreLabel 时回退到主按钮提示文本)。"""
    from PySide6.QtCore import QObject
    from launcher_app.ui.version_home_qml import _HomeActionQml
    from launcher_app.ui.workspace.quick_theme import theme
    from launcher_app.ui.workspace.quick_window import QuickWindow

    view = QuickWindow("HomeAction.qml", {"colors": theme(), "text": "导入客户端"})
    request.addfinalizer(lambda: (view.close(), view.deleteLater()))
    view.show()
    qapp.processEvents()
    action = _HomeActionQml(view.rootObject(), view)
    action.set_menu([{"key": "a", "label": "选项 A"}])
    action.setToolTip("智能导入客户端")
    qapp.processEvents()
    assert view.rootObject().property("tipText") == "智能导入客户端"
    more = view.rootObject().findChild(QObject, "homeMoreButton")
    assert more is not None
    assert more.property("tipText") == "智能导入客户端"
