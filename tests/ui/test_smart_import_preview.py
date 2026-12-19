from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QWidget

from launcher_app.ui.smart_import_ui import open_smart_import_preview, start_smart_import


def sample_report(tmp_path):
    return {
        'source': str(tmp_path / 'mixed.zip'), 'sourceName': 'mixed.zip',
        'sourceSha256': 'abc123', 'expandedBytes': 4096,
        'files': {'client/modrinth.index.json': 'index', 'server/server.properties': 'server'},
        'authorMaterials': [], 'risks': ['示例风险'],
        'defaultSelected': ['client', 'server'],
        'components': [
            {'id': 'client', 'type': 'client', 'root': 'client', 'confidence': 0.98,
             'evidence': ['Modrinth 清单'], 'minecraftVersion': '1.20.1', 'loader': 'fabric'},
            {'id': 'server', 'type': 'server', 'root': 'server', 'confidence': 0.95,
             'evidence': ['server.properties']},
            {'id': 'docs', 'type': 'docs', 'root': 'docs', 'confidence': 0.8,
             'evidence': ['README.txt']},
        ],
    }


def test_embedded_preview_accepts_selection_once(hub, qtbot, tmp_path):
    report = sample_report(tmp_path)
    accepted = []
    dialog = open_smart_import_preview(hub.owner, report, on_accept=accepted.append)
    assert not isinstance(dialog, QWidget)
    assert dialog.form.window() is hub.tabs.quickWindow()
    dialog.form.setProperty('clientName', '保留的客户端名称')
    dialog._accept_checked()
    task_id = dialog._status_task_id
    assert hub.tasks[task_id].state == 'completed'
    assert not hub.details.isVisible()
    assert len(accepted) == 1
    assert accepted[0]['selected'] == ['client', 'server']
    assert accepted[0]['client_name'] == '保留的客户端名称'
    assert accepted[0]['mc_version'] == '1.20.1'
    assert accepted[0]['loader'] == 'fabric'
    dialog._accept_checked()
    assert len(accepted) == 1


def test_embedded_preview_cancel_does_not_execute(hub, qtbot, tmp_path):
    accepted = []
    dialog = open_smart_import_preview(hub.owner, sample_report(tmp_path), on_accept=accepted.append)
    dialog.reject()
    assert accepted == []
    assert hub.tasks[dialog._status_task_id].state == 'cancelled'
    assert not hub.details.isVisible()


def test_embedded_preview_validates_and_retains_choices(hub, qtbot, tmp_path):
    report = sample_report(tmp_path)
    report['defaultSelected'] = []
    accepted = []
    dialog = open_smart_import_preview(hub.owner, report, on_accept=accepted.append)
    dialog._accept_checked()
    assert accepted == []
    assert dialog.form.property('notice')
    assert hub.tasks[dialog._status_task_id].state == 'idle'
    dialog.form.choose.emit('client', 'client')
    dialog.form.setProperty('clientName', '待保留名称')
    hub.tabs.removeTab(hub.tabs.indexOf(dialog))
    assert open_smart_import_preview(hub.owner, report, on_accept=accepted.append) is dialog
    assert dialog.form.property('clientName') == '待保留名称'
    assert hub.tabs.count() == 1
    dialog._accept_checked()
    assert len(accepted) == 1  # Reopening does not duplicate execution connections.
    assert dialog._accepted


def test_standalone_preview_accepts_and_closes(tmp_path, qtbot):
    parent = QWidget()
    qtbot.addWidget(parent)
    accepted = []
    QTimer.singleShot(50, lambda: parent._smart_import_previews[0]._accept_checked())
    dialog = open_smart_import_preview(parent, sample_report(tmp_path), on_accept=accepted.append)
    assert dialog._accepted
    assert len(accepted) == 1
    assert not dialog.isVisible()


def test_standalone_preview_close_does_not_execute(tmp_path, qtbot):
    parent = QWidget()
    qtbot.addWidget(parent)
    accepted = []
    QTimer.singleShot(50, lambda: parent._smart_import_previews[0].reject())
    dialog = open_smart_import_preview(parent, sample_report(tmp_path), on_accept=accepted.append)
    assert not dialog._accepted
    assert accepted == []


def test_scan_to_embedded_confirmation_executes_selected_plan(hub, qtbot, tmp_path, monkeypatch):
    report = sample_report(tmp_path)
    executed = []
    monkeypatch.setattr('launcher_app.ui.smart_import_ui.scan_import_source', lambda *args, **kwargs: report)
    monkeypatch.setattr('launcher_app.ui.smart_import_ui._execute',
                        lambda window, scanned, selection: executed.append((scanned, selection)))
    start_smart_import(hub.owner, str(tmp_path / 'mixed.zip'), safety_checked=True)
    qtbot.waitUntil(lambda: bool(getattr(hub.owner, '_smart_import_previews', [])), timeout=3000)
    dialog = hub.owner._smart_import_previews[0]
    dialog._accept_checked()
    qtbot.waitUntil(lambda: len(executed) == 1, timeout=1000)
    assert executed[0][0] is report
    assert executed[0][1]['selected'] == ['client', 'server']
