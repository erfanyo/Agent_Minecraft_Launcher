# -*- coding: utf-8 -*-
"设置页更新日志入口测试。"
import unittest
from PySide6.QtWidgets import QApplication


class SettingsChangelogEntryTests(unittest.TestCase):
    def test_settings_system_page_has_changelog_button(self):
        from settings import load_settings
        from settings.center import SettingsCenter
        center = SettingsCenter(load_settings())
        self.addCleanup(self._destroy, center)
        from PySide6.QtQuick import QQuickItem
        self.assertTrue(center.shell.switch_by_label("系统"))
        root = center.shell.stack.currentWidget().rootObject()
        self.assertTrue(any(item.property("text") == "更新日志" and item.property("command") == "changelog"
                            for item in root.findChildren(QQuickItem)))

    @staticmethod
    def _destroy(widget):
        try:
            widget.close()
            widget.setParent(None)
            widget.deleteLater()
            QApplication.processEvents()
        except RuntimeError:
            pass


if __name__ == '__main__':
    unittest.main()
