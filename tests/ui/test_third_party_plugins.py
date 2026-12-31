from unittest.mock import Mock

import pytest
from settings.center import SettingsCenter

pytestmark = pytest.mark.ui


@pytest.mark.parametrize("phrase, expected", [
    ("", False), ("我知道了", False), ("我已清楚ai制作/第三方插件的风险", True)])
def test_enable_requires_exact_confirmation(qtbot, monkeypatch, phrase, expected, request):
    center = SettingsCenter({})
    request.addfinalizer(center.deleteLater)
    persist = Mock()
    monkeypatch.setattr("settings.center.update_settings", persist)
    gate = center.plugin_page.rootObject()
    gate.thirdPartyRequested.emit(True, phrase)
    assert gate.property("thirdParty") == expected
    assert center.settings.get("third_party_plugins_enabled", False) == expected
    assert persist.call_count == int(expected)


def test_disable_does_not_require_confirmation(qtbot, monkeypatch, request):
    center = SettingsCenter({"third_party_plugins_enabled": True})
    request.addfinalizer(center.deleteLater)
    monkeypatch.setattr("settings.center.update_settings", lambda fn: fn({}))
    gate = center.plugin_page.rootObject()
    gate.thirdPartyRequested.emit(False, "")
    assert not gate.property("thirdParty")
    assert center.settings["third_party_plugins_enabled"] is False
