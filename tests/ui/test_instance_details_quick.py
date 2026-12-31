"""Single-scene instance details: shared shell, lazy pages, resources, plugins, switching."""
import json
from pathlib import Path

from PySide6.QtCore import QObject
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QStackedWidget, QWidget

from launcher_app.core.i18n import t
from launcher_app.extensions.qml_page import QmlPage, QmlPageBuilder
from launcher_app.features import kubejs_tools
from launcher_app.ui import instance_manager as im
from launcher_app.ui import pack_folder_ui
from launcher_app.ui.instance_manager import InstanceManagerDialog
from launcher_app.ui.workspace.quick_window import QuickWindow
from PySide6.QtWidgets import QMessageBox


class LegacyPluginPage(QWidget):
    pass


def make_instance(root: Path, name: str, memory: int = 3):
    folder = root / "versions" / name
    (folder / "mods").mkdir(parents=True)
    (folder / "mods" / "alpha.jar").write_bytes(b"jar")
    (folder / "mods" / "beta.jar.disabled").write_bytes(b"jar")
    (folder / "saves" / "World").mkdir(parents=True)
    (folder / "saves" / "World" / "level.dat").write_bytes(b"world")
    (folder / "kubejs" / "client_scripts").mkdir(parents=True)
    (folder / "kubejs" / "client_scripts" / "hello.js").write_text(
        'console.log("hello instance")', encoding="utf-8")
    shots = folder / "screenshots"
    shots.mkdir()
    image = QImage(64, 48, QImage.Format_RGB32)
    image.fill(QColor("green"))
    assert image.save(str(shots / "shot.png"))
    (folder / "launch_options.json").write_text(
        json.dumps({"memory_gb": memory}), encoding="utf-8")
    return {"id": name, "base": "1.21.1", "loader": "fabric"}


def visible_pages(manager):
    return [handle for handle in manager.shell._items
            if handle is not None and hasattr(handle, "rootObject")
            and handle.rootObject() is not None and handle.rootObject().property("visible")]


def as_list(value):
    return value.toVariant() if hasattr(value, "toVariant") else list(value or [])


def test_instance_details_is_one_shared_quick_scene(qtbot, qapp, tmp_path, monkeypatch, request):
    monkeypatch.setattr("launcher_app.extensions.plugin_manager.instance_sections_for",
                        lambda predicate: [])
    monkeypatch.setattr("launcher_app.ui.screenshot_gallery.load_settings",
                        lambda: {"version_isolation": True})
    record = make_instance(tmp_path, "demo", memory=3)
    manager = InstanceManagerDialog(record, str(tmp_path))
    request.addfinalizer(manager.deleteLater)
    manager.resize(1080, 760)
    manager.show()
    QTest.qWait(220)
    root = manager.surface.rootObject()
    assert root is not None and root.property("objectName") == "instanceDetails"
    assert isinstance(manager, QuickWindow)
    assert manager.findChildren(QStackedWidget) == []
    labels = manager.shell.menu.items()
    for expected in ("概览", "设置", "修改", "导出", "Mod", "数据包", "光影包", "资源包",
                     "指令库", "运行配置", "备份·存档", "游戏截图"):
        assert t(expected) in labels
    assert manager.shell.stack.count() == len(labels)
    assert manager.shell.current_index() == 0
    overview = manager.shell.stack.currentWidget().rootObject()
    assert overview.property("visible") and overview.window() is root.window()
    assert overview.property("heading") == "demo"
    assert {item["label"] for item in overview.property("maintenance")} >= {"修补核心", "补全文件", "重置"}
    assert visible_pages(manager) == [manager.shell.stack.currentWidget()]

    # 修改页通过共享场景加载，仍连接 install。
    assert manager.shell.switch_by_label("修改")
    QTest.qWait(160)
    modify = manager.shell.stack.currentWidget().rootObject()
    assert modify.property("visible") and modify.window() is root.window()
    assert modify.property("version") == "1.21.1"

    # Mod 页在共享场景里，列表与 owner 接口保持。
    assert manager.shell.switch_by_label("Mod")
    QTest.qWait(220)
    mods = manager.shell.stack.currentWidget()
    assert mods.rootObject().property("visible")
    assert len(as_list(mods.root.property("rows"))) == 2
    assert mods.owner is manager and mods.kind == "mods"
    assert manager.mods_list is mods

    # 启动选项读写按实例路径落盘；编辑器与保存信号仍可用。
    assert manager.shell.switch_by_label("设置")
    QTest.qWait(180)
    options = manager.shell.stack.currentWidget()
    assert options.rootObject().property("visible")
    assert options.root.property("memory") == 3
    options.root.setProperty("memory", 5)
    options.root.save.emit()
    qapp.processEvents()
    saved = json.loads((tmp_path / "versions" / "demo" / "launch_options.json").read_text(encoding="utf-8"))
    assert saved["memory_gb"] == 5

    # 运行配置把 ai_pin_sensitive 标在共享 surface 上。
    assert manager.shell.switch_by_label("运行配置")
    QTest.qWait(180)
    config = manager.shell.stack.currentWidget().rootObject()
    assert config.property("status") and config.window() is root.window()
    assert manager.surface.property("ai_pin_sensitive")
    assert manager.shell.switch_by_label("设置")
    QTest.qWait(120)
    assert not manager.surface.property("ai_pin_sensitive")

    # 导出、指令库、备份、截图都在同一场景。
    assert manager.shell.switch_by_label("导出")
    QTest.qWait(150)
    export = manager.shell.stack.currentWidget().rootObject()
    assert export.property("visible") and export.property("heading").startswith("导出整合包")
    assert manager.shell.switch_by_label("指令库")
    QTest.qWait(200)
    commands = manager.shell.stack.currentWidget().rootObject()
    assert commands.property("visible") and commands.window() is root.window()
    assert commands.findChild(QObject, "category") is not None
    assert manager.shell.switch_by_label("备份·存档")
    QTest.qWait(200)
    backups = manager.shell.stack.currentWidget()
    assert backups.rootObject().property("visible")
    assert backups.backups_dir == tmp_path / "backups" / "demo"
    assert manager.shell.switch_by_label("游戏截图")
    QTest.qWait(250)
    gallery = manager.shell.stack.currentWidget().rootObject()
    qtbot.waitUntil(lambda: len(as_list(gallery.property("images"))) == 1)
    assert gallery.property("visible") and gallery.window() is root.window()

    folder = Path(request.config.getoption("--ui-artifacts")) / "instance-details"
    folder.mkdir(parents=True, exist_ok=True)
    manager.shell.switch_by_label("概览")
    QTest.qWait(220)
    assert manager.grab().save(str(folder / "wide-overview.png"))
    max_width = root.findChild(QObject, "instancePages").property("width")
    for index in range(len(labels)):
        manager.shell.switch_to(index)
        qapp.processEvents()
    assert visible_pages(manager) == [manager.shell.stack.currentWidget()]
    assert root.findChild(QObject, "instancePages").property("width") == max_width


