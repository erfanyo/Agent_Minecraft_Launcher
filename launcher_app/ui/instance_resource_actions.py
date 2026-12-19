"""Shared installed-resource card commands and per-instance history dialog."""
from launcher_app.ui.dialog_buttons import StandardButton
from pathlib import Path

from launcher_app.core.background_tasks import BackgroundTask
from launcher_app.core.i18n import t
from launcher_app.instances.resource_history import ResourceHistory, digest
from launcher_app.resources.installed_updates import update_resources
from launcher_app.ui.ui_notifications import action_question, inline_notice, inline_warning


class InstanceResourceActions:
    def _refresh_resource_views(self):
        if self._mods_built:
            self._refresh_mods()
        for kind in self._pack_lists:
            self._refresh_pack_list(kind)

    def _resource_import(self, directory, sources):
        history = ResourceHistory(self.inst_dir)
        files = {}
        try:
            for source in map(Path, sources):
                if source.is_file():
                    name = (Path(directory).absolute() / source.name).relative_to(history.instance).as_posix()
                    files[name] = source
            if files:
                history.apply(t('导入资源'), files)
                self._refresh_resource_views()
        except (ValueError, RuntimeError, OSError) as exc:
            inline_warning(self, t('导入资源'), str(exc))
            return []
        return [p.name for p in files.values()]

    def _resource_action(self, directory, names, action, loader=None, confirm=True):
        if not names:
            inline_notice(self, t('管理资源'), t('请先选择资源。'))
            return
        history = ResourceHistory(self.inst_dir)
        files, expected = {}, {}
        try:
            relative = [(Path(directory).absolute() / name).relative_to(history.instance).as_posix() for name in names]
            if action == 'update':
                self._update_resources(relative, loader)
                return
            if action == 'delete' and confirm and action_question(self, t('删除资源'),
                    t('删除所选资源？之后可从改动记录回滚。'),
                    default=StandardButton.No) != StandardButton.Yes:
                return
            for name in relative:
                source = history.path(name)
                if not source.is_file():
                    raise ValueError(t('此操作仅支持资源文件。'))
                if action != 'delete':
                    disabled = name.lower().endswith('.disabled')
                    if (action == 'enable') != disabled:
                        continue
                    dest = name[:-9] if disabled else name + '.disabled'
                    files[dest] = source
                    expected[dest] = None
                files[name] = None
                expected[name] = digest(source)
            if files:
                label = {'enable': t('启用资源'), 'disable': t('禁用资源'), 'delete': t('删除资源')}[action]
                history.apply(label, files, expected)
                self._refresh_resource_views()
        except (ValueError, RuntimeError, OSError) as exc:
            inline_warning(self, t('管理资源'), str(exc))

    def _update_resources(self, names, loader):
        if getattr(self, '_resource_update', None) is not None:
            inline_notice(self, t('更新'), t('已有更新正在进行。'))
            return
        instance, version = self.inst_dir, self._game_version()
        task = BackgroundTask(lambda job: update_resources(instance, names, version, loader, job.report_status), self)
        self._resource_update = task
        kind = {'mods': 'mods', 'shaderpacks': 'shader', 'resourcepacks': 'resourcepack',
                'saves': 'datapack'}[names[0].split('/', 1)[0]]

        def status(message):
            if self.inst_dir == instance and kind in self._resource_labels:
                label = self._resource_labels[kind]
                label.setProperty("status", message)

        def done(message):
            if self.inst_dir == instance:
                self._refresh_resource_views()
                status(message)
        task.status.connect(status)
        task.succeeded.connect(done)
        task.failed.connect(lambda msg: status(t('资源更新失败') + ' · ' + msg))
        task.finished.connect(task.deleteLater)
        task.finished.connect(lambda: setattr(self, '_resource_update', None))
        inline_notice(self, t('更新'), t('正在检查兼容版本…'))
        task.start()

    def _show_resource_history(self):
        history = ResourceHistory(self.inst_dir)
        from launcher_app.ui.workspace.quick_dialog import QuickDialog
        dialog = QuickDialog(self, "ResourceHistory.qml", t("资源改动记录"), (520, 340), {"labels": {
            "empty": t("暂无资源改动记录。"), "undo": t("回到所选改动之前"), "clear": t("清空记录…"),
            "confirm": t("永久清空此实例的资源回滚记录？当前资源文件会保留。"), "cancel": t("取消"),
        }})
        def refresh():
            rows = []
            for entry, record in history.records():
                label = record["label"] + (" · " + t("待恢复") if record["pending"] else "")
                rows.append(dict(entry=str(entry), label=f"{record['time']}   {label}",
                                 details="\n".join(list(record["changes"])[:6])))
            dialog.content.setProperty("rows", rows)

        def perform(entry=None):
            try:
                if entry is None:
                    history.clear()
                else:
                    history.undo(Path(entry))
                    self._refresh_resource_views()
                refresh()
            except (ValueError, RuntimeError, OSError) as error:
                dialog.content.setProperty("message", str(error))
        dialog.content.undo.connect(perform)
        dialog.content.clearConfirmed.connect(perform)
        refresh()
        dialog.exec()
