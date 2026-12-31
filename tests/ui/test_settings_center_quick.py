"""Single-scene settings center: shared QML shell, lazy pages, narrow layout."""
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QObject
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel

from launcher_app.ui.workspace.quick_window import QuickWindow
from settings.center import SettingsCenter, SettingsCenterController


def make_center(qtbot, request, settings=None, initial_tab=None):
    with patch.object(SettingsCenter, "_refresh_java_list"), \
         patch("launcher_app.extensions.plugin_manager.discover_plugins_meta", return_value={}):
        center = SettingsCenter(settings or {}, initial_tab=initial_tab)
    request.addfinalizer(center.deleteLater)
    return center


def visible_pages(center):
    return [handle for handle in center.shell._items
            if handle is not None and hasattr(handle, "rootObject")
            and handle.rootObject() is not None and handle.rootObject().property("visible")]


def test_custom_color_picker_uses_qml_color_dialog(qtbot, request):
    center = make_center(qtbot, request, {})
    center._pick_color('accent', '强调色')
    assert center.appearance.property('colorSlot') == 'accent'
    center._color_picked('accent', '#123456')
    assert center.settings['ui_custom_colors']['accent'] == '#123456'


def test_custom_colors_retheme_refreshes_qml_surfaces(qtbot, qapp, request):
    """自定义配色后 _retheme 的 refresh_theme 必须连 QML 场景一起推新,
    否则 QML 图标色/选中打底色停留在旧配色(缺陷回归)。"""
    from PySide6.QtGui import QColor
    from launcher_app.ui.ui_style import refresh_theme
    from launcher_app.ui.ui_tokens import get_custom_colors, set_custom_colors

    def argb(value):
        return QColor(value).name(QColor.NameFormat.HexArgb).lower()

    center = make_center(qtbot, request, {})
    center.show()
    QTest.qWait(150)
    previous = get_custom_colors()
    try:
        set_custom_colors({"accent": "#ff0000", "text": "#00ff00"})
        refresh_theme()
        qapp.processEvents()
        QTest.qWait(80)
        root = center.surface.rootObject()
        assert root.property("colors")["accent"].lower() == argb("#ff0000")
        assert root.property("colors")["text"].lower() == argb("#00ff00")
        # 子页根同样收到新配色(懒加载页先构建再断言)。
        assert center.shell.switch_by_label("Java")
        QTest.qWait(120)
        for handle in visible_pages(center):
            assert handle.rootObject().property("colors")["accent"].lower() == argb("#ff0000")
            assert handle.rootObject().property("colors")["text"].lower() == argb("#00ff00")
    finally:
        set_custom_colors(previous)
        refresh_theme()
        qapp.processEvents()


def test_settings_dropdown_closes_when_settings_page_scrolls(qtbot, qapp, request):
    center = make_center(qtbot, request, {}, initial_tab="语言")
    center.resize(700, 360)
    center.show()
    QTest.qWait(180)
    root = center.surface.rootObject()
    page = center.language_page.rootObject()
    picker = root.findChild(QObject, "languagePicker")
    assert picker is not None
    popup = next(obj for obj in picker.findChildren(QObject)
                 if obj.metaObject().className().startswith("Popup_QMLTYPE"))
    popup.open()
    QTest.qWait(300)
    assert popup.property("opened") is True
    page.property("contentItem").contentYChanged.emit()
    QTest.qWait(80)
    assert popup.property("opened") is False


