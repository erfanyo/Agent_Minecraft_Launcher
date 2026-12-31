from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QListWidget, QListWidgetItem
from launcher_app.ui.workspace.instance_library import InstanceLibrary


def test_quick_view_uses_existing_selection_activation_and_context_target(qtbot, request):
    from PySide6.QtCore import QObject, QMetaObject
    source = QListWidget()
    qtbot.addWidget(source)
    for key in ("alpha", "beta"):
        item = QListWidgetItem(key)
        item.setData(Qt.ItemDataRole.UserRole, {"id": key, "base": "1.21.1"})
        source.addItem(item)
    view = InstanceLibrary(source, None)
    request.addfinalizer(view.deleteLater)
    view.resize(400, 230)
    view.show()
    point = QPoint(52, 90)
    qtbot.waitUntil(lambda: view.item_at_global(view.mapToGlobal(point)) is source.item(1))
    QTest.mouseClick(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    assert source.currentRow() == 1
    with qtbot.waitSignal(source.itemActivated):
        QTest.keyClick(view, Qt.Key.Key_Return)
    with qtbot.waitSignal(view.menu_requested) as menu:
        QTest.mouseClick(view, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, point)
    assert menu.args[0]["id"] == "beta"
    context = view.rootObject().findChild(QObject, "instanceContextMenu")
    if context is not None:
        QMetaObject.invokeMethod(context, "close")
        qtbot.wait(50)
    source.clear()
    assert view.item_at_global(view.mapToGlobal(point)) is None
    view.close()
    qtbot.wait(50)


def test_path_popup_can_show_multiple_rows_above_toolbar_height(qtbot, request):
    from PySide6.QtCore import QObject, QMetaObject, Q_ARG, Qt
    from launcher_app.ui.workspace.quick_window import QuickWindow

    paths = [{"label": label, "path": label} for label in ("current", "alternate", "__add__")]
    view = QuickWindow("StorageSelector.qml", {
        "labels": {"caption": "Path", "remove": "Remove"}, "paths": paths,
    })
    request.addfinalizer(view.deleteLater)
    view.resize(480, 38)
    view.show()
    picker = view.rootObject().findChild(QObject, "game_dir_combo")
    popup = next(c for c in picker.findChildren(QObject)
                 if c.metaObject().className().startswith("Popup_QMLTYPE"))
    QMetaObject.invokeMethod(popup, "open", Qt.ConnectionType.DirectConnection)
    # The detached popup sizes against the screen, so it can show every row even
    # though the toolbar view is only one row tall.
    qtbot.waitUntil(lambda: popup.property("height") > view.height() * 2)
    # offscreen never maps a Popup.Window visible, so drive the selection contract
    # via the activated signal instead of keyboard navigation into the popup.
    picker.setProperty("currentIndex", 1)
    with qtbot.waitSignal(view.rootObject().selected) as result:
        QMetaObject.invokeMethod(picker, "activated", Qt.ConnectionType.DirectConnection, Q_ARG(int, 1))
    assert result.args == ["alternate"]


def test_native_instance_menu_submenu_emits_selected_instance_command(qtbot, request):
    from PySide6.QtCore import QMetaObject, QObject

    source = QListWidget()
    qtbot.addWidget(source)
    inst = {"id": "alpha", "base": "1.21.1", "loader": "fabric"}
    item = QListWidgetItem("alpha")
    item.setData(Qt.ItemDataRole.UserRole, inst)
    source.addItem(item)
    view = InstanceLibrary(source, None)
    request.addfinalizer(view.deleteLater)
    view.resize(400, 230)
    view.show()
    entries = [{
        "kind": "submenu",
        "label": "一键配置",
        "children": [
            {"kind": "command", "key": "bridge", "label": "Bridge Mod（推荐）…"},
            {"kind": "command", "key": "rcon", "label": "RCON（临时方案）…", "hint": "需要局域网"},
        ],
    }, {"kind": "command", "key": "rename", "label": "重命名实例…"}]
    view.open_menu(inst, entries, view.mapToGlobal(QPoint(80, 40)))
    root = view.rootObject()
    menu = root.findChild(QObject, "instanceContextMenu")
    assert menu is not None
    qtbot.waitUntil(lambda: bool(menu.property("visible")))
    assert menu.property("count") == 2
    submenu = root.findChild(QObject, "instanceContextSubmenu")
    assert submenu is not None
    assert submenu.property("title") == "一键配置"
    assert QMetaObject.invokeMethod(submenu, "open")
    qtbot.waitUntil(lambda: bool(submenu.property("visible")))
    try:
        stack = [submenu.property("contentItem")]
        items = []
        while stack:
            current = stack.pop()
            assert current is not None
            if current.objectName() == "instanceMenuItem":
                items.append(current)
            stack.extend(current.childItems())
        bridge = next(item for item in items if item.property("commandKey") == "bridge")
        rcon = next(item for item in items if item.property("commandKey") == "rcon")
        assert rcon.property("hint") == "需要局域网"
        with qtbot.waitSignal(view.command_requested) as command:
            bridge.triggered.emit()
        assert command.args == [inst, "bridge"]
    finally:
        QMetaObject.invokeMethod(submenu, "close")
        QMetaObject.invokeMethod(menu, "close")


def test_instance_catalog_keeps_quick_model_and_selection_contract(qtbot, request):
    from PySide6.QtWidgets import QWidget
    from launcher_app.ui.workspace.instance_catalog import InstanceCatalog, InstanceItem

    source = InstanceCatalog()
    assert not isinstance(source, QWidget)
    view = InstanceLibrary(source, None)
    request.addfinalizer(view.deleteLater)
    for key in ("alpha", "beta"):
        item = InstanceItem(key)
        item.setData(Qt.ItemDataRole.UserRole, {"id": key, "base": "1.21.1"})
        source.addItem(item)
    assert source.count() == 2
    assert source.model().data(source.model().index(1, 0)) == "beta"
    source.setCurrentRow(1)
    view.sync_selection()
    assert source.currentItem().data(Qt.ItemDataRole.UserRole)["id"] == "beta"
    assert view.rootObject().property("selection") == 1

    # LibraryActions blocks only compatibility selection signals while rebuilding.
    source.blockSignals(True)
    source.clear()
    replacement = InstanceItem("beta")
    replacement.setData(Qt.ItemDataRole.UserRole, {"id": "beta", "base": "1.21.4"})
    source.addItem(replacement)
    source.setCurrentItem(replacement)
    source.blockSignals(False)
    view.sync_selection()
    assert source.currentRow() == 0
    assert view.rootObject().property("selection") == 0
    with qtbot.waitSignal(source.itemActivated) as activated:
        view.rootObject().activateRow.emit(0)
    assert activated.args[0] is replacement
    source.setCurrentRow(-1)
    assert source.currentItem() is None


def test_quick_instance_drop_accepts_only_local_directories(qtbot, tmp_path, request):
    from PySide6.QtCore import QUrl
    from launcher_app.ui.workspace.instance_catalog import InstanceCatalog

    source = InstanceCatalog()
    view = InstanceLibrary(source, None)
    request.addfinalizer(view.deleteLater)
    drops = []
    source.folders_dropped.connect(drops.append)
    folder = QUrl.fromLocalFile(str(tmp_path))
    view.rootObject().foldersDropped.emit([folder, folder])
    assert len(drops) == 1 and len(drops[0]) == 1
    from pathlib import Path
    assert Path(drops[0][0]) == tmp_path

    file_path = tmp_path / "not-a-folder.zip"
    file_path.write_text("archive", encoding="utf-8")
    view.rootObject().foldersDropped.emit([QUrl.fromLocalFile(str(file_path))])
    view.rootObject().foldersDropped.emit([QUrl("https://example.com/instance")])
    assert len(drops) == 1
