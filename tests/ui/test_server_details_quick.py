"""Single-scene server details: shared shell, lazy sections, advanced group, forms."""
import json
from pathlib import Path

from PySide6.QtCore import QObject
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QStackedWidget

from launcher_app.ui.workspace.quick_window import QuickWindow
from launcher_app.servers.server_details import ServerDetailsView


def make_record(tmp_path: Path):
    server_dir = tmp_path / "server"
    (server_dir / "mods").mkdir(parents=True)
    (server_dir / "mods" / "alpha.jar").write_bytes(b"jar")
    (server_dir / "mods" / "beta.jar.disabled").write_bytes(b"jar")
    (server_dir / "kubejs" / "server_scripts").mkdir(parents=True)
    (server_dir / "kubejs" / "server_scripts" / "hello.js").write_text(
        'console.log("hello server")', encoding="utf-8")
    (server_dir / "world").mkdir()
    (server_dir / "world" / "level.dat").write_bytes(b"world")
    (server_dir / "server.properties").write_text("server-port=25565\n", encoding="utf-8")
    package = tmp_path / "package"
    package.mkdir()
    (package / ".amcl-server.json").write_text(
        json.dumps({"name": "Test", "report": {}, "ui_state": {}}), encoding="utf-8")
    return {"id": "package", "name": "Test", "path": str(server_dir),
            "packagePath": str(package), "report": {"loader": "fabric",
            "minecraftVersion": "1.21.1", "verification": {"label": "已确认"}},
            "candidate": False}


def visible_pages(view):
    return [handle for handle in view.shell._items
            if handle is not None and hasattr(handle, "rootObject")
            and handle.rootObject() is not None and handle.rootObject().property("visible")]


def as_list(value):
    return value.toVariant() if hasattr(value, "toVariant") else list(value or [])


