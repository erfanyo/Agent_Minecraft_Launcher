"""Native Quick log search stays usable while its document changes."""
import os
import time
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QApplication
from launcher_app.ui.task_tabs import TaskTabs


class QuickLogSearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tabs = TaskTabs()
        self.addCleanup(self.tabs.deleteLater)
        self.view = self.tabs.create_log()
        self.tabs.addTab(self.view, '启动器日志')
        self.controller = self.view.property('searchController')
        self.body = self.view.findChild(QObject, 'taskLog')

    def wait_for_search(self):
        deadline = time.monotonic() + 3
        while self.controller.scan.isActive():
            self.app.processEvents()
            if time.monotonic() > deadline:
                self.fail('Search did not complete')
            time.sleep(.002)
        self.app.processEvents()

    def set_text(self, text):
        self.controller.document.setPlainText(text)

    def search(self, query):
        self.view.setProperty('query', query)
        self.wait_for_search()

    def test_case_insensitive_navigation_and_clear(self):
        self.set_text('ERROR first\nerror second')
        self.search('error')
        self.assertEqual(self.view.property('counter'), '1 / 2')
        self.view.step.emit(1)
        self.assertEqual(self.view.property('counter'), '2 / 2')
        self.view.step.emit(1)
        self.assertEqual(self.view.property('counter'), '1 / 2')
        self.view.clearSearch()
        self.assertFalse(self.view.property('query'))
        self.assertFalse(self.view.property('hasMatches'))
        self.assertEqual(self.controller.highlight.query, '')
        self.assertEqual(self.body.property('selectedText'), '')

    def test_new_matches_never_show_zero_of_total(self):
        self.search('error')
        self.assertEqual(self.view.property('counter'), '无匹配')
        self.view.appendLog('error new')
        self.wait_for_search()
        self.assertEqual(self.view.property('counter'), '1 / 1')

    def test_trimming_preserves_selected_match(self):
        self.controller.document.setMaximumBlockCount(3)
        self.set_text('error first\nerror second\nerror third')
        self.search('error')
        self.view.step.emit(1)
        self.view.appendLog('tail')
        self.wait_for_search()
        match = self.controller.matches[self.controller.index]
        self.assertEqual(match.block().text(), 'error second')
        self.assertEqual(self.view.property('counter'), '1 / 2')

    def test_many_matches_keep_all_results_navigable(self):
        self.set_text('\n'.join(['error'] * 2200))
        self.search('error')
        self.assertEqual(len(self.controller.matches), 2200)
        self.view.step.emit(-1)
        self.assertEqual(self.view.property('counter'), '2200 / 2200')

    def test_query_change_cancels_stale_batches(self):
        self.set_text('error ' * 2200 + 'warning')
        self.view.setProperty('query', 'error')
        self.controller.scan.stop()
        self.controller._batch()
        self.view.setProperty('query', 'warning')
        self.wait_for_search()
        self.assertEqual(self.view.property('counter'), '1 / 1')
        self.assertEqual(self.controller.matches[0].selectedText(), 'warning')

    def test_search_bar_stays_visible_after_clear(self):
        self.tabs.resize(640, 360)
        self.tabs.show()
        self.app.processEvents()
        bar = self.view.findChild(QObject, 'logSearchBar')
        self.assertIsNotNone(bar)
        self.assertTrue(bar.isVisible())
        self.view.clearSearch()
        self.assertTrue(bar.isVisible())


if __name__ == '__main__':
    unittest.main()
