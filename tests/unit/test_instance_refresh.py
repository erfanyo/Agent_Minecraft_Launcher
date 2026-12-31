import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from launcher_app.instances.instance_catalog_service import InstanceCatalogService
from launcher_app.instances.instance_catalog_service import fingerprint


class RefreshTests(unittest.TestCase):
    def test_refresh_rescans_only_after_moving_a_base_version(self):
        from launcher_app.instances.instances import scan_instances
        with tempfile.TemporaryDirectory() as root:
            versions = Path(root, 'versions')
            for name, metadata in [('1.20', '{}'), ('example', '{"inheritsFrom":"1.20"}')]:
                folder = versions / name
                folder.mkdir(parents=True)
                (folder / (name + '.json')).write_text(metadata)
            (versions / '1.20' / '1.20.jar').touch()
            service = InstanceCatalogService(lambda: root, lambda i: str(versions / i))
            with patch('launcher_app.instances.instance_catalog_service.scan_instances', wraps=scan_instances) as scan:
                self.assertEqual([i['id'] for i in service.refresh()], ['example'])
                self.assertEqual(scan.call_count, 2)
                scan.reset_mock()
                self.assertEqual([i['id'] for i in service.refresh()], ['example'])
                scan.assert_called_once_with(root)

    def test_remove_game_path_preserves_files_and_switches(self):
        from types import SimpleNamespace
        from PySide6.QtWidgets import QMessageBox
        from launcher_app.ui.version_home import VersionHomeController as VersionHome
        with tempfile.TemporaryDirectory() as root:
            current = Path(root, 'custom')
            current.mkdir()
            save_file = current / 'world.dat'
            save_file.write_text('keep')
            for history, expected in (([str(current)], str(Path(root, 'default'))),
                                      ([str(current), str(Path(root, 'other'))], str(Path(root, 'other')))):
                owner = SimpleNamespace(_game_dir_key=VersionHome._game_dir_key,
                                        _dialog_parent=lambda: None,
                                        _fill_game_dir_combo=Mock(), refresh_requested=Mock())
                with patch('settings.load_settings', return_value={
                        'game_dir': str(current), 'game_dirs_history': history}), \
                     patch('settings.save_settings') as save, \
                     patch('paths.DEFAULT_GAME_DIR', str(Path(root, 'default'))), \
                     patch('paths.set_game_dir') as switch, \
                     patch('launcher_app.ui.version_home.action_question', return_value=QMessageBox.StandardButton.Yes):
                    VersionHome._remove_game_dir(owner)
                switch.assert_called_once_with(expected)
                self.assertNotIn(str(current), save.call_args.args[0]['game_dirs_history'])
                self.assertEqual(save_file.read_text(), 'keep')
                owner.refresh_requested.emit.assert_called_once_with()

    def test_record_is_not_rewritten(self):
        with tempfile.TemporaryDirectory() as root:
            service = InstanceCatalogService(lambda: root, lambda i: str(Path(root, 'versions', i)))
            rows = [{'id': 'demo', 'base': '1.21.1', 'loader': None}]
            service.write_record(rows)
            record = Path(root, 'versions', '实例记录.json')
            before = record.stat().st_mtime_ns
            service.write_record(rows)
            self.assertEqual(before, record.stat().st_mtime_ns)

    def test_delayed_copy_and_new_versions_directory(self):
        with tempfile.TemporaryDirectory() as root:
            before = fingerprint(root)
            folder = Path(root, 'versions', 'demo')
            folder.mkdir(parents=True)
            empty = fingerprint(root)
            self.assertNotEqual(before, empty)
            (folder / 'demo.json').write_text('{"id":"demo"}')
            ready = fingerprint(root)
            self.assertNotEqual(empty, ready)
            Path(root, 'versions', '实例记录.json').write_text('{}')
            self.assertEqual(ready, fingerprint(root))

    def test_cancel_keeps_game_directory(self):
        from PySide6.QtWidgets import QApplication, QLineEdit
        from settings.center import SettingsCenter
        app = QApplication.instance() or QApplication([])
        owner = Mock()
        owner.game_page.rootObject.return_value.property.return_value = 'E:/test/.minecraft'
        with patch('launcher_app.ui.file_picker.pick_folder', return_value='') as dialog:
            SettingsCenter._browse_game_dir(owner)
        owner._set_game_dir.assert_not_called()
        self.assertEqual(dialog.call_args.args[2], 'E:/test/.minecraft')

    def test_home_path_combo_rebuild_does_not_emit_change(self):
        from launcher_app.ui.version_home import VersionHomeController as VersionHome
        owner = Mock()
        owner._game_dirs.return_value = ['D:/other/.minecraft']
        with patch('settings.load_settings', return_value={'game_dir': 'E:/test/.minecraft'}):
            VersionHome._fill_game_dir_combo(owner)
        props = dict(call.args for call in owner.storage_selector.rootObject().setProperty.call_args_list)
        self.assertEqual([r['path'] for r in props['paths']],
                         ['E:/test/.minecraft', 'D:/other/.minecraft', '__add__'])
        owner._set_game_dir.assert_not_called()

    def test_home_cancel_only_restores_combo(self):
        from PySide6.QtWidgets import QApplication
        from launcher_app.ui.version_home import VersionHomeController as VersionHome
        app = QApplication.instance() or QApplication([])
        owner = Mock()
        with patch('launcher_app.ui.version_home.pick_folder', return_value='') as dialog:
            VersionHome._add_new_game_dir(owner)
        owner._fill_game_dir_combo.assert_called_once_with()
        owner._set_game_dir.assert_not_called()
        self.assertTrue(dialog.called)

    def test_home_path_change_requests_one_refresh(self):
        from launcher_app.ui.version_home import VersionHomeController as VersionHome
        owner = Mock()
        owner._game_dirs.return_value = []
        with patch('settings.load_settings', return_value={}) as load, \
             patch('settings.save_settings') as save, \
             patch('paths.set_game_dir') as set_dir:
            VersionHome._set_game_dir(owner, 'E:/new/.minecraft')
        set_dir.assert_called_once_with('E:/new/.minecraft')
        owner.refresh_requested.emit.assert_called_once_with()
        owner._fill_game_dir_combo.assert_called_once_with()
        save.assert_called_once()


if __name__ == '__main__':
    unittest.main()
