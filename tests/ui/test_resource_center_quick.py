"""Resource center shell in a shared Quick scene; heavy pages stay in the native overlay."""
from pathlib import Path

from PySide6.QtCore import QObject
from PySide6.QtTest import QTest

from launcher_app.core.i18n import t
from tests.unit.legacy_resource_browser import ResourceBrowser
from launcher_app.ui.resource_center import ResourceCenter
from launcher_app.ui.workspace.quick_window import QuickWindow


def as_list(value):
    return value.toVariant() if hasattr(value, "toVariant") else list(value or [])


def test_resource_center_shell_home_store_share_scene_and_overlay_switches(qtbot, qapp, monkeypatch, request):
    center = ResourceCenter(auto_load_versions=False)
    request.addfinalizer(center.deleteLater)
    center.resize(1100, 760)
    center.show()
    QTest.qWait(250)
    monkeypatch.setattr(center, "_refresh_store", lambda: None)
    root = center.surface.rootObject()
    assert root is not None and root.property("objectName") == "resourceCenter"
    assert isinstance(center.surface, QuickWindow)
    labels = center.menu.items()
    assert labels == [t(key) for key in ("HOME", "INSTANCES", "MODPACKS", "MODS", "SHADERS",
                                         "DATAPACKS", "RESOURCEPACKS", "FAVORITES",
                                         "LAUNCHER_PLUGINS")]
    assert center.stack.count() == len(labels)
    home_handle = center.stack.widget(0)
    home = home_handle.rootObject()
    assert home.property("visible") and home.window() is root.window()
    assert home.property("heading") == t("RESOURCES")
    categories = as_list(home.property("categories"))
    assert [row["route"] for row in categories] == list(range(1, 9))
    assert all(row.get("iconUrl") for row in categories)
    assert not center._legacy_host.isVisible()

    folder = Path(request.config.getoption("--ui-artifacts")) / "resource-center"
    folder.mkdir(parents=True, exist_ok=True)
    assert center.grab().save(str(folder / "wide-home.png"))

    # Home card jumps to the Mod browser; the browser is shown in the native overlay.
    root.chosen.emit(3)
    qapp.processEvents()
    QTest.qWait(220)
    assert center.shell.current_index() == 3
    mod_page = center._browser_pages["mod"].rootObject()
    assert mod_page.property("visible") and mod_page.window() is root.window()
    assert not center._legacy_host.isVisible()
    assert center.browsers["mod"].isVisible()
    assert not center.browsers["shader"].isVisible()
    assert center.grab().save(str(folder / "wide-browser.png"))

    # Another browser replaces the first in the overlay; no two pages remain visible.
    assert center.shell.switch_by_label(t("SHADERS"))
    QTest.qWait(220)
    assert center.browsers["shader"].isVisible()
    assert not center.browsers["mod"].isVisible()
    assert center.stack.currentIndex() == 4
    assert not center._legacy_host.isVisible()

    # Download wizard is now in the shared scene; favorites stays in the overlay.
    center.switch_to(1)
    QTest.qWait(180)
    assert center.stack.currentIndex() == 1
    assert center.download_tab.isVisible()
    assert not center._legacy_host.isVisible()
    download = center.stack.widget(1).rootObject()
    assert download.property("visible") and download.window() is root.window()
    center.switch_to(7)
    QTest.qWait(250)
    assert center.stack.currentIndex() == 7
    assert center._favorites_page.isVisible()
    assert center.favorite_browser.isVisible()
    toolbar = center._favorite_toolbar_page.rootObject()
    assert toolbar.property("visible") and toolbar.window() is root.window()
    assert center.bookmarks.window() is root.window()
    assert not center._legacy_host.isVisible()

    # Plugin store is back in the shared scene; overlay hides.
    center.switch_to(8)
    QTest.qWait(200)
    store = center.store
    assert store is not None and store.window() is root.window()
    assert store.property("visible")
    assert not center._legacy_host.isVisible()
    assert center.grab().save(str(folder / "wide-store.png"))

    center.switch_to(0)
    QTest.qWait(200)
    assert center.stack.currentIndex() == 0
    assert not center._legacy_host.isVisible()
    assert home.property("visible") and home.window() is root.window()


def test_resource_center_narrow_layout(qtbot, qapp, request):
    center = ResourceCenter(auto_load_versions=False)
    request.addfinalizer(center.deleteLater)
    center.resize(760, 600)
    center.show()
    QTest.qWait(220)
    root = center.surface.rootObject()
    pages = root.findChild(QObject, "resourcePages")
    assert pages is not None
    assert center.width() - pages.property("width") >= 180
    assert pages.property("width") >= 500
    home = center.stack.widget(0).rootObject()
    assert home.property("width") <= pages.property("width") + 1
    center.switch_to(3)
    QTest.qWait(220)
    assert center.stack.currentIndex() == 3
    browser_page = center._browser_pages["mod"].rootObject()
    assert browser_page.property("visible") and browser_page.window() is root.window()
    assert browser_page.property("width") <= pages.property("width") + 1
    assert not center._legacy_host.isVisible()
    folder = Path(request.config.getoption("--ui-artifacts")) / "resource-center"
    folder.mkdir(parents=True, exist_ok=True)
    assert center.grab().save(str(folder / "narrow-browser.png"))
    center.switch_to(0)
    QTest.qWait(200)
    assert center.stack.currentIndex() == 0
    assert center.grab().save(str(folder / "narrow-home.png"))


def test_resource_center_guide_targets_shared_download_page(qtbot, qapp, request):
    from launcher_app.ui.guide_overlay import GuideDriver
    center = ResourceCenter(auto_load_versions=False)
    request.addfinalizer(center.deleteLater)
    center.resource_center = center
    center.resize(1000, 700)
    center.show()
    center.set_version_manifest({"versions": [
        {"id": "1.21.1", "type": "release", "releaseTime": "2024-08-08T00:00:00+00:00"},
    ]})
    center.switch_to(1)
    QTest.qWait(250)
    target = center.download_tab
    assert target.objectName() == "instance_download"
    driver = GuideDriver(center, [])
    tree_rect = driver._focus_rect({"focus_tree_item": "1.21.xx"}, target)
    assert tree_rect.width() > 0 and tree_rect.height() > 0
    menu_rect = driver._focus_rect({"focus_resource_menu": 1}, target)
    assert menu_rect.width() > 0 and menu_rect.height() > 0
    loader_rect = driver._focus_rect({"focus_download_item": "loader_panel"}, target)
    assert loader_rect.width() > 0 and loader_rect.height() > 0


def test_resource_center_shared_browser_search_results(qtbot, qapp, request):
    center = ResourceCenter(auto_load_versions=False)
    request.addfinalizer(center.deleteLater)
    center.resize(1000, 700)
    center.show()
    browser = center.browsers["mod"]
    calls = []
    browser._async = lambda key, work, done, **kwargs: calls.append(done)
    center.switch_to(3)
    QTest.qWait(200)
    assert calls
    hit = {"source": "modrinth", "slug": "sodium", "title": "Sodium",
           "description": "fast renderer"}
    calls[-1]({"hits": [hit], "offsets": {"modrinth": 1},
               "exhausted": {"modrinth": True}, "errors": {}, "no_more": True})
    qapp.processEvents()
    QTest.qWait(150)
    assert browser.result_list.count() == 1
    root = center._browser_pages["mod"].rootObject()
    results = root.findChild(QObject, "resource_results")
    assert results is not None and results.property("count") == 1
    assert "Sodium" in browser.result_list.item(0).text()
