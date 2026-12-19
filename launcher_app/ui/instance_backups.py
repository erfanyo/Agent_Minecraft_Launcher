"""Manage one instance's backups and saves from a Qt Quick page."""
from launcher_app.ui.dialog_buttons import StandardButton
from pathlib import Path
import shutil

from PySide6.QtCore import QObject
from launcher_app.core.backup import backup_instance, list_backups, set_ftb_backup_frequency
from launcher_app.core.i18n import t
from launcher_app.ui.ui_notifications import action_question


def backups_properties(has_ftb) -> dict:
    """Initial properties for InstanceBackups.qml (shared scene and wrapper)."""
    return {"hasFtb": has_ftb, "labels": {
        "backups": t("备份历史"), "backup": t("立即备份"), "folder": t("打开备份目录"),
        "remove": t("删除所选备份…"), "refresh": t("刷新"), "ftb": t("FTB 自动备份"),
        "interval": t("FTB Backups 自动备份间隔(分钟):"), "apply": t("应用到 FTB Backups 配置"),
        "saves": t("本地存档"), "openSave": t("打开所选存档目录"), "deleteSave": t("删除所选存档…"),
        "confirmDelete": t('确认删除'), "cancelDelete": t('取消'),
    }}


class InstanceBackupsController(QObject):
    """Embedded instance-backups controller for an existing InstanceBackups.qml root."""

    def __init__(self, instance, directory, game, has_ftb, open_directory, scene, host, parent=None):
        super().__init__(parent if parent is not None else scene)
        self.root = scene
        self.host = host
        self.instance = instance
        self.game = game
        self.directory = Path(directory)
        self.backups_dir = Path(game) / "backups" / instance
        self.worlds_dir = self.directory / "saves"
        self.open_directory = open_directory
        self._pending_delete = None
        self.root.refresh.connect(self.reload)
        self.root.makeBackup.connect(self.backup)
        self.root.removeBackups.connect(self.delete_backups)
        self.root.removeBackupsRequested.connect(self.request_delete_backups)
        self.root.openBackups.connect(lambda: open_directory(str(self.backups_dir)))
        self.root.openSave.connect(self.open_save)
        self.root.removeSave.connect(self.delete_save)
        self.root.removeSaveRequested.connect(self.request_delete_save)
        self.root.confirmPending.connect(self.confirm_pending_delete)
        if has_ftb:
            self.root.applyInterval.connect(self.apply_interval)
        self.reload()

    def rootObject(self):
        return self.root

    def reload(self):
        try:
            records = list_backups(self.instance, self.game)
            worlds = sorted(p.name for p in self.worlds_dir.iterdir() if p.is_dir()) if self.worlds_dir.is_dir() else []
        except OSError as error:
            self.root.setProperty("message", str(error))
            return
        rows = []
        for record in records:
            tag = ("[存档]" if record["has_saves"] else "") + ("[Mod列表]" if record["has_mods"] else "")
            rows.append({"key": record["stamp"], "label": (record["stamp"] + "  " + tag).rstrip()})
        self.root.setProperty("backups", rows)
        self.root.setProperty("saves", worlds)
        keys = {row["key"] for row in rows}
        self.root.setProperty("selectedBackups", [name for name in self.selection() if name in keys])
        if self.root.property("selectedSave") not in worlds:
            self.root.setProperty("selectedSave", "")

    def selection(self):
        selected = self.root.property("selectedBackups")
        return selected.toVariant() if hasattr(selected, "toVariant") else selected

    def backup(self):
        try:
            result = backup_instance(self.instance, self.game, str(self.directory))
            self.root.setProperty("message", str(result))
        except Exception as error:
            self.root.setProperty("message", str(error))
        self.reload()

    def apply_interval(self, minutes):
        if 1 <= minutes <= 1440:
            self.root.setProperty("message", set_ftb_backup_frequency(self.instance, minutes, self.game))

    def confirm(self, message):
        checker = getattr(self.host, "confirm", None)
        if callable(checker):
            return bool(checker(message))
        return action_question(self.host, t("确认删除"), message, StandardButton.Yes | StandardButton.No, StandardButton.No) == StandardButton.Yes

    def delete_backups(self):
        try:
            names = set(self.selection())
            paths = [Path(row["path"]) for row in list_backups(self.instance, self.game) if row["stamp"] in names]
            if paths and self.confirm(t("删除 {v0} 个备份?").format(v0=len(paths))):
                for path in paths:
                    shutil.rmtree(path)
        except OSError as error:
            self.root.setProperty("message", str(error))
        self.reload()

    def _backup_paths_for_selection(self):
        try:
            names = set(self.selection())
            return [Path(row["path"]) for row in list_backups(self.instance, self.game) if row["stamp"] in names]
        except OSError as error:
            self.root.setProperty("message", str(error))
            return []

    def request_delete_backups(self):
        paths = self._backup_paths_for_selection()
        if not paths:
            self._pending_delete = None
            self.root.setProperty("confirmVisible", False)
            return
        self._pending_delete = ("backups", paths)
        self.root.setProperty("confirmText", t("删除 {v0} 个备份?").format(v0=len(paths)))
        self.root.setProperty("confirmVisible", True)

    def _delete_backup_paths(self, paths):
        try:
            for path in paths:
                shutil.rmtree(path)
        except OSError as error:
            self.root.setProperty("message", str(error))
        self.reload()

    def request_delete_save(self):
        path = self.selected_world()
        if not path:
            self._pending_delete = None
            self.root.setProperty("confirmVisible", False)
            return
        self._pending_delete = ("save", path)
        self.root.setProperty("confirmText", t("确定删除存档 {v0} 吗?\n(建议先备份)").format(v0=path.name))
        self.root.setProperty("confirmVisible", True)

    def _delete_world(self, path):
        try:
            shutil.rmtree(path)
        except OSError as error:
            self.root.setProperty("message", str(error))
        self.reload()

    def confirm_pending_delete(self):
        self.root.setProperty("confirmVisible", False)
        pending = self._pending_delete
        self._pending_delete = None
        if not pending:
            return
        action, payload = pending
        if action == "backups":
            self._delete_backup_paths(payload)
        elif action == "save":
            self._delete_world(payload)

    def selected_world(self):
        name = self.root.property("selectedSave")
        if name and Path(name).name == name and name not in (".", ".."):
            path = self.worlds_dir / name
            if path.is_dir():
                return path
        return None

    def delete_save(self):
        path = self.selected_world()
        if path and self.confirm(t("确定删除存档 {v0} 吗?\n(建议先备份)").format(v0=path.name)):
            try:
                shutil.rmtree(path)
            except OSError as error:
                self.root.setProperty("message", str(error))
            self.reload()

    def open_save(self):
        path = self.selected_world()
        if path:
            self.open_directory(str(path))