def test_instance_details_plugin_pages_use_scene(qtbot, qapp, tmp_path, monkeypatch, request):
    record = make_instance(tmp_path, "plugins")
    seen = []

    def setup(root):
        root.setProperty("note", "instance-plugin-ok")
        seen.append(root)

    plugin = QmlPage('import QtQuick\nRectangle { objectName: "instancePluginPage"; '
                     'property string note: "" }', setup)
    def sections(host):
        return [
            ("KubeJS 工具", lambda ctx: kubejs_tools.build_scene(ctx.instance_dir, "client"), "kubejs_tools"),
            ("QML 插件", QmlPageBuilder(plugin), "third_party"),
        ]

    monkeypatch.setattr(im, "_plugin_instance_sections", sections)
    manager = InstanceManagerDialog(record, str(tmp_path))
    request.addfinalizer(manager.deleteLater)
    manager.resize(1000, 700)
    manager.show()
    QTest.qWait(220)
    root = manager.surface.rootObject()
    labels = manager.shell.menu.items()
    assert labels[8:10] == ["KubeJS 工具", "QML 插件"]

    assert manager.shell.switch_by_label("KubeJS 工具")
    QTest.qWait(220)
    kube = manager.shell.stack.currentWidget()
    kube_root = kube.rootObject()
    assert kube_root.property("visible") and kube_root.window() is root.window()
    assert kube._controller.paths
    kube_root.choose.emit(0)
    qapp.processEvents()
    assert "hello instance" in kube_root.property("sourceText")
    assert not manager._legacy_host.isVisible()

    assert manager.shell.switch_by_label("QML 插件")
    QTest.qWait(200)
    inline = root.findChild(QObject, "instancePluginPage")
    assert inline is not None and seen == [inline]
    assert inline.property("note") == "instance-plugin-ok"
    assert inline.property("visible") and not manager._legacy_host.isVisible()

    assert manager.shell.switch_by_label("概览")
    QTest.qWait(150)
    assert not manager._legacy_host.isVisible()

    # Rebuilding for another instance replays the QML pages in the shared scene.
    manager.set_instance(make_instance(tmp_path, "plugins-second"), str(tmp_path))
    QTest.qWait(200)
    assert not manager._legacy_host.isVisible()
    assert manager.findChild(LegacyPluginPage) is None


