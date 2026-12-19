import unittest
from unittest.mock import patch

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QApplication

from settings.center import SettingsCenter


class SettingsLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        with patch.object(SettingsCenter, '_refresh_java_list'), \
             patch('launcher_app.extensions.plugin_manager.discover_plugins_meta', return_value={}):
            self.center = SettingsCenter({})
        self.addCleanup(self.center.close)

    def test_language_and_personalization_are_separate_pages(self):
        labels = self.center.shell.menu.items()
        self.assertIn('语言', labels)
        self.assertIn('个性化', labels)
        self.assertNotIn('界面', labels)
        language_page = self.center.shell.stack.widget(labels.index('语言'))
        personalization_page = self.center.shell.stack.widget(labels.index('个性化'))
        self.assertIs(language_page, self.center.language_page)
        self.assertIsNotNone(language_page.rootObject().findChild(QObject, "languagePicker"))
        self.assertIsNotNone(language_page.rootObject().findChild(QObject, "languageSync"))
        self.assertIsNotNone(personalization_page.rootObject().findChild(QObject, "modePicker"))
        self.assertIsNot(personalization_page.rootObject(), language_page.rootObject())
        self.assertTrue(self.center.game_page.rootObject().property("visible"))
        self.assertFalse(language_page.rootObject().property("visible"))
        self.center.shell.switch_by_label('语言')
        self.assertTrue(language_page.rootObject().property("visible"))
        self.assertFalse(personalization_page.rootObject().property("visible"))
        self.center.shell.switch_by_label('个性化')
        self.assertTrue(personalization_page.rootObject().property("visible"))
        self.assertFalse(language_page.rootObject().property("visible"))

    def test_language_edits_trigger_autosave(self):
        root = self.center.language_page.rootObject()
        picker = root.findChild(QObject, "languagePicker")
        with patch.object(self.center, "apply") as apply:
            self.assertFalse(self.center._settings_save_timer.isActive())
            picker.setProperty("currentIndex", 2)
            self.assertEqual("en", root.property("languageKey"))
            self.center.flush_autosave()
            apply.assert_called_once_with(automatic=True)
            root.setProperty("syncEnabled", False)
            self.assertTrue(self.center._settings_save_timer.isActive())
            self.center.flush_autosave()

    def test_backup_switch_saves_and_refresh_keeps_policy_independent(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        self.center.shell.switch_by_label("备份")
        self.center.resize(820, 540)
        self.center.show()
        self.app.processEvents()
        page = self.center.backup_page
        root = page.rootObject()
        toggle = root.findChild(QObject, "backupAutomatic")
        pos = toggle.mapToScene(toggle.boundingRect().center()).toPoint()
        with patch.object(self.center, "_save_preserving_accounts") as saved, \
             patch("paths.set_game_dir"), patch("launcher_app.core.i18n.set_language"):
            QTest.mouseClick(self.center.surface, Qt.MouseButton.LeftButton, pos=pos)
            self.center.flush_autosave()
            saved.assert_called_once()
            self.assertTrue(self.center.settings["backup_auto_on_exit"])
            self.assertTrue(self.center.settings["backup_remind_on_exit"])
        with patch("settings.load_settings", return_value={"backup_remind_on_exit": False}):
            self.center.refresh_backup_settings()
        self.assertFalse(root.property("remind"))
        self.assertFalse(toggle.property("checked"))
        self.assertFalse(self.center._settings_save_timer.isActive())

    def test_software_info_has_component_credit_cards(self):
        labels = self.center.shell.menu.items()
        self.assertIn('软件信息', labels)
        self.center.shell.switch_by_label('软件信息')
        page = self.center.shell.stack.widget(labels.index('软件信息'))
        root = page.rootObject()
        cards = root.property("cards")
        text = " ".join([root.property("labels")["serviceLinks"],
                         *(row["name"] + " " + row["meta"] for row in cards)])
        self.assertEqual("鸣谢", root.property("labels")["thanks"])
        for component in ('PySide6', 'Requests', 'psutil', 'cryptography', 'pywebview',
                          'llama.cpp', 'Qwen3.5-0.8B', 'EasyTier', 'Terracotta', 'PyInstaller'):
            self.assertIn(component, text)
        for license_name in ('LGPL-3.0', 'Apache-2.0', 'BSD-3-Clause', 'MIT'):
            self.assertIn(license_name, text)
        self.assertEqual(10, len(cards))
        self.assertIn('Modrinth', text)
        self.assertIn('BMCLAPI', text)
        self.center.shell.switch_by_label('软件信息')
        self.center.resize(948, 700)
        self.center.show()
        self.app.processEvents()
        # The page follows the shared shell width (948 - sidebar/margins = ~760).
        wide_height = root.property("contentHeight")
        self.center.resize(508, 700)
        self.app.processEvents()
        self.assertGreater(root.property("contentHeight"), wide_height)
        self.assertLessEqual(root.property("contentWidth"), root.property("width"))



if __name__ == '__main__':
    unittest.main()