def test_settings_center_is_one_shared_quick_scene(qtbot, qapp, request):
    center = make_center(qtbot, request, {"ai_configured": True})
    center.resize(1080, 760)
    center.show()
    QTest.qWait(180)
    root = center.surface.rootObject()
    assert root is not None and root.property("objectName") == "settingsCenter"
    assert isinstance(center, QuickWindow)
    assert center.findChildren(QLabel) == []
    assert root.property("width") == center.width()

    labels = center.shell.menu.items()
    for label in ("游戏", "备份", "Java", "语言", "个性化", "系统", "安全",
                  "模型", "软件信息", "AI 助手", "镜像源", "插件"):
        assert label in labels
    # All pages are children of the same Quick window, not separate QQuickWidgets.
    game = center.game_page.rootObject()
    assert game.window() is root.window()
    assert center.language_page.rootObject().window() is root.window()
    assert visible_pages(center) == [center.game_page]
    assert center.shell.current_index() == labels.index("游戏")

    # A sidebar click (QML chosen signal) drives the shared scene.
    language_index = labels.index("语言")
    root.chosen.emit(language_index)
    qapp.processEvents()
    QTest.qWait(100)
    assert center.shell.current_index() == language_index
    assert root.property("active") == language_index
    assert center.language_page.rootObject().property("visible")
    assert not game.property("visible")
    assert visible_pages(center) == [center.language_page]
    assert center.language_page.rootObject().property("languageKey") == "auto"

    # Lazy pages stay unbuilt until first opened, then join the same scene.
    software_index = labels.index("软件信息")
    assert center.shell.stack.widget(software_index) is None
    assert center.shell.switch_by_label("软件信息")
    QTest.qWait(120)
    software = center.shell.stack.widget(software_index)
    assert software is not None and len(software.rootObject().property("cards")) == 10
    assert software.rootObject().window() is root.window()
    assert software.rootObject().property("visible")
    assert visible_pages(center) == [software]

    java_index = labels.index("Java")
    assert center.shell.stack.widget(java_index) is None
    assert center.shell.switch_by_label("Java")
    QTest.qWait(120)
    java = center.shell.stack.widget(java_index)
    assert java is not None and java.rootObject().property("visible")
    assert visible_pages(center) == [java]

    # Footer hint is part of the same QML scene and follows setText().
    hint = root.findChild(QObject, "settingsHint")
    assert hint is not None and hint.property("visible")
    center._autosave_hint.setText("测试提示：外观已保存")
    qapp.processEvents()
    assert hint.property("text") == "测试提示：外观已保存"
    center._autosave_hint.setText("")
    qapp.processEvents()
    assert not hint.property("visible")
    center._autosave_hint.setText("设置自动保存；插件启停需重启后生效")

    # The shared palette reaches every page root when the theme changes.
    from launcher_app.ui.ui_style import refresh_theme
    from launcher_app.ui.ui_tokens import set_theme_mode, theme_mode
    from launcher_app.ui.workspace.quick_theme import refresh_surfaces
    previous = theme_mode()
    try:
        before = root.property("colors")["bg1"]
        set_theme_mode("dark" if previous != "dark" else "light")
        refresh_theme()
        refresh_surfaces()
        qapp.processEvents()
        QTest.qWait(120)
        after = root.property("colors")["bg1"]
        assert after != before
        assert center.game_page.rootObject().property("colors")["bg1"] == after
        assert center.language_page.rootObject().property("colors")["bg1"] == after
    finally:
        set_theme_mode(previous)
        refresh_theme()
        refresh_surfaces()

    folder = Path(request.config.getoption("--ui-artifacts")) / "settings-center"
    folder.mkdir(parents=True, exist_ok=True)
    center.shell.switch_by_label("AI 助手")
    QTest.qWait(150)
    assert center.ai_form.rootObject().findChild(QObject, "strategyPicker") is not None
    assert visible_pages(center) == [center.ai_form]
    assert center.grab().save(str(folder / "wide-ai.png"))
    center.shell.switch_by_label("个性化")
    QTest.qWait(150)
    assert center.grab().save(str(folder / "wide-appearance.png"))