def test_instance_details_switch_and_narrow_layout(qtbot, qapp, tmp_path, monkeypatch, request):
    monkeypatch.setattr("launcher_app.extensions.plugin_manager.instance_sections_for",
                        lambda predicate: [])
    first = make_instance(tmp_path, "first", memory=3)
    second = make_instance(tmp_path, "second", memory=7)
    manager = InstanceManagerDialog(first, str(tmp_path))
    request.addfinalizer(manager.deleteLater)
    manager.resize(700, 560)
    manager.show()
    QTest.qWait(200)
    root = manager.surface.rootObject()
    pages = root.findChild(QObject, "instancePages")
    assert pages is not None
    assert manager.width() - pages.property("width") >= 160
    assert pages.property("width") >= 440
    assert manager.shell.switch_by_label("设置")
    QTest.qWait(160)
    assert manager.shell.stack.currentWidget().root.property("memory") == 3
    first_shell = manager.shell
    first_root = manager.shell.stack.currentWidget().root

    manager.set_instance(second, str(tmp_path))
    QTest.qWait(200)
    assert manager.shell is not first_shell
    assert manager.inst_id == "second" and manager.shell.current_index() == 0
    assert manager.shell.stack.count() == len(manager.shell.menu.items())
    assert manager.shell.switch_by_label("设置")
    QTest.qWait(160)
    assert manager.shell.stack.currentWidget().root.property("memory") == 7
    from shiboken6 import isValid
    assert not isValid(first_root)
    assert manager.shell.switch_by_label("概览")
    QTest.qWait(160)
    overview = manager.shell.stack.currentWidget().rootObject()
    assert overview.property("visible") and overview.property("width") <= pages.property("width") + 1
    folder = Path(request.config.getoption("--ui-artifacts")) / "instance-details"
    folder.mkdir(parents=True, exist_ok=True)
    assert manager.grab().save(str(folder / "narrow-overview.png"))
    assert manager.shell.switch_by_label("Mod")
    QTest.qWait(220)
    assert manager.grab().save(str(folder / "narrow-mods.png"))


def test_instance_details_pack_folder_page_is_shared(qtbot, qapp, tmp_path, monkeypatch, request):
    record = make_instance(tmp_path, "packs")
    folder = tmp_path / "versions" / "packs"
    (folder / "ysm").mkdir()
    (folder / "ysm" / "skin.png").write_bytes(b"png")
    statuses = []
    opened = []

    def sections(host):
        return [("皮肤(YSM)", lambda ctx: pack_folder_ui.pack_folder_scene(
            str(folder / "ysm"), title="YSM 皮肤", exts=(".png", ".model", ".json"),
            unit="张", open_label="打开皮肤目录", hint="测试用皮肤目录",
            on_status=statuses.append, open_dir=opened.append), "ysm_skins")]

    monkeypatch.setattr(im, "_plugin_instance_sections", sections)
    monkeypatch.setattr(pack_folder_ui, "action_question", lambda *args, **kwargs: QMessageBox.Yes)
    manager = InstanceManagerDialog(record, str(tmp_path))
    request.addfinalizer(manager.deleteLater)
    manager.resize(1000, 700)
    manager.show()
    QTest.qWait(220)
    labels = manager.shell.menu.items()
    assert "皮肤(YSM)" in labels
    assert manager.shell.switch_by_label("皮肤(YSM)")
    QTest.qWait(220)
    page = manager.shell.stack.currentWidget()
    root = page.rootObject()
    controller = page._controller
    assert root.property("visible") and root.window() is manager.surface.rootObject().window()
    assert not manager._legacy_host.isVisible()
    rows = as_list(root.property("entries"))
    assert [row["label"] for row in rows] == ["skin.png"]
    assert rows[0]["path"] == str(folder / "ysm" / "skin.png")

    controller.open_folder()
    assert opened == [str(folder / "ysm")]
    incoming = tmp_path / "new.png"
    incoming.write_bytes(b"new")
    controller.import_paths([str(incoming)])
    assert (folder / "ysm" / "new.png").is_file()
    assert len(as_list(root.property("entries"))) == 2
    assert statuses

    root.setProperty("selected", [str(folder / "ysm" / "new.png")])
    root.erase.emit()
    qapp.processEvents()
    assert not (folder / "ysm" / "new.png").exists()
    assert len(as_list(root.property("entries"))) == 1
    folder_out = Path(request.config.getoption("--ui-artifacts")) / "instance-details"
    folder_out.mkdir(parents=True, exist_ok=True)
    assert manager.grab().save(str(folder_out / "shared-pack-folder.png"))
