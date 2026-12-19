import unittest
from unittest.mock import Mock


class ZhipuTests(unittest.TestCase):
    def test_saved_settings_refresh_dock(self):
        from tests.unit.legacy_ai_dock import AIChatDock
        dock = Mock()
        settings = {'ai_strategy': 'cloud_first', 'ai_cloud_model': 'glm-4.7-flash'}
        AIChatDock.apply_settings(dock, settings)
        self.assertIs(dock.settings, settings)
        for name in ('_sync_preference_popover',
                     'update_vision_ui', 'update_local_status', 'maybe_preload_local'):
            getattr(dock, name).assert_called_once_with()

    def test_keys_are_separate_and_persisted(self):
        from PySide6.QtWidgets import QApplication
        from launcher_app.ai.quick_settings import AIQuickSettingsForm
        app = QApplication.instance() or QApplication([])
        form = AIQuickSettingsForm({'ai_cloud_provider': 'deepseek', 'ai_cloud_api_key': 'ds-test'})
        root = form.rootObject()
        root.selectProvider.emit('zhipu')
        self.assertEqual(root.property('keyText'), '')
        root.setProperty('keyText', 'glm-test')
        root.selectProvider.emit('deepseek')
        self.assertEqual(root.property('keyText'), 'ds-test')
        saved = form.values()
        self.assertEqual(saved['ai_cloud_api_keys']['zhipu'], 'glm-test')
        restored = AIQuickSettingsForm(saved)
        restored.rootObject().selectProvider.emit('zhipu')
        self.assertEqual(restored.rootObject().property('keyText'), 'glm-test')
        form.close()
        restored.close()

    def test_preset(self):
        from PySide6.QtWidgets import QApplication
        from launcher_app.ai.quick_settings import AIQuickSettingsForm
        from launcher_app.ai.assistant import _CLOUD_PROVIDERS
        app = QApplication.instance() or QApplication([])
        form = AIQuickSettingsForm({})
        form.rootObject().selectProvider.emit('zhipu')
        saved = form.values()
        self.assertEqual(saved['ai_cloud_base_url'], 'https://open.bigmodel.cn/api/paas/v4')
        self.assertEqual(saved['ai_cloud_model'], 'glm-4.7-flash')
        self.assertTrue(any(key == 'zhipu' for label, key in _CLOUD_PROVIDERS))
        form.close()
