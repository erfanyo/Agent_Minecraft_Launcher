from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from launcher_app.features import lan_bridge as lan
from launcher_app.ui.terracotta_page import TerracottaPage


@pytest.fixture
def page(qtbot, tmp_path, monkeypatch, request):
    api = SimpleNamespace(get_config=lambda key, default=None: default, set_config=lambda *args: None,
                          data_path=lambda name: str(tmp_path / name))
    monkeypatch.setattr("settings.load_settings", lambda: {})
    monkeypatch.setattr(lan, "_terracotta_path", "")
    monkeypatch.setattr(lan, "_terracotta_port", None)
    monkeypatch.setattr(lan, "_save_join_address_to_selected_instance", lambda *args: "saved")
    widget = TerracottaPage(api)
    request.addfinalizer(widget.deleteLater)
    widget.timer.stop()
    return widget


def test_management_merged_and_address_only_after_join(page):
    root = page.page
    assert not root.property("address")
    page.display({"state": "host-ok", "room": "U/test-code"})
    assert not root.property("address")
    page.display({"state": "guest-ok", "url": "127.0.0.1:12345"})
    assert root.property("address") == "127.0.0.1:12345"
    page.display({"state": "waiting"})
    assert not root.property("address")


def test_unknown_difficulty_does_not_claim_route(page):
    page.display({"state": "guest-starting", "difficulty": "TOUGH"})
    text = page.page.property("connection")
    assert "困难" in text and "不代表成功率" in text
    assert "已使用中继" not in text


def test_selecting_bookmark_does_not_connect_and_rename_keeps_code(page, monkeypatch):
    host = Mock()
    monkeypatch.setattr(lan, "terracotta_host", host)
    item = page.store.add("Host", "host", "U/invitation-code")
    page.refresh_bookmarks(item.identity)
    host.assert_not_called()
    page.page.request.emit("rename", "New name")
    assert page.store.load()[0].code == item.code
    assert page.store.load()[0].name == "New name"
    page.page.request.emit("bookmark", "")
    assert page.page.property("confirmHost") and page.pending_host == item.code
    host.assert_not_called()
    page.display({"state": "host-ok"})
    page.page.request.emit("bookmark", "")
    assert not page.page.property("confirmHost")


def test_retry_resets_and_reuses_last_invitation_nickname_and_nodes(page, monkeypatch, tmp_path):
    binary = tmp_path / "terracotta.exe"
    binary.write_bytes(b"fake")
    calls = []
    monkeypatch.setattr(lan, "download_terracotta", lambda *a: str(binary))
    monkeypatch.setattr(lan, "terracotta_connect", lambda *a: None)
    monkeypatch.setattr(lan, "terracotta_leave", lambda: calls.append(("reset",)))
    monkeypatch.setattr(lan, "terracotta_join", lambda code, player, nodes: calls.append(("join", code, player, list(nodes))))
    monkeypatch.setattr(lan, "terracotta_state", lambda: {"state": "guest-starting", "difficulty": "MEDIUM"})
    monkeypatch.setattr("threading.Thread", lambda target, daemon: SimpleNamespace(start=target))
    root = page.page
    root.setProperty("joinCode", "U/retry-private-code")
    root.request.emit("join", "")
    assert calls == [("reset",), ("join", "U/retry-private-code", "Player", list(lan.TERRACOTTA_PUBLIC_NODES))]
    page.finish("poll", 0, {"state": "waiting"})
    assert root.property("active")
    page.display({"state": "exception", "type": 1, "_amcl_left": True})
    assert root.property("canRetry")
    root.setProperty("nickname", "Changed after failure")
    root.request.emit("retry", "")
    assert calls[2:] == calls[:2]
    page.display({"state": "guest-ok", "url": "127.0.0.1:25565"})
    assert not root.property("canRetry")


def test_bookmark_save_requires_invitation(page):
    page.page.request.emit("save", "empty")
    assert not page.store.load()
