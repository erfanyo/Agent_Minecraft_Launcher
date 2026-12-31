import threading
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from launcher_app.ui import version_home


@pytest.fixture
def account(qtbot, monkeypatch, request):
    settings = {"username": "LocalPlayer", "login_method": "offline", "microsoft_login": False}
    monkeypatch.setattr(version_home, "load_settings", lambda: settings)
    card = version_home.LoginCard()
    request.addfinalizer(card.deleteLater)
    card.resize(300, 185)
    card.show()
    return card


def test_switch_server_then_restore_account(account):
    account.set_server_mode()
    assert account.form.property("server") and account.form.property("playerName") == "Server"
    account.set_player_mode()
    assert account.form.property("playerName") == "LocalPlayer"
    assert account.rect().contains(account.skin_anchor())
    account.form.populate.emit(False)
    rows = account.form.property("options")
    assert any(row["key"] == "selectOffline" and row["current"] for row in rows)


@pytest.mark.parametrize("approve", [True, False])
def test_device_login_close_and_completion(account, monkeypatch, approve):
    finish = Mock()
    monkeypatch.setattr(account, "_finish_ms_login", finish)
    release = threading.Event()
    auth = Mock()
    auth.start_device_code.return_value = {"user_code": "TEST", "verification_uri": "https://example.invalid"}
    auth.await_token.side_effect = lambda: release.wait(3) and {"username": "Example"}
    auth.cancel.side_effect = release.set
    monkeypatch.setattr("launcher_app.core.microsoft_auth.MsAuth", lambda: auth)
    def opened(url):
        window = QApplication.modalWindow()
        assert window.content.property("code") == "TEST"
        if approve:
            release.set()
        else:
            window.close()
        return True
    monkeypatch.setattr(version_home.QDesktopServices, "openUrl", opened)
    account._do_microsoft_login()
    auth.cancel.assert_called_once()
    if approve:
        finish.assert_called_once_with({"username": "Example"})
    else:
        finish.assert_not_called()


def test_intro_can_skip_or_continue(qapp):
    from launcher_app.ui.tutorial_intro import TutorialIntroDialog
    dialog = TutorialIntroDialog()
    assert dialog.content.property("logo").toString().startswith("data:image/png")
    QTimer.singleShot(0, dialog.close)
    assert dialog.exec() == 0
    dialog.content.setProperty("accepted", True)
    QTimer.singleShot(0, dialog.close)
    assert dialog.exec() == 1
    dialog.deleteLater()
