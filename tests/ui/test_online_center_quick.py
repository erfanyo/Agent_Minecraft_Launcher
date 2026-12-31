"""Single-scene online center: shared shell, wizard, catalogue, legacy and QML plugins."""
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QObject
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QStackedWidget, QWidget

from launcher_app.extensions.qml_page import QmlPage, QmlPageBuilder
from launcher_app.ui import online_center as online
from launcher_app.ui.online_center import OnlineCenter
from launcher_app.ui.workspace.quick_window import QuickWindow


def make_center(qtbot, request, pages=None):
    with patch("launcher_app.extensions.plugin_manager.CENTER_PAGES", {"online": list(pages or [])}):
        center = OnlineCenter()
    request.addfinalizer(center.deleteLater)
    return center


def visible_pages(center):
    return [handle for handle in center.shell._items
            if handle is not None and hasattr(handle, "rootObject")
            and handle.rootObject() is not None and handle.rootObject().property("visible")]


def test_online_center_is_one_shared_quick_scene_and_wizard(qtbot, qapp, monkeypatch, request):
    monkeypatch.setattr(online, "_lan_tools", lambda: None)
    center = make_center(qtbot, request)
    center.resize(1080, 760)
    center.show()
    QTest.qWait(180)
    root = center.surface.rootObject()
    assert root is not None and root.property("objectName") == "onlineCenter"
    assert isinstance(center, QuickWindow)
    assert center.findChildren(QStackedWidget) == []
    labels = center.shell.menu.items()
    for label in (online.t("HOME"), online.t("RECOMMEND"), online.t("TUTORIALS")):
        assert label in labels
    group_index = next(i for i, label in enumerate(labels) if "其他" in label)
    assert center.shell.menu.group_header_of(group_index) == "other_online"
    assert center.shell.menu.is_group_open("other_online")
    home_index = labels.index(online.t("HOME"))
    assert center.shell.current_index() == home_index
    home = center.shell.stack.currentWidget().rootObject()
    assert home.property("visible") and home.window() is root.window()
    assert home.property("heading") == online.t("联机方案中心")
    assert visible_pages(center) == [center.shell.stack.currentWidget()]

    folder = Path(request.config.getoption("--ui-artifacts")) / "online-center"
    folder.mkdir(parents=True, exist_ok=True)
    assert center.grab().save(str(folder / "wide-home.png"))

    # QML group header collapses the "其他" group; a second click re-opens it.
    root.chosen.emit(group_index)
    qapp.processEvents()
    QTest.qWait(100)
    assert not center.shell.menu.is_group_open("other_online")
    root.chosen.emit(group_index)
    qapp.processEvents()
    QTest.qWait(100)
    assert center.shell.menu.is_group_open("other_online")

    # Recommendation wizard runs in the shared scene; its tutorial button switches page.
    assert center.shell.switch_by_label(online.t("RECOMMEND"))
    QTest.qWait(150)
    wizard = center.recommend_wizard
    assert wizard is not None
    page = wizard.rootObject()
    assert page.window() is root.window() and page.property("visible")
    assert page.property("heading")
    assert not page.property("canGoBack")
    for answer in (False, True, False, False):
        page.answerRequested.emit(answer)
        qapp.processEvents()
    assert page.property("resultMode")
    assert page.property("heading").startswith(online.t("RECOMMENDED"))
    assert page.property("setupStatus")
    assert visible_pages(center) == [wizard]
    assert center.grab().save(str(folder / "wide-recommend.png"))
    page.tutorialRequested.emit()
    QTest.qWait(150)
    assert center.shell.current_index() != labels.index(online.t("RECOMMEND"))
    tutorials = center.shell.stack.currentWidget().rootObject()
    assert tutorials.property("visible") and tutorials.property("tutorials")
    assert tutorials.property("recommendedIndex") >= 0
    assert visible_pages(center) == [center.shell.stack.currentWidget()]
    assert center.grab().save(str(folder / "wide-tutorials.png"))

    # Scheme catalogue pages open the same way.
    title = online.SCHEMES[0][0].split("(")[0].strip()
    assert center.shell.switch_by_label(title)
    QTest.qWait(150)
    catalogue = center.shell.stack.currentWidget().rootObject()
    assert catalogue.property("visible") and catalogue.property("heading") == online.SCHEMES[0][0]
    assert len(catalogue.property("entries")) == len(online.SCHEMES[0][1])
    assert center.grab().save(str(folder / "wide-catalogue.png"))


def test_online_center_qml_plugin_page(qtbot, qapp, request):
    seen = []

    def setup(root):
        root.setProperty("note", "plugin-setup-ok")
        seen.append(root)

    plugin = QmlPage('import QtQuick\nRectangle { objectName: "onlinePluginPage"; '
                     'property string note: "" }', setup)
    pages = [
        ("third_party", "qmlpage", "QML 页面", QmlPageBuilder(plugin)),
    ]
    center = make_center(qtbot, request, pages)
    center.resize(1000, 700)
    center.show()
    QTest.qWait(220)
    root = center.surface.rootObject()
    labels = center.shell.menu.items()
    assert "QML 页面" in labels
    assert any("其他" in label for label in labels)
    folder = Path(request.config.getoption("--ui-artifacts")) / "online-center"
    folder.mkdir(parents=True, exist_ok=True)

    assert center.shell.switch_by_label("QML 页面")
    QTest.qWait(200)
    inline = root.findChild(QObject, "onlinePluginPage")
    assert inline is not None and seen == [inline]
    assert inline.property("note") == "plugin-setup-ok"
    assert inline.property("visible") and inline.window() is root.window()
    assert visible_pages(center) == [center.shell.stack.currentWidget()]
    assert center.grab().save(str(folder / "qml-plugin-page.png"))


def test_online_center_narrow_layout(qtbot, qapp, request):
    center = make_center(qtbot, request)
    center.resize(700, 560)
    center.show()
    QTest.qWait(180)
    root = center.surface.rootObject()
    pages = root.findChild(QObject, "onlinePages")
    assert pages is not None
    assert center.width() - pages.property("width") >= 180
    assert pages.property("width") >= 450
    assert center.shell.switch_by_label(online.SCHEMES[0][0].split("(")[0].strip())
    QTest.qWait(150)
    page = center.shell.stack.currentWidget().rootObject()
    assert page.property("visible") and page.property("width") <= pages.property("width") + 1
    folder = Path(request.config.getoption("--ui-artifacts")) / "online-center"
    folder.mkdir(parents=True, exist_ok=True)
    assert center.grab().save(str(folder / "narrow-catalogue.png"))