def test_settings_initial_tab_and_narrow_layout(qtbot, qapp, request):
    center = make_center(qtbot, request, {}, initial_tab="语言")
    center.resize(700, 560)
    center.show()
    QTest.qWait(180)
    root = center.surface.rootObject()
    labels = center.shell.menu.items()
    assert center.shell.current_index() == labels.index("语言")
    language = center.language_page.rootObject()
    assert language.property("visible")
    assert language.property("width") <= center.width()
    pages = root.findChild(QObject, "settingsPages")
    assert pages is not None
    assert center.width() - pages.property("width") >= 180
    assert pages.property("width") >= 400
    hint = root.findChild(QObject, "settingsHint")
    assert hint is not None and hint.property("visible")
    assert hint.property("y") + hint.property("height") <= center.height()
    assert hint.property("width") <= center.width()

    folder = Path(request.config.getoption("--ui-artifacts")) / "settings-center"
    folder.mkdir(parents=True, exist_ok=True)
    assert center.grab().save(str(folder / "narrow-language.png"))
    center.shell.switch_by_label("游戏")
    QTest.qWait(150)
    game = center.game_page.rootObject()
    assert game.property("visible") and game.property("width") == pages.property("width")
    assert game.property("contentWidth") <= game.property("width")
    assert center.grab().save(str(folder / "narrow-game.png"))
    center.shell.switch_by_label("个性化")
    QTest.qWait(150)
    appearance = center.appearance_page.rootObject()
    assert appearance.property("visible")
    assert appearance.property("contentWidth") <= appearance.property("width")
    assert center.grab().save(str(folder / "narrow-appearance.png"))


def test_security_section_contains_archive_check_and_browser_assistant(qtbot, qapp, request):
    center = make_center(qtbot, request, {})
    assert center.shell.switch_by_label("安全")
    QTest.qWait(100)
    root = center.security_page.rootObject()
    assert root.findChild(QObject, "defenderScan") is not None
    assert root.findChild(QObject, "scanArchive") is not None
    labels = root.property("labels")
    assert labels["archiveSafety"] == "整合包安全检查"
    assert labels["browserAssistant"] == "浏览器助手"
    assert "info" in labels and "allow" in labels and "token" in labels
    assert root.property("defenderScan") is True
    assert center.browser_page is center.security_page


def test_plugin_qml_settings_page_mounts_in_shared_scene(qtbot, qapp, request):
    from launcher_app.extensions.qml_page import QmlPage, QmlPageBuilder

    source = ('import QtQuick\n'
              'Rectangle { objectName: "fakePluginPage"; property string note: ""; '
              'property bool clients: false }')
    seen = []

    def setup(root):
        root.setProperty("note", "setup-ok")
        seen.append(root)

    descriptor = QmlPage(source, setup)
    meta = {"fake": {"name": "Fake", "has_settings": True, "default_enabled": True}}
    with patch.object(SettingsCenter, "_refresh_java_list"), \
         patch("launcher_app.extensions.plugin_manager.discover_plugins_meta", return_value=meta), \
         patch("launcher_app.extensions.plugin_manager.plugin_settings_page",
               return_value=QmlPageBuilder(descriptor)):
        center = SettingsCenter({})
    request.addfinalizer(center.deleteLater)
    center.resize(900, 620)
    center.show()
    QTest.qWait(150)

    labels = center.shell.menu.items()
    label = next(item for item in labels if item.startswith("插件:"))
    assert center.shell.switch_by_label(label)
    QTest.qWait(150)
    wrapper = center.shell.stack.currentWidget().rootObject()
    content = wrapper.findChild(QObject, "fakePluginPage")
    assert content is not None and content.property("note") == "setup-ok"
    assert seen == [content]
    assert content.window() is center.surface.rootObject().window()
    assert content.property("width") > 0 and content.property("height") > 0
    assert wrapper.property("enabledPlugin") is True

    with patch("settings.center.update_settings") as update:
        wrapper.toggle.emit(False)
        assert update.call_count == 1
    assert center.settings["plugins_disabled"] == ["fake"]
    assert wrapper.property("enabledPlugin") is False
