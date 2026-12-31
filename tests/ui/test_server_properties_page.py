from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QWidget

from launcher_app.servers import server_properties_io as sp_io
from launcher_app.servers import server_properties as sp
from launcher_app.servers.server_properties_ui import ServerPropertiesDialog, edit_server_properties


ORIGINAL = 'motd=Original\nserver-port=25565\nonline-mode=true\nlevel-name=world\ncustom-key=keep\n'


def server_root(tmp_path):
    root = tmp_path / 'server'
    root.mkdir()
    (root / 'server.properties').write_text(ORIGINAL, encoding='utf-8')
    return root


def embedded_editor(hub, root):
    dialog = ServerPropertiesDialog(str(root), hub.owner, tabs=hub.tabs)
    task_id = hub.begin_task('编辑服务端属性', page=dialog, cancel=dialog.reject)
    hub.update_task(task_id, state='running')
    hub.show_task(task_id)
    return dialog, task_id


def test_embedded_save_returns_only_changes_and_creates_backup(hub, qtbot, tmp_path):
    root = server_root(tmp_path)
    def save():
        dialog = hub.owner._server_properties_dialogs[0]
        assert not isinstance(dialog, QWidget)
        assert dialog.form.window() is hub.tabs.quickWindow()
        dialog.form.edited.emit('motd', 'Updated')
        dialog._on_save()
    QTimer.singleShot(50, save)
    result = edit_server_properties(str(root), hub.owner)
    assert result['ok']
    assert result['changes'] == {'motd': 'Updated'}
    values = sp_io.read_values(str(root))
    assert values['motd'] == 'Updated'
    assert values['custom-key'] == 'keep'
    assert (root / 'server.properties.bak').read_text(encoding='utf-8') == ORIGINAL
    assert hub.owner._server_properties_dialogs == []
    record = next(record for record in hub.tasks.values() if isinstance(record.page, ServerPropertiesDialog))
    assert record.state == 'completed'


def test_embedded_close_tab_restores_pending_then_cancel_does_not_write(hub, qtbot, tmp_path):
    root = server_root(tmp_path)
    def cancel():
        dialog = hub.owner._server_properties_dialogs[0]
        dialog.form.edited.emit('motd', 'Not saved')
        hub.tabs.removeTab(hub.tabs.indexOf(dialog))
        assert not dialog._closing
        hub.show_task(dialog._status_task_id)
        assert dialog.isVisible()
        assert dialog._pending == {'motd': 'Not saved'}
        dialog.reject()
    QTimer.singleShot(50, cancel)
    result = edit_server_properties(str(root), hub.owner)
    assert not result['ok']
    assert result['changes'] == {}
    assert sp_io.read_values(str(root))['motd'] == 'Original'


def test_embedded_empty_save_keeps_editor_active(hub, qtbot, tmp_path):
    root = server_root(tmp_path)
    dialog, task_id = embedded_editor(hub, root)
    dialog._on_save()
    assert dialog.form.property('status') == '没有任何改动。'
    assert not dialog._closing
    assert hub.tasks[task_id].state == 'running'
    dialog.reject()


def test_dangerous_change_uses_inline_confirmation(hub, qtbot, tmp_path):
    root = server_root(tmp_path)
    dialog, task_id = embedded_editor(hub, root)
    dialog.form.edited.emit('level-name', 'new-world')
    dialog._on_save()
    assert not dialog._closing
    assert dialog.form.property('confirmPending') is True
    assert sp.label_for('level-name') in dialog.form.property('confirmText')
    assert sp_io.read_values(str(root))['level-name'] == 'world'
    dialog.form.setProperty('confirmPending', False)
    assert sp_io.read_values(str(root))['level-name'] == 'world'
    dialog._on_save()
    dialog.form.confirmSave.emit()
    assert dialog._accepted
    assert dialog.changes == {'level-name': 'new-world'}
    assert sp_io.read_values(str(root))['level-name'] == 'new-world'
    assert hub.tasks[task_id].state == 'completed'


def test_standalone_save_still_returns_result(tmp_path, qtbot):
    root = server_root(tmp_path)
    parent = QWidget()
    qtbot.addWidget(parent)
    def save():
        dialog = parent._server_properties_dialogs[0]
        dialog.form.edited.emit('server-port', '25566')
        dialog._on_save()
    QTimer.singleShot(50, save)
    result = edit_server_properties(str(root), parent)
    assert result['ok']
    assert result['changes'] == {'server-port': '25566'}
    assert sp_io.read_values(str(root))['server-port'] == '25566'


def test_running_server_is_rejected_before_creating_editor(hub, qtbot, tmp_path, monkeypatch):
    root = server_root(tmp_path)
    monkeypatch.setattr('launcher_app.servers.server_properties_ui.sp_io.server_running', lambda _root: True)
    result = edit_server_properties(str(root), hub.owner)
    assert not result['ok']
    assert hub.tasks == {}
    assert not hasattr(hub.owner, '_server_properties_dialogs')
