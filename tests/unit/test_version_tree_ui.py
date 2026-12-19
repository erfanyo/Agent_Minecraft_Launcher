import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from launcher_app.resources.download_tab import DownloadTab


class InstallVersionPickerUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_quick_major_versions_expose_lazy_release_rows(self):
        tab = DownloadTab(auto_load_versions=False)
        manifest = {
            "versions": [
                {"id": "1.21.4", "type": "release",
                 "releaseTime": "2024-12-03T00:00:00+00:00"},
                {"id": "1.21.1", "type": "release",
                 "releaseTime": "2024-08-08T00:00:00+00:00"},
            ]
        }
        tab._fill_tree(manifest)
        rows = tab.version_tree.form.property('rows')
        self.assertEqual(rows[0]['label'], '1.21.xx')
        self.assertFalse(rows[0]['open'])
        self.assertFalse(any(row['label'].startswith('1.21.4 ') for row in rows))
        tab.version_tree.toggle(0)
        rows = tab.version_tree.form.property('rows')
        self.assertEqual(rows[1]['label'], '1.21.4  (release)')
        self.assertEqual(rows[1]['month'], '2024-12')
        self.assertEqual(rows[1]['depth'], 1)
        tab.close()

    def test_download_version_list_hides_repeated_header(self):
        tab = DownloadTab(auto_load_versions=False)
        self.assertEqual(tab.version_tree.form.objectName(), 'version_tree')
        from PySide6.QtQuickWidgets import QQuickWidget
        self.assertEqual(tab.findChildren(QQuickWidget), [])

    def test_loader_network_failure_keeps_card_available_for_retry(self):
        tab = DownloadTab(auto_load_versions=False)
        tab.mc = "1.21.1"
        jobs = []
        tab._async = lambda *args: jobs.append(args)
        tab._request_loader_versions('neoforge')
        jobs.pop()[3]('offline')
        self.assertIn(('1.21.1', 'neoforge'), tab._loader_failures)
        tab.loader_form.expandLoader.emit('neoforge')
        next(job for job in jobs if job[0][0] == 'loader')[2](['build1', 'build2'])
        tab.loader_form.selectBuild.emit(1)
        self.assertEqual(tab.state()['loader_version'], 'build2')

    def test_stale_loader_result_does_not_overwrite_new_minecraft_version(self):
        tab = DownloadTab(auto_load_versions=False)
        jobs = []
        tab._async = lambda *args: jobs.append(args)
        tab.mc = '1.21.1'
        tab._request_loader_versions('neoforge')
        tab.mc = '1.21.4'
        jobs.pop()[2](['21.1.250'])
        self.assertIsNone(tab.state()['loader_version'])
        self.assertNotIn(('1.21.4', 'neoforge'), tab.loader_versions)


if __name__ == "__main__":
    unittest.main()