def __getattr__(name):
    if name != 'InstanceBackups':
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class InstanceBackups(QuickSurface):
        """Standalone QuickSurface wrapper; keeps the legacy widget page API."""

        def __init__(self, instance, directory, game, has_ftb, open_directory):
            super().__init__("InstanceBackups.qml", backups_properties(has_ftb))
            self.root = self.rootObject()
            self._controller = InstanceBackupsController(
                instance, directory, game, has_ftb, open_directory, self.root, self, parent=self)

        @property
        def instance(self):
            return self._controller.instance

        @instance.setter
        def instance(self, value):
            self._controller.instance = value

        @property
        def game(self):
            return self._controller.game

        @game.setter
        def game(self, value):
            self._controller.game = value

        @property
        def directory(self):
            return self._controller.directory

        @directory.setter
        def directory(self, value):
            self._controller.directory = Path(value)

        @property
        def backups_dir(self):
            return self._controller.backups_dir

        @backups_dir.setter
        def backups_dir(self, value):
            self._controller.backups_dir = Path(value)

        @property
        def worlds_dir(self):
            return self._controller.worlds_dir

        @worlds_dir.setter
        def worlds_dir(self, value):
            self._controller.worlds_dir = Path(value)

        @property
        def open_directory(self):
            return self._controller.open_directory

        @open_directory.setter
        def open_directory(self, value):
            self._controller.open_directory = value

        def confirm(self, message):
            return action_question(self, t("确认删除"), message, StandardButton.Yes | StandardButton.No, StandardButton.No) == StandardButton.Yes

        def reload(self):
            return self._controller.reload()

        def selection(self):
            return self._controller.selection()

        def backup(self):
            return self._controller.backup()

        def apply_interval(self, minutes):
            return self._controller.apply_interval(minutes)

        def delete_backups(self):
            return self._controller.delete_backups()

        def selected_world(self):
            return self._controller.selected_world()

        def delete_save(self):
            return self._controller.delete_save()

        def open_save(self):
            return self._controller.open_save()
    globals()['InstanceBackups'] = InstanceBackups
    return InstanceBackups
