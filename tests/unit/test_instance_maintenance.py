import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from launcher_app.instances.advanced_launch import parse_jvm, apply_jvm
from launcher_app.instances.instance_maintenance import current_core, perform, target


class MaintenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = self.temp.name
        self.folder = Path(self.root, 'versions', 'demo')
        self.folder.mkdir(parents=True)
        self.stop = patch('launcher_app.instances.instance_maintenance.assert_stopped')
        self.stop.start()
        self.addCleanup(self.stop.stop)

    def test_reset_preserves_player_data(self):
        for name in ('options.txt', 'launch_options.json', 'optionsof.txt', 'demo.jar'):
            (self.folder / name).write_text('original')
        for name in ('mods', 'saves', 'config'):
            (self.folder / name).mkdir()
            (self.folder / name / 'keep').write_text('keep')
        with patch('settings.load_settings', return_value={'version_isolation': True}):
            result = perform(self.root, 'demo', 'reset')
        self.assertIn('备份', result)
        self.assertFalse((self.folder / 'options.txt').exists())
        self.assertEqual((self.folder / 'saves' / 'keep').read_text(), 'keep')
        self.assertEqual((self.folder / 'mods' / 'keep').read_text(), 'keep')
        self.assertEqual((self.folder / 'config' / 'keep').read_text(), 'keep')
        self.assertEqual((self.folder / 'demo.jar').read_text(), 'original')
        self.assertEqual(len(list(Path(self.root).glob('versions/_maintenance/*/options.txt'))), 1)

    def test_shared_reset_refused(self):
        with patch('settings.load_settings', return_value={'version_isolation': False}):
            with self.assertRaises(ValueError):
                perform(self.root, 'demo', 'reset')

    def test_path_escape(self):
        with self.assertRaises(ValueError):
            target(self.root, '../outside')

    def test_failed_install_preserves_core(self):
        (self.folder / 'demo.jar').write_bytes(b'old')
        with patch('launcher_app.instances.instance_install_service.InstanceInstallService.create_instance', side_effect=RuntimeError('network')):
            with self.assertRaises(RuntimeError):
                perform(self.root, 'demo', 'modify', version='1.21.1')
        self.assertEqual((self.folder / 'demo.jar').read_bytes(), b'old')

    def test_current_core_reads_flattened_neoforge_launch_argument(self):
        detail = {
            'id': 'demo', 'clientVersion': '1.21.1',
            'mainClass': 'cpw.mods.bootstraplauncher.BootstrapLauncher',
            'arguments': {'game': ['--fml.neoForgeVersion', '21.1.250',
                                   '--fml.mcVersion', '1.21.1']},
            'libraries': [],
        }
        (self.folder / 'demo.json').write_text(json.dumps(detail), encoding='utf-8')
        (self.folder / 'amcl_instance.json').write_text(
            json.dumps({'minecraft_version': '1.21.1', 'loader': 'neoforge'}), encoding='utf-8')
        self.assertEqual(current_core(self.root, 'demo'), ('1.21.1', 'neoforge', '21.1.250'))

    def test_modify_keeps_id_and_data(self):
        (self.folder / 'demo.jar').write_bytes(b'old')
        (self.folder / 'options.txt').write_text('keep')
        def install(service, *args, **kwargs):
            folder = Path(service.game_root, 'versions', '1.21.1')
            folder.mkdir(parents=True)
            (folder / '1.21.1.jar').write_bytes(b'new')
            (folder / '1.21.1.json').write_text(json.dumps({'id': '1.21.1', 'mainClass': 'test.Main', 'libraries': []}))
            return '1.21.1'
        with patch('launcher_app.instances.instance_install_service.InstanceInstallService.create_instance', install):
            perform(self.root, 'demo', 'modify', version='1.21.1')
        self.assertEqual((self.folder / 'demo.jar').read_bytes(), b'new')
        self.assertEqual(json.loads((self.folder / 'demo.json').read_text())['id'], 'demo')
        self.assertEqual((self.folder / 'options.txt').read_text(), 'keep')

    def test_jvm_quotes_and_conflicts(self):
        self.assertEqual(parse_jvm('-Dpath="C:\\My Pack\\config"'), ['-Dpath=C:\\My Pack\\config'])
        self.assertEqual(apply_jvm(['java', '-XX:+UseG1GC', 'Main'], '-XX:+UseZGC'), ['java', '-XX:+UseZGC', 'Main'])
        for invalid in ('-Xmx8G', '-jar evil.jar', '"unclosed'):
            with self.assertRaises(ValueError):
                parse_jvm(invalid)

    def test_ui_sections_and_default_fold(self):
        from PySide6.QtWidgets import QApplication
        from launcher_app.ui.instance_manager import InstanceManagerDialog
        app = QApplication.instance() or QApplication([])
        owner = InstanceManagerDialog({'id': 'demo', 'base': '1.21.1', 'loader': None}, self.root)
        self.assertIn('修改', owner.shell.menu.items())
        actions = owner.shell.stack.currentWidget().rootObject().property("maintenance")
        labels = {action["label"] for action in actions}
        self.assertTrue({'修补核心', '补全文件', '重置'} <= labels)
        self.assertTrue(owner.shell.switch_by_label('设置'))
        page = owner.shell.stack.currentWidget()
        self.assertFalse(page.editor.property("expanded"))
        self.assertTrue(page.editor.property("inherited"))
        owner.close()


if __name__ == '__main__':
    unittest.main()

