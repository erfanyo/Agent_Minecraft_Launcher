from unittest.mock import Mock

from launcher_app.features import lan_bridge as lan
from launcher_app.ui.easytier_page import EasyTierPage


def test_room_actions_and_polling(qtbot, monkeypatch, request):
    session = {"token": "test"}
    monkeypatch.setattr(lan, "_session", None)
    monkeypatch.setattr(lan, "_find_core", lambda: "test-core")
    monkeypatch.setattr(lan, "easytier_status", lambda: {"installed": True, "running": False, "path": "test-core"})
    def start(room, secret):
        lan._session = session
        return {"ok": True}
    def stop():
        lan._session = None
        return True
    monkeypatch.setattr(lan, "setup_easytier", start)
    monkeypatch.setattr(lan, "stop_easytier", stop)
    monkeypatch.setattr(lan, "read_virtual_ip", lambda _: dict(session, ip="10.1.2.3", message="ready"))
    monkeypatch.setattr(lan, "read_network_devices", lambda _: {
        "devices": [("peer", "10.1.2.4", "P2P", "5")], "connected": True, "message": "ok"})
    page = EasyTierPage(Mock())
    request.addfinalizer(page.deleteLater)
    page.monitor_background = True
    root = page.rootObject()
    root.actionRequested.emit("start")
    qtbot.waitUntil(lambda: root.property("ipValid"))
    assert root.property("roomName") and root.property("roomSecret")
    assert root.property("devices")[0][0] == "peer"
    root.actionRequested.emit("stop")
    qtbot.waitUntil(lambda: not root.property("roomSecret"))
    page.finish("poll", dict(session, ip="10.1.2.3", message="stale"))
    assert not root.property("virtualIp")


def test_recover_download_and_resume(qtbot, monkeypatch, request):
    monkeypatch.setattr(lan, "_configured_core", "")
    monkeypatch.setattr(lan, "_session", None)
    monkeypatch.setattr(lan, "_find_core", lambda: lan._configured_core)
    monkeypatch.setattr(lan, "easytier_status", lambda: {"installed": False})
    download = Mock(side_effect=[OSError("offline"), "test-core"])
    start = Mock(return_value={"ok": True})
    monkeypatch.setattr(lan, "download_core", download)
    monkeypatch.setattr(lan, "setup_easytier", start)
    api = Mock()
    page = EasyTierPage(api)
    request.addfinalizer(page.deleteLater)
    root = page.rootObject()
    root.actionRequested.emit("start")
    qtbot.waitUntil(lambda: root.property("recovery"))
    assert "offline" in root.property("statusText")
    root.actionRequested.emit("start")
    qtbot.waitUntil(lambda: bool(root.property("roomSecret")))
    assert not root.property("recovery")
    assert download.call_count == 2 and start.call_count == 1
    api.set_config.assert_called_once_with("easytier_core", "test-core")
