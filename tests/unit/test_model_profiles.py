import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtWidgets import QApplication
from launcher_app.ai.model_profiles import (api_models, activate_api, model_context_window,
                                             model_input_modalities, model_max_output_tokens)
from launcher_app.ai.model_cards import ModelCardsPanel


def settings():
    return {'ai_source': 'cloud', 'ai_strategy': 'cloud_first',
            'ai_cloud_provider': 'custom', 'ai_cloud_model': 'bonsai:27b',
            'ai_model_providers': {
                'deepseek': {'base_url': 'https://api.example.com/v1', 'api_key': 'remote-key',
                             'models': [{'id': 'deepseek-chat'}]},
                'custom': {'name': '本机 Bonsai', 'base_url': 'http://127.0.0.1:8080',
                           'api_key': '', 'models': [{'id': 'other'}, {'id': 'bonsai:27b'}]}}}


def test_all_profiles_are_selectable_with_display_names():
    items = dict(api_models(settings()))
    assert 'cloud:deepseek:deepseek-chat' in items
    assert items['cloud:custom:bonsai:27b'] == '本机 Bonsai · bonsai:27b'


def test_selection_switches_endpoint_and_clears_remote_key():
    s = settings()
    s.update(ai_api_key='remote-key', ai_cloud_api_key='remote-key')
    activate_api(s, 'custom', 'bonsai:27b')
    assert s['ai_base_url'] == s['ai_cloud_base_url'] == 'http://127.0.0.1:8080'
    assert s['ai_api_key'] == s['ai_cloud_api_key'] == ''
    assert s['ai_model'] == 'bonsai:27b'
    assert s['ai_strategy'] == 'cloud_first'


def test_card_autosave_preserves_selected_profile_and_model():
    app = QApplication.instance() or QApplication([])
    panel = ModelCardsPanel(settings())
    data = panel.values()
    assert data['ai_cloud_provider'] == 'custom'
    assert data['ai_model'] == 'bonsai:27b'
    assert data['ai_base_url'] == 'http://127.0.0.1:8080'
    panel.deleteLater()


def test_custom_rename_roundtrip_keeps_identity_and_connection():
    app = QApplication.instance() or QApplication([])
    panel = ModelCardsPanel(settings())
    panel.root.editProvider.emit("custom", "name", "我的本地模型")
    saved = panel.values()["ai_model_providers"]
    assert saved["custom"]["name"] == "我的本地模型"
    assert saved["custom"]["base_url"] == "http://127.0.0.1:8080"
    assert saved["custom"]["models"][1]["id"] == "bonsai:27b"
    restored = ModelCardsPanel(dict(settings(), ai_model_providers=saved))
    assert restored.values()["ai_model_providers"]["custom"]["name"] == "我的本地模型"
    panel.deleteLater()
    restored.deleteLater()


def test_autosave_does_not_switch_builtin_back_to_api():
    app = QApplication.instance() or QApplication([])
    s = settings()
    s.update(ai_source='local', ai_strategy='local_first', ai_provider='local_builtin')
    panel = ModelCardsPanel(s)
    data = panel.values()
    assert data['ai_source'] == 'local'
    assert data['ai_strategy'] == 'local_first'
    assert data['ai_provider'] == 'local_builtin'
    panel.deleteLater()


def test_auto_download_setting_roundtrip_and_emits_change():
    app = QApplication.instance() or QApplication([])
    s = settings()
    s['ai_local_auto_download'] = False
    panel = ModelCardsPanel(s)
    assert panel.root.property('autoDownload') is False
    assert panel.values()['ai_local_auto_download'] is False
    changed = []
    panel.changed.connect(lambda: changed.append(True))
    panel.root.setProperty('autoDownload', True)
    app.processEvents()
    assert panel.values()['ai_local_auto_download'] is True
    assert changed
    panel.deleteLater()


def test_model_capability_fields_roundtrip_and_drive_helpers():
    app = QApplication.instance() or QApplication([])
    panel = ModelCardsPanel(settings())
    panel.root.editRow.emit("custom", 1, "context_window", "128K")
    panel.root.editRow.emit("custom", 1, "max_output_tokens", "8K")
    panel.root.editRow.emit("custom", 1, "input_modalities", ["text", "image"])
    data = panel.values()
    row = data["ai_model_providers"]["custom"]["models"][1]
    assert row["context_window"] == 128000
    assert row["max_output_tokens"] == 8000
    assert row["input_modalities"] == ["text", "image"]
    assert model_context_window(data) == 128000
    assert model_max_output_tokens(data, 4096) == 8000
    assert model_input_modalities(data) == ["text", "image"]
    panel.deleteLater()


def test_context_window_follows_the_active_model_card_only():
    s = settings()
    s['context_window'] = 32768
    assert model_context_window(s) == 65536
    s['ai_model_providers']['custom']['models'][1]['context_window'] = 128000
    assert model_context_window(s) == 128000
    s['ai_provider'] = 'deepseek'
    s['ai_model'] = 'deepseek-chat'
    s['ai_model_providers']['deepseek']['models'][0]['context_window'] = 64000
    assert model_context_window(s) == 64000


def test_expand_probes_connection_and_reports_available_or_unreachable(monkeypatch):
    from PySide6.QtTest import QTest
    app = QApplication.instance() or QApplication([])
    panel = ModelCardsPanel(settings())
    seen = []
    panel.root.providerStatus.connect(
        lambda pid, available, message: seen.append((pid, available, message)))
    monkeypatch.setattr('launcher_app.ai.model_cards.fetch_names', lambda base, key: ['ok'])
    panel.toggle_expanded('custom', True)
    for _ in range(200):
        QTest.qWait(10)
        if seen and not panel._controller._probes:
            break
    assert seen[-1][0] == 'custom' and seen[-1][1] is True
    panel.toggle_expanded('custom', False)

    def fail(base, key):
        raise ValueError('连接失败')

    monkeypatch.setattr('launcher_app.ai.model_cards.fetch_names', fail)
    panel.toggle_expanded('custom', True)
    for _ in range(200):
        QTest.qWait(10)
        if len(seen) >= 2 and not panel._controller._probes:
            break
    assert seen[-1][0] == 'custom' and seen[-1][1] is False
    panel.deleteLater()