def test_instance_pages_follow_selection_without_overwriting_other_options(tmp_path, qtbot, request):
    from launcher_app.ui.instance_manager import InstanceManagerDialog
    details = InstanceManagerDialog()
    request.addfinalizer(details.deleteLater)
    for name in ("first", "second"):
        folder = tmp_path / "versions" / name
        folder.mkdir(parents=True)
        path = folder / "launch_options.json"
        path.write_text(json.dumps({"memory_gb": 3, "other": name}))
        details.set_instance({"id": name, "base": "1.21.1"}, str(tmp_path))
        assert details.shell.switch_by_label("设置")
        page = details.shell.stack.currentWidget()
        assert page.root.property("memory") == 3
        page.root.setProperty("memory", 5 if name == "first" else 7)
        page.root.save.emit()
        assert json.loads(path.read_text())["other"] == name
        assert details.shell.switch_by_label("导出")
        export = details.shell.stack.currentWidget().rootObject()
        assert export.property("heading").startswith("导出整合包")
        assert details.shell.switch_by_label("运行配置")
        config = details.shell.stack.currentWidget().rootObject()
        assert config.property("status")
    assert json.loads((tmp_path / "versions/first/launch_options.json").read_text())["memory_gb"] == 5
    assert json.loads((tmp_path / "versions/second/launch_options.json").read_text())["memory_gb"] == 7

def test_backup_page_uses_selected_instance_and_requires_confirmation(tmp_path, qtbot, monkeypatch, request):
    from launcher_app.ui.instance_backups import InstanceBackups
    folder = tmp_path / "versions" / "sample"
    world = folder / "saves" / "World 1"
    world.mkdir(parents=True)
    (world / "level.dat").write_bytes(b"test")
    opened = []
    page = InstanceBackups("sample", folder, str(tmp_path), False, opened.append)
    request.addfinalizer(page.deleteLater)
    page.root.setProperty("selectedSave", world.name)
    page.root.openSave.emit()
    assert opened == [str(world)]
    page.root.makeBackup.emit()
    backups = list(page.backups_dir.iterdir())
    assert len(backups) == 1 and (backups[0] / "saves.zip").is_file()
    page.root.setProperty("selectedBackups", [backups[0].name])
    monkeypatch.setattr(page, "confirm", lambda msg: False)
    page.root.removeBackups.emit()
    page.root.removeSave.emit()
    assert backups[0].exists() and world.exists()
    monkeypatch.setattr(page, "confirm", lambda msg: True)
    page.root.removeBackups.emit()
    assert not backups[0].exists() and world.exists()
    page.root.removeSave.emit()
    assert not world.exists()


def test_backup_page_uses_inline_delete_confirmation(tmp_path, qtbot, request):
    from PySide6.QtCore import QObject
    from launcher_app.ui.instance_backups import InstanceBackups
    folder = tmp_path / "versions" / "sample"
    world = folder / "saves" / "World 1"
    world.mkdir(parents=True)
    (world / "level.dat").write_bytes(b"test")
    page = InstanceBackups("sample", folder, str(tmp_path), False, lambda p: None)
    request.addfinalizer(page.deleteLater)
    page.root.makeBackup.emit()
    backups = list(page.backups_dir.iterdir())
    assert len(backups) == 1
    confirm = page.root.findChild(QObject, "backupConfirm")
    assert confirm is not None and not confirm.property("visible")
    page.root.setProperty("selectedBackups", [backups[0].name])
    page.root.removeBackupsRequested.emit()
    qtbot.wait(50)
    assert confirm.property("visible")
    assert "1" in page.root.property("confirmText")
    page.root.findChild(QObject, "backupConfirmCancel").clicked.emit()
    assert not confirm.property("visible") and backups[0].exists()
    page.root.removeBackupsRequested.emit()
    page.root.findChild(QObject, "backupConfirmDelete").clicked.emit()
    assert not backups[0].exists()
    page.root.setProperty("selectedSave", world.name)
    page.root.removeSaveRequested.emit()
    qtbot.wait(50)
    assert confirm.property("visible")
    assert world.name in page.root.property("confirmText")
    page.root.findChild(QObject, "backupConfirmDelete").clicked.emit()
    assert not world.exists()


def test_invalid_instance_options_leave_file_intact(tmp_path, qtbot, monkeypatch, request):
    from launcher_app.ui import instance_launch_options as module
    options_path = tmp_path / "launch_options.json"
    original = '{"memory_gb": 4, "extra": true}'
    options_path.write_text(original)
    page = module.InstanceLaunchOptions(tmp_path, "1.20.1", lambda: None)
    request.addfinalizer(page.deleteLater)
    page.editor.setProperty("inherited", False)
    page.editor.setProperty("jvmArguments", "-Xmx20G")
    page.root.save.emit()
    assert page.root.property("notice")
    assert options_path.read_text() == original

    page.editor.setProperty("inherited", True)
    page.root.setProperty("javaPath", "test-java")
    monkeypatch.setattr(module, "java_major", lambda path: 8)
    page.root.save.emit()
    assert options_path.read_text() == original
    assert page.root.property("confirmPending") is True
    assert page.root.property("confirmText")
    page.root.setProperty("confirmPending", False)
    assert options_path.read_text() == original
    page.root.save.emit()
    page.root.confirmSave.emit()
    assert 'test-java' in options_path.read_text()
    assert page.root.property("notice") == "已保存"

    options_path.write_text("{")
    page.root.save.emit()
    assert options_path.read_text() == "{"
