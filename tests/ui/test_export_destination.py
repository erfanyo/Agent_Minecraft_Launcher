import pytest
from PySide6.QtQuick import QQuickView
from PySide6.QtWidgets import QWidget

from launcher_app.ui.export_destination_ui import ZipDestinationDialog, choose_zip_destination

pytestmark = pytest.mark.ui


@pytest.fixture
def host(qtbot):
    widget = QWidget()
    qtbot.addWidget(widget)
    return widget


def make_dialog(host, tmp_path, filename='candidate'):
    return ZipDestinationDialog('导出测试', tmp_path, filename, host)


def test_destination_accepts_and_appends_zip(host, tmp_path):
    dialog = make_dialog(host, tmp_path)
    assert isinstance(dialog, QQuickView)
    dialog.content.confirm.emit()
    assert dialog.result() == 1
    assert dialog.destination == str(tmp_path / 'candidate.zip')
    assert not dialog.isVisible()


def test_existing_export_is_never_overwritten(host, tmp_path):
    existing = tmp_path / 'candidate.zip'
    existing.write_bytes(b'original-export')
    dialog = make_dialog(host, tmp_path, 'candidate.zip')
    dialog.content.confirm.emit()
    assert dialog.result() == 0
    assert dialog.destination is None
    assert '不会覆盖' in dialog.content.property('errorText')
    assert existing.read_bytes() == b'original-export'


def test_invalid_filename_shows_inline_error(host, tmp_path):
    dialog = make_dialog(host, tmp_path, 'nested/candidate.zip')
    dialog.content.confirm.emit()
    assert dialog.result() == 0
    assert dialog.destination is None
    assert '不能包含路径' in dialog.content.property('errorText')


def test_browse_updates_only_directory(host, tmp_path, monkeypatch):
    dialog = make_dialog(host, tmp_path)
    chosen = tmp_path / 'chosen'
    chosen.mkdir()
    select = MockFileDialog(str(chosen))
    monkeypatch.setattr('launcher_app.ui.export_destination_ui.pick_folder', select)
    dialog.content.browse.emit()
    assert dialog.content.property('directoryText') == str(chosen)
    assert dialog.content.property('filenameText') == 'candidate'
    assert select.parent is host


class MockFileDialog:
    def __init__(self, result):
        self.result = result
        self.parent = None

    def __call__(self, parent, title, start):
        self.parent = parent
        return self.result


def test_public_picker_returns_accepted_path(host, tmp_path, monkeypatch):
    def execute(dialog):
        dialog._accept_checked()
        return dialog.result()

    monkeypatch.setattr(ZipDestinationDialog, 'exec', execute)
    assert choose_zip_destination(host, '导出', tmp_path, 'server-runtime') == \
        str(tmp_path / 'server-runtime.zip')


def test_public_picker_cancel_returns_none(host, tmp_path, monkeypatch):
    def execute(dialog):
        dialog.reject()
        return dialog.result()

    monkeypatch.setattr(ZipDestinationDialog, 'exec', execute)
    assert choose_zip_destination(host, '导出', tmp_path, 'server-runtime') is None
