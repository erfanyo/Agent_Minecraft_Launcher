"""Plugin discovery should never interrupt the launcher with a modal dialog."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QApplication, QWidget

from main import MainWindow
from launcher_app.ui.workspace.window import _StatusBridge
from launcher_app.ui.workspace.workspace_shell import WorkspaceShell


class PluginDiscoveryNoticeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_discovery_is_non_modal_and_remembers_choice(self):
        class Probe(MainWindow):
            def __init__(self):
                WorkspaceShell.__init__(self)
                self._status_bridge = _StatusBridge(self)
                self.settings = {}

            def closeEvent(self, event):
                event.accept()

        window = Probe()
        window.show()
        with patch('launcher_app.extensions.plugin_prompt.installed_mod_names', return_value={'kubejs.jar'}), \
             patch('launcher_app.extensions.plugin_prompt.missing_candidates', return_value=[('helper', '辅助插件', ('kubejs',))]), \
             patch('launcher_app.ui.workspace.window_events.load_settings', return_value={}), \
             patch('launcher_app.ui.workspace.window_events.save_settings') as saved, \
             patch('PySide6.QtWidgets.QMessageBox.question', side_effect=AssertionError('modal dialog opened')):
            window.maybe_prompt_plugin_for_mods()
            notice = window._plugin_notice
            self.assertIsNotNone(notice)
            overlay = window.rootObject().findChild(QObject, "pluginNotice")
            self.assertIsNotNone(overlay)
            self.assertTrue(overlay.property("visible"))
            self.assertTrue(window.isEnabled())
            window.plugin_notice_decided.emit(False)
            self.assertIsNone(window._plugin_notice)
            self.assertIn('helper', saved.call_args.args[0]['plugins_enabled'])
            self.assertIn('helper', saved.call_args.args[0]['plugin_prompt_seen'])
        window.close()

    def test_multiple_suggestions_appear_one_at_a_time(self):
        class Probe(MainWindow):
            def __init__(self):
                WorkspaceShell.__init__(self)
                self._status_bridge = _StatusBridge(self)
                self.settings = {}

            def closeEvent(self, event):
                event.accept()

        window = Probe()
        window.show()
        window._plugin_notice_queue = [
            {'id': 'one', 'name': '第一个', 'mods': ('a',)},
            {'id': 'two', 'name': '第二个', 'mods': ('b',)},
        ]
        with patch('launcher_app.ui.workspace.window_events.load_settings', return_value={}), patch('launcher_app.ui.workspace.window_events.save_settings') as saved:
            window._show_next_plugin_notice()
            first = window._plugin_notice
            self.assertIsNotNone(first)
            window.plugin_notice_decided.emit(True)
            self.assertIn('one', saved.call_args.args[0]['plugin_prompt_declined'])
            self.app.processEvents()
            self.assertIsNotNone(window._plugin_notice)
            self.assertIn('第二个', window.rootObject().property('pluginNoticeText'))
        window.close()


if __name__ == '__main__':
    unittest.main()