def test_server_details_is_one_shared_quick_scene(qtbot, qapp, tmp_path, request):
    record = make_record(tmp_path)
    view = ServerDetailsView()
    request.addfinalizer(view.deleteLater)
    view.resize(940, 660)
    view.show()
    QTest.qWait(180)
    root = view.surface.rootObject()
    assert root is not None and root.property("objectName") == "serverDetails"
    assert isinstance(view, QuickWindow)
    assert view.findChildren(QStackedWidget) == []
    # Placeholder fills the shared scene until a server is selected.
    assert view.shell is None
    placeholder = view._placeholder.rootObject()
    assert placeholder.property("visible") and placeholder.property("heading") == "未选择服务端。"
    assert placeholder.window() is root.window()

    assert view.set_server(record) is None
    assert view.shell is not None and view.shell.current_index() == 0
    labels = view.shell.menu.items()
    assert labels[:5] == ["概览", "Mod", "玩家名单", "运行配置", "备份·存档"]
    assert any("高级选项" in label for label in labels)
    assert "server.properties" in labels and "诊断" in labels and "KubeJS 工具" in labels
    assert view.shell.stack.count() == len(labels)
    overview = view.shell.stack.currentWidget().rootObject()
    assert overview.property("visible") and overview.window() is root.window()
    assert not placeholder.property("visible")
    assert visible_pages(view) == [view.shell.stack.currentWidget()]
    assert "Test" in overview.property("summary") and "fabric" in overview.property("summary")

    # Sidebar click on the group header toggles the collapsible advanced group.
    group_index = next(i for i, label in enumerate(labels) if "高级选项" in label)
    properties_index = labels.index("server.properties")
    assert view.shell.stack.widget(properties_index) is None   # lazy grouped page
    root.chosen.emit(group_index)
    qapp.processEvents()
    QTest.qWait(100)
    assert view.shell.menu.is_group_open("advanced")
    assert view.shell.menu.item_visible(properties_index)
    assert view.shell.current_index() == 0
    saved = json.loads((tmp_path / "package" / ".amcl-server.json").read_text(encoding="utf-8"))
    assert saved["ui_state"]["advanced_open"] is True

    # Switching into the advanced group expands it if needed and loads pages on demand.
    assert view.shell.switch_by_label("server.properties")
    QTest.qWait(120)
    properties = view.shell.stack.widget(properties_index)
    assert properties is not None and properties.rootObject().property("visible")
    assert properties.rootObject().property("heading") == "server.properties"
    assert properties.rootObject().property("body").startswith("文件：")

    # Player form edits write through the shared scene root.
    players_index = labels.index("玩家名单")
    assert view.shell.stack.widget(players_index) is None
    assert view.shell.switch_by_label("玩家名单")
    QTest.qWait(120)
    players = view.shell.stack.widget(players_index)
    form = players.rootObject()
    assert form.window() is root.window() and form.property("visible")
    form.change.emit("whitelist", "Steve", True)
    qapp.processEvents()
    whitelist = json.loads((tmp_path / "server" / "whitelist.json").read_text(encoding="utf-8"))
    assert [row["name"] for row in whitelist] == ["Steve"]
    form.change.emit("whitelist", "Steve", False)
    qapp.processEvents()
    assert json.loads((tmp_path / "server" / "whitelist.json").read_text(encoding="utf-8")) == []

    # Runtime form owns the JVM settings page root.
    assert view.shell.switch_by_label("运行配置")
    QTest.qWait(120)
    runtime = view.shell.stack.currentWidget().rootObject()
    assert runtime.property("visible") and "Minecraft" in runtime.property("facts")

    # KubeJS viewer controller attaches to a page in the same scene.
    assert view.shell.switch_by_label("KubeJS 工具")
    QTest.qWait(120)
    kube = view.shell.current_index()
    kube_handle = view.shell.stack.widget(kube)
    kube_root = kube_handle.rootObject()
    assert kube_root.property("visible") and kube_root.window() is root.window()
    assert kube_handle._controller.paths
    kube_root.choose.emit(0)
    qapp.processEvents()
    assert "hello server" in kube_root.property("sourceText")

    folder = Path(request.config.getoption("--ui-artifacts")) / "server-details"
    folder.mkdir(parents=True, exist_ok=True)
    assert view.grab().save(str(folder / "wide-kubejs.png"))
    view.shell.switch_by_label("概览")
    QTest.qWait(150)
    assert view.grab().save(str(folder / "wide-overview.png"))

    # Rebuilding for another server keeps the single scene and restores group state.
    first_shell = view.shell
    assert view.set_server(None) is None
    assert view.shell is None and placeholder.property("visible")
    assert as_list(root.property("entries")) == []
    assert not root.findChild(QObject, "serverMenu").property("visible")
    view.set_server(record)
    assert view.shell is not None and view.shell is not first_shell
    assert view.shell.menu.is_group_open("advanced")
    assert as_list(root.property("entries"))
    assert root.findChild(QObject, "serverMenu").property("visible")
    assert visible_pages(view) == [view.shell.stack.currentWidget()]


def test_server_details_narrow_layout(qtbot, qapp, tmp_path, request):
    record = make_record(tmp_path)
    view = ServerDetailsView()
    request.addfinalizer(view.deleteLater)
    view.resize(700, 560)
    view.show()
    view.set_server(record)
    QTest.qWait(180)
    root = view.surface.rootObject()
    pages = root.findChild(QObject, "serverDetailPages")
    overview = view.shell.stack.currentWidget().rootObject()
    assert pages is not None
    assert view.width() - pages.property("width") >= 160
    assert pages.property("width") >= 450
    assert overview.property("width") <= pages.property("width") + 1
    assert overview.property("visible")
    folder = Path(request.config.getoption("--ui-artifacts")) / "server-details"
    folder.mkdir(parents=True, exist_ok=True)
    assert view.grab().save(str(folder / "narrow-overview.png"))
    assert view.shell.switch_by_label("玩家名单")
    QTest.qWait(150)
    players = view.shell.stack.currentWidget().rootObject()
    assert players.property("visible") and players.property("width") <= pages.property("width") + 1
    assert view.grab().save(str(folder / "narrow-players.png"))
