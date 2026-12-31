import zipfile
import pytest
from PySide6.QtWidgets import QMessageBox, QWidget
from launcher_app.resources.export_modpack import PackExportDialog, open_pack_export

pytestmark = pytest.mark.ui


@pytest.mark.parametrize('format', ['zip', 'curseforge', 'mrpack'])
def test_export_runs_in_worker_and_reports_to_status_ball(hub, qtbot, tmp_path, monkeypatch, format, request):
    monkeypatch.setattr('launcher_app.ui.ui_notifications.notifications_enabled', lambda: True)
    source = tmp_path / 'instance'
    (source / 'config').mkdir(parents=True)
    file = source / 'config/example.txt'
    file.write_text('sample config')
    dialog = PackExportDialog('测试实例', str(source), base='1.21.1', loader='fabric', loader_version='0.19.5')
    request.addfinalizer(dialog._surface.deleteLater)
    output = tmp_path / ('output.mrpack' if format == 'mrpack' else 'output.zip')
    dialog.root.setProperty("output", str(output))
    dialog.root.setProperty("format", format)
    monkeypatch.setattr(dialog, '_selected_files', lambda: [(str(file), 'config/example.txt')])
    dialog._do_export()
    task_id = dialog._status_task_id
    qtbot.waitUntil(lambda: hub.tasks[task_id].state in ('completed', 'failed'), timeout=5000)
    assert hub.tasks[task_id].state == 'completed', hub.tasks[task_id].message
    with zipfile.ZipFile(output) as archive:
        assert any(name.endswith('config/example.txt') for name in archive.namelist())
    assert file.read_text() == 'sample config'


def test_existing_export_is_not_overwritten(hub, qtbot, tmp_path, monkeypatch, request):
    monkeypatch.setattr('launcher_app.ui.ui_notifications.notifications_enabled', lambda: True)
    source = tmp_path / 'source'
    source.mkdir()
    dialog = PackExportDialog('实例', str(source))
    request.addfinalizer(dialog._surface.deleteLater)
    output = tmp_path / 'existing.zip'
    output.write_bytes(b'original')
    dialog.root.setProperty("output", str(output))
    dialog.root.setProperty("format", "zip")
    monkeypatch.setattr(dialog, '_selected_files', lambda: [('unused', 'config/file.txt')])
    dialog._do_export()
    assert output.read_bytes() == b'original'
    assert hub.tasks == {}


def embedded_page(hub, tmp_path, *, server_mode=False):
    source = tmp_path / 'instance'
    (source / 'config').mkdir(parents=True, exist_ok=True)
    file = source / 'config/example.txt'
    file.write_text('sample config', encoding='utf-8')
    dialog = PackExportDialog('测试实例', str(source), base='1.21.1', loader='fabric',
                              loader_version='0.19.5', server_mode=server_mode, tabs=hub.tabs)
    assert not isinstance(dialog, QWidget)
    assert dialog.root.window() is hub.tabs.quickWindow()
    task_id = hub.begin_task('导出整合包', page=dialog, cancel=dialog._cancel_or_close)
    hub.update_task(task_id, state='idle')
    hub.show_task(task_id)
    return dialog, task_id, file


def test_embedded_export_reuses_editor_and_task(hub, qtbot, tmp_path, monkeypatch):
    dialog, task_id, file = embedded_page(hub, tmp_path)
    output = tmp_path / 'embedded.zip'
    dialog.root.setProperty('output', str(output))
    dialog.root.setProperty('format', 'zip')
    monkeypatch.setattr(dialog, '_selected_files', lambda: [(str(file), 'config/example.txt')])
    dialog._do_export()
    qtbot.waitUntil(lambda: hub.tasks[task_id].state == 'completed', timeout=5000)
    assert hub.tasks[task_id].page is dialog
    assert hub.tabs.count() == 1
    assert dialog.root.property('enabled')
    assert dialog.root.property('message') == f'导出完成：{output}'
    with zipfile.ZipFile(output) as archive:
        assert 'instance/config/example.txt' in archive.namelist()


def test_hide_export_page_keeps_task(hub, qtbot, tmp_path):
    dialog, task_id, _file = embedded_page(hub, tmp_path)
    hub.update_task(task_id, state='running')
    dialog.reject()
    assert hub.tasks[task_id].state == 'running'
    assert not hub.details.isVisible()
    hub.show_task(task_id)
    assert dialog.isVisible()


def test_embedded_hide_without_details_window_keeps_task(hub, qtbot, tmp_path, monkeypatch):
    from unittest.mock import Mock
    dialog, task_id, _file = embedded_page(hub, tmp_path)
    hub.update_task(task_id, state='running')
    dock = Mock()
    monkeypatch.setattr(hub, 'details', None)
    monkeypatch.setattr(hub.owner, 'ai_dock', dock, raising=False)
    dialog.reject()
    dock.hide.assert_called_once_with()
    assert hub.tasks[task_id].state == 'running'


def test_server_confirmation_cancel_retains_embedded_editor(hub, qtbot, tmp_path):
    dialog, task_id, file = embedded_page(hub, tmp_path, server_mode=True)
    dialog.root.setProperty('output', str(tmp_path / 'server.zip'))
    dialog._selected_files = lambda: [(str(file), 'config/example.txt')]
    dialog._do_export()
    assert dialog.root.property('confirmPending') is True
    assert dialog.root.property('confirmMessage')
    assert dialog._export_task is None
    assert hub.tasks[task_id].state != 'cancelled'
    dialog.root.cancelExport.emit()
    assert dialog.root.property('confirmPending') is False
    assert hub.tasks[task_id].state == 'cancelled'
    assert hub.tasks[task_id].page is dialog
    assert dialog._export_task is None


def test_open_pack_export_reuses_same_editor(hub, qtbot, tmp_path):
    source = tmp_path / 'instance'
    source.mkdir()
    dialog = open_pack_export(hub.owner, instance_id='测试实例', instance_dir=str(source))
    assert open_pack_export(hub.owner, instance_id='测试实例', instance_dir=str(source)) is dialog
    assert hub.tabs.count() == 1
    assert hub.tabs.current is dialog


def test_standalone_quick_surface_still_closes(tmp_path, qtbot):
    source = tmp_path / 'instance'
    source.mkdir()
    dialog = PackExportDialog('独立实例', str(source))
    dialog.show()
    assert dialog.isVisible()
    with qtbot.waitSignal(dialog.finished, timeout=1000):
        dialog.reject()
    assert not dialog.isVisible()
