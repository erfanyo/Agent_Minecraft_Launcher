from unittest.mock import patch
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QWidget
from tests.unit.test_cf_pack_import import records


def missing_fixture(tmp_path, *, downloaded=True):
    from launcher_app.resources.cf_manual import write_missing_report, REPORT_NAME
    instance, downloads = tmp_path / 'instance', tmp_path / 'downloads'
    instance.mkdir()
    downloads.mkdir()
    if downloaded:
        (downloads / 'example.jar').write_bytes(b'ok')
    entry, file, project = records()
    write_missing_report(str(instance), [(entry, 'offline')], {20: file}, {10: project})
    error = f'[CF_MISSING_REPORT]{instance / REPORT_NAME}[/CF_MISSING_REPORT]'
    return instance, downloads, error


def test_complete_files_resume_without_button_click(tmp_path, qtbot):
    from launcher_app.resources.cf_manual import show_missing_dialog
    instance, downloads, error = missing_fixture(tmp_path)
    parent = QWidget()
    qtbot.addWidget(parent)
    retried = []
    deadline = QTimer()
    deadline.setSingleShot(True)
    deadline.timeout.connect(lambda: [dialog.reject() for dialog in parent._missing_file_dialogs])
    deadline.start(2500)
    with patch('PySide6.QtCore.QStandardPaths.writableLocation', return_value=str(downloads)):
        show_missing_dialog(parent, error, lambda: retried.append(True))
    deadline.stop()
    QApplication.processEvents()
    assert retried == [True]
    assert (downloads / 'example.jar').exists()
    assert (instance / 'mods' / 'example.jar').read_bytes() == b'ok'


def test_missing_dialog_receives_download_and_retries(tmp_path, qtbot):
    from launcher_app.resources.cf_manual import show_missing_dialog
    instance, downloads, error = missing_fixture(tmp_path)
    parent = QWidget()
    qtbot.addWidget(parent)
    retried = []
    poll = QTimer()
    poll.timeout.connect(lambda: [dialog.scan() for dialog in parent._missing_file_dialogs])
    poll.start(20)
    deadline = QTimer()
    deadline.setSingleShot(True)
    deadline.timeout.connect(lambda: [dialog.reject() for dialog in parent._missing_file_dialogs])
    deadline.start(2000)
    with patch('PySide6.QtCore.QStandardPaths.writableLocation', return_value=str(downloads)):
        show_missing_dialog(parent, error, lambda: retried.append(True))
    poll.stop()
    deadline.stop()
    QApplication.processEvents()
    assert (instance / 'mods' / 'example.jar').read_bytes() == b'ok'
    assert retried == [True]


def test_standalone_close_without_files_does_not_retry(tmp_path, qtbot):
    from launcher_app.resources.cf_manual import show_missing_dialog
    _instance, downloads, error = missing_fixture(tmp_path, downloaded=False)
    parent = QWidget()
    qtbot.addWidget(parent)
    retried = []
    QTimer.singleShot(50, lambda: [dialog.reject() for dialog in parent._missing_file_dialogs])
    with patch('PySide6.QtCore.QStandardPaths.writableLocation', return_value=str(downloads)):
        show_missing_dialog(parent, error, lambda: retried.append(True))
    assert retried == []


def test_embedded_missing_files_hide_restore_and_retry(hub, qtbot, tmp_path):
    from launcher_app.resources.cf_manual import show_missing_dialog
    instance, downloads, error = missing_fixture(tmp_path, downloaded=False)
    retried = []
    with patch('PySide6.QtCore.QStandardPaths.writableLocation', return_value=str(downloads)):
        dialog = show_missing_dialog(hub.owner, error, lambda: retried.append(True))
        assert not isinstance(dialog, QWidget)
        assert dialog.root.window() is hub.tabs.quickWindow()
        task_id = dialog._status_task_id
        qtbot.waitUntil(lambda: dialog.active is not None and not dialog.active.is_running
                        and hub.tasks[task_id].state == 'incomplete', timeout=3000)
        assert len(dialog.root.property('rows')) == 1

        dialog.reject()
        assert not hub.details.isVisible()
        assert hub.tasks[task_id].state == 'incomplete'
        hub.show_task(task_id)
        assert dialog.isVisible()

        (downloads / 'example.jar').write_bytes(b'ok')
        dialog.scan()
        qtbot.waitUntil(lambda: retried == [True], timeout=3000)
        assert hub.tasks[task_id].state == 'completed'
        assert not hub.details.isVisible()
    assert (instance / 'mods' / 'example.jar').read_bytes() == b'ok'
    assert (downloads / 'example.jar').exists()


def test_embedded_missing_dialog_reuses_live_controller(hub, qtbot, tmp_path):
    from launcher_app.resources.cf_manual import show_missing_dialog
    _instance, downloads, error = missing_fixture(tmp_path, downloaded=False)
    with patch('PySide6.QtCore.QStandardPaths.writableLocation', return_value=str(downloads)):
        dialog = show_missing_dialog(hub.owner, error)
        qtbot.waitUntil(lambda: dialog.active is not None, timeout=1000)
        assert show_missing_dialog(hub.owner, error) is dialog
        assert hub.tabs.count() == 1
        dialog._shutdown()
