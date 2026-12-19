import pytest
from PySide6.QtCore import QObject
from PySide6.QtQuick import QQuickView
from PySide6.QtWidgets import QWidget

from launcher_app.resources import cloud_drives as drive
from launcher_app.ui.cloud_drive_settings import CloudCredentialsDialog, credentials_dialog

pytestmark = pytest.mark.ui


@pytest.fixture(autouse=True)
def clear_credentials():
    drive._credentials.clear()
    yield
    drive._credentials.clear()


def exercise_credentials(monkeypatch, section, action):
    captured = []

    def execute(dialog):
        captured.append(dialog)
        dialog.show()
        action(dialog)
        return dialog.result()

    monkeypatch.setattr(CloudCredentialsDialog, 'exec', execute)
    credentials_dialog(section)
    return captured[0]


def test_credential_handoff_is_native_and_memory_only(qtbot, monkeypatch):
    section = QWidget()
    qtbot.addWidget(section)

    def enter(dialog):
        assert isinstance(dialog, QQuickView)
        edit = dialog.content.findChild(QObject, 'cloudCredentialInput')
        assert edit is not None
        assert dialog.content.property('secretMasked')
        dialog.content.setProperty('secretText', 'test-private-cookie')
        dialog.content.saveSecret.emit('test-private-cookie')

    dialog = exercise_credentials(monkeypatch, section, enter)
    assert drive._credential('quark') == 'test-private-cookie'
    assert dialog.content.property('secretText') == ''


def test_cancel_does_not_store_pasted_credential(qtbot, monkeypatch):
    section = QWidget()
    qtbot.addWidget(section)

    def cancel(dialog):
        dialog.content.setProperty('secretText', 'never-store-this')
        dialog.reject()

    dialog = exercise_credentials(monkeypatch, section, cancel)
    assert not drive._credential('quark')
    assert dialog.content.property('secretText') == ''


def test_invalid_credential_stays_out_of_memory(qtbot):
    section = QWidget()
    qtbot.addWidget(section)
    dialog = CloudCredentialsDialog(section)
    dialog.save_secret('not-a-single-line\nsecret')
    assert not drive._credential('quark')
    assert '格式不正确' in dialog.content.property('statusText')
    dialog.reject()


def test_switching_provider_clears_secret_and_uses_matching_instructions(qtbot):
    section = QWidget()
    qtbot.addWidget(section)
    drive.set_credential('quark', 'existing-quark-cookie')
    dialog = CloudCredentialsDialog(section)
    dialog.content.setProperty('secretText', 'do-not-carry-across-providers')
    dialog.select_provider(1)
    assert dialog.content.property('secretText') == ''
    assert 'Authorization' in dialog.content.property('instructions')
    assert '尚未提供凭证' in dialog.content.property('statusText')
    dialog.content.setProperty('secretText', '123-secret')
    dialog.select_provider(0)
    assert dialog.content.property('secretText') == ''
    assert 'Cookie' in dialog.content.property('instructions')
    assert '已提供凭证' in dialog.content.property('statusText')
    assert drive._credential('quark') == 'existing-quark-cookie'
    assert not drive._credential('123')
    dialog.reject()
