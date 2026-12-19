"""Server Mod rows stay plain data until ServerReport.qml paints them."""
import os
import tempfile
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtWidgets import QApplication

import launcher_app.servers.server_details as mod_list
from launcher_app.servers.server_details import ServerDetailsView

_app = QApplication.instance() or QApplication([])


def make_files(directory, names):
    for name in names:
        with open(os.path.join(directory, name), 'wb') as stream:
            stream.write(b'x')


class StateTests(unittest.TestCase):
    def test_is_disabled(self):
        self.assertTrue(mod_list.is_disabled('a.jar.disabled'))
        self.assertTrue(mod_list.is_disabled('A.JAR.DISABLED'))
        self.assertFalse(mod_list.is_disabled('a.jar'))

    def test_state_text(self):
        self.assertEqual(mod_list.state_text('a.jar'), mod_list.STATE_ENABLED)
        self.assertEqual(mod_list.state_text('a.jar.disabled'), mod_list.STATE_DISABLED)

    def test_is_mod_file(self):
        self.assertTrue(mod_list.is_mod_file('a.jar'))
        self.assertTrue(mod_list.is_mod_file('a.jar.disabled'))
        self.assertFalse(mod_list.is_mod_file('a.zip'))
        self.assertFalse(mod_list.is_mod_file('notes.txt'))


class ListableTests(unittest.TestCase):
    def test_lists_only_mod_files_sorted(self):
        with tempfile.TemporaryDirectory() as temp:
            make_files(temp, ['b.jar', 'a.jar', 'notes.txt', 'c.jar.disabled'])
            self.assertEqual(mod_list.listable_mods(temp),
                             ['a.jar', 'b.jar', 'c.jar.disabled'])

    def test_missing_directory_returns_empty(self):
        self.assertEqual(mod_list.listable_mods(''), [])
        self.assertEqual(mod_list.listable_mods(os.path.join('no', 'dir')), [])

    def test_directories_are_skipped(self):
        with tempfile.TemporaryDirectory() as temp:
            os.makedirs(os.path.join(temp, 'somefolder.jar'))
            make_files(temp, ['a.jar'])
            self.assertEqual(mod_list.listable_mods(temp), ['a.jar'])


class QuickReportTests(unittest.TestCase):
    def page_for(self, directory):
        view = ServerDetailsView()
        self.addCleanup(view.deleteLater)
        view.server_dir = directory
        page = view._build_mods()
        self.addCleanup(page.deleteLater)
        return page.rootObject()

    def test_quick_rows_keep_full_filenames_and_state_text(self):
        with tempfile.TemporaryDirectory() as temp:
            os.mkdir(os.path.join(temp, 'mods'))
            make_files(os.path.join(temp, 'mods'), ['create.jar', 'lootbeams.jar.disabled'])
            form = self.page_for(temp)
            rows = form.property('files')
            self.assertEqual([row['caption'] for row in rows], [
                '启用  ·  create.jar', '已停用  ·  lootbeams.jar.disabled'])
            self.assertEqual([row['disabled'] for row in rows], [False, True])

    def test_quick_summary_reports_enabled_and_disabled_counts(self):
        with tempfile.TemporaryDirectory() as temp:
            os.mkdir(os.path.join(temp, 'mods'))
            make_files(os.path.join(temp, 'mods'), ['a.jar', 'b.jar.disabled'])
            form = self.page_for(temp)
            self.assertEqual(form.property('heading'), 'Mod')
            self.assertIn('共 2 个', form.property('summary'))
            self.assertIn('启用 1', form.property('summary'))
            self.assertIn('已停用 1', form.property('summary'))

    def test_disabled_suffix_is_not_stripped_for_qml(self):
        with tempfile.TemporaryDirectory() as temp:
            os.mkdir(os.path.join(temp, 'mods'))
            make_files(os.path.join(temp, 'mods'), ['a.jar.disabled'])
            form = self.page_for(temp)
            self.assertIn('a.jar.disabled', form.property('files')[0]['caption'])

    def test_empty_directory_has_no_fake_widget_placeholder(self):
        with tempfile.TemporaryDirectory() as temp:
            form = self.page_for(temp)
            self.assertEqual(form.property('files'), [])
            self.assertIn('共 0 个', form.property('summary'))


if __name__ == '__main__':
    unittest.main()
