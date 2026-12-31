from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QHelpEvent
from PySide6.QtWidgets import QApplication, QStyleOptionViewItem, QToolTip
from launcher_app.ui.instance_manager import InstanceManagerDialog


def test_card_actions_target_clicked_resource_and_selected_world(qtbot, tmp_path, request):
    root = tmp_path / 'versions' / 'trial'
    mods = root / 'mods'
    mods.mkdir(parents=True)
    for name in ('first.jar', 'second.jar'):
        (mods / name).write_bytes(name.encode())
    saves = root / 'saves'
    for world in ('A', 'B'):
        (saves / world / 'datapacks').mkdir(parents=True)
    manager = InstanceManagerDialog({'id': 'trial', 'base': '1.20.1', 'loader': 'fabric'}, str(tmp_path))
    request.addfinalizer(manager.deleteLater)
    page = manager._build_mods_tab()
    request.addfinalizer(page.deleteLater)
    page.resize(750, 400)
    page.show()
    page.root.action.emit("disable", ["second.jar"])
    assert (mods / "second.jar.disabled").exists() and (mods / "first.jar").exists()

    pack_pages = [manager._build_pack_tab(kind) for kind in ('datapack', 'shader')]
    for pack_page in pack_pages:
        request.addfinalizer(pack_page.deleteLater)
    manager._pack_lists["datapack"].root.worldPicked.emit("B")
    pack = tmp_path / 'test.zip'
    pack.write_bytes(b'example')
    manager._pack_lists['datapack'].import_files([str(pack)])
    assert (saves / 'B' / 'datapacks' / 'test.zip').is_file()
    assert not (saves / 'A' / 'datapacks' / 'test.zip').exists()
    assert len(manager._pack_lists['datapack'].root.property('rows')) == 1
    assert len(manager._pack_lists['shader'].root.property('rows')) == 0

def test_history_dialog_undo_then_clear_requires_confirmation(qtbot, tmp_path, monkeypatch, request):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton
    from launcher_app.instances.resource_history import ResourceHistory
    from launcher_app.ui import instance_resource_actions

    root = tmp_path / 'versions' / 'history'
    mods = root / 'mods'
    mods.mkdir(parents=True)
    file = mods / 'a.jar'
    file.write_bytes(b'old')
    history = ResourceHistory(root)
    history.apply('delete', {'mods/a.jar': None})
    manager = InstanceManagerDialog({'id': 'history', 'base': '1.20.1'}, str(tmp_path))
    request.addfinalizer(manager.deleteLater)
    from launcher_app.ui.workspace.quick_dialog import QuickDialog
    def interact(dialog):
        root = dialog.content
        root.undo.emit(root.property("rows")[0]["entry"])
        assert file.read_bytes() == b"old" and len(history.records()) == 2
        root.setProperty("confirming", True)
        root.setProperty("confirming", False)
        assert len(history.records()) == 2
        root.clearConfirmed.emit()
        assert file.read_bytes() == b"old" and not history.records()
    monkeypatch.setattr(QuickDialog, "exec", interact)
    manager._show_resource_history()


def test_resource_delete_uses_inline_confirmation(qtbot, tmp_path, request):
    root = tmp_path / 'versions' / 'trial'
    mods = root / 'mods'
    mods.mkdir(parents=True)
    (mods / 'a.jar').write_bytes(b'jar')
    manager = InstanceManagerDialog({'id': 'trial', 'base': '1.20.1', 'loader': 'fabric'}, str(tmp_path))
    request.addfinalizer(manager.deleteLater)
    page = manager._build_mods_tab()
    request.addfinalizer(page.deleteLater)
    scene = page.rootObject()
    confirm = scene.findChild(QObject, "resourceDeleteConfirm")
    assert confirm is not None and not confirm.property("visible")
    scene.action.emit("delete", ["a.jar"])
    assert confirm.property("visible")
    scene.findChild(QObject, "resourceDeleteConfirmCancel").clicked.emit()
    assert not confirm.property("visible") and (mods / "a.jar").exists()
    scene.action.emit("delete", ["a.jar"])
    scene.findChild(QObject, "resourceDeleteConfirmYes").clicked.emit()
    assert not (mods / "a.jar").exists()
