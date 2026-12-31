import unittest
from unittest.mock import patch, Mock
from PySide6.QtWidgets import QApplication
from launcher_app.extensions.qml_page import QmlPage, QmlPageBuilder
from launcher_app.ui.online_center import OnlineCenter


class OnlineSettingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_loaded_plugin_is_shown_first_and_built_once(self):
        seen = []
        page = QmlPage(
            'import QtQuick\nItem { objectName: "onlineSettingsPage" }',
            lambda root: seen.append(root))
        builder = QmlPageBuilder(page)
        with patch('launcher_app.extensions.plugin_manager.CENTER_PAGES', {'online': [('lan_bridge', 'settings', 'EasyTier 设置', builder)]}):
            center = OnlineCenter()
        self.assertIn('EasyTier 设置', center.shell.menu.items())
        center.shell.switch_by_label('EasyTier 设置')
        self.assertEqual(len(seen), 1)
        center.shell.switch_by_label('EasyTier 设置')
        self.assertEqual(len(seen), 1)
        center.deleteLater()

    def test_unloaded_plugin_has_no_settings(self):
        with patch('launcher_app.extensions.plugin_manager.CENTER_PAGES', {}):
            center = OnlineCenter()
        self.assertNotIn('EasyTier 设置', center.shell.menu.items())
        center.deleteLater()


if __name__ == '__main__':
    unittest.main()
