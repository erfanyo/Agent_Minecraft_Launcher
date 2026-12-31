"""Qt workflow for building a reviewable server candidate from a client instance."""

from launcher_app.core.i18n import t
from launcher_app.ui.ui_notifications import task_notice, task_warning, inline_notice, inline_warning
import os
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QTimer, Qt, Signal
from PySide6.QtGui import QGuiApplication

from launcher_app.core.background_tasks import BackgroundTask
from launcher_app.ui.export_paths import compose_zip_destination
from launcher_app.servers.server_pack_builder import build_candidate_server_pack, supported_conversion


def _select_java(game_dir, minecraft, task):
    from launcher_app.runtime.java_manager import ensure_java, java_version_probe, minecraft_java_range
    from settings import load_settings
    minimum, maximum = minecraft_java_range(minecraft)
    preferred = str((load_settings().get('java_paths') or {}).get(str(minimum)) or '').strip()
    if preferred and Path(preferred).is_file():
        major, error = java_version_probe(preferred)
        if not error and major >= minimum and (maximum is None or major <= maximum):
            task.report_status(f'使用 Java 管理中设置的 Java {major}。')
            return preferred
    return ensure_java(os.path.join(game_dir, 'runtime'), minimum,
                       max_major=maximum, prefer_managed=(maximum == 8),
                       status_callback=task.report_status,
                       progress_callback=task.report_progress)


class ServerPackBuilderDialog(QObject):
    """Server conversion controller with embedded Quick and standalone hosts."""
    finished = Signal(int)

    def __init__(self, *, instance_id, instance_dir, game_dir, minecraft,
                 loader, loader_version, parent=None, tabs=None):
        super().__init__()
        self._owner_context = parent
        self._tabs = tabs
        self._standalone = tabs is None
        self._test_active = False
        self._workflow_active = False
        self._test_center = None
        self._test_server_id = None
        self.instance_id = instance_id
        self.instance_dir = instance_dir
        self.game_dir = game_dir
        self.minecraft = minecraft
        self.loader = loader or ''
        self.loader_version = loader_version or ''
        self._task = None

        saves = Path(self.instance_dir, "saves")
        worlds = [{"key": "", "label": t("不带存档（推荐）")}]
        if saves.is_dir():
            worlds.extend({"key": p.name, "label": t("带入存档：") + p.name} for p in sorted(saves.iterdir())
                          if p.is_dir() and not p.is_symlink())
        supported, reason = supported_conversion(self.loader, self.minecraft)
        properties = {
            "serverName": self.instance_id + " 服务端", "directory": str(Path(self.game_dir, "exports")),
            "filename": self.instance_id + "-server.zip", "canStart": supported, "worlds": worlds,
            "environment": f"{self.instance_id} · Minecraft {self.minecraft} · {self.loader or ''} {self.loader_version}",
            "message": "" if supported else reason,
            "labels": {"heading": t("<b>客户端实例 → 服务端</b>"), "intro": t("AMCL 会在隔离目录安装对应服务端、复制共用内容，并只排除有明确证据的客户端 Mod。原实例不会被修改；不会启动正式服务器，也不会替你接受 EULA。"),
                       "name": t("服务端名称："), "world": t("初始世界："), "folder": t("保存目录："), "browse": t("选择文件夹…"),
                       "file": t("文件名："), "start": t("开始转换"), "cancel": t("取消"),
                       "warning": t("注意：无法判断适用端的 Mod 会保留；疑似含 Token、Webhook、RCON 密码的配置只会在报告中标记文件名，不会读取或显示密钥值。第一次启动仍应查看日志并人工复核。")},
        }
        if self._standalone:
            from launcher_app.ui.workspace.quick_window import QuickWindow
            self._surface = QuickWindow("ServerConversion.qml", properties)
            self._surface.setWindowModality(Qt.WindowModality.NonModal)
            self._surface.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, False)
            self._surface.setWindowTitle(t('导出为服务端'))
            self._surface.resize(660, 470)
            self._surface.installEventFilter(self)
            self.finished.connect(self._surface.deleteLater)
            self.root = self._surface.rootObject()
        else:
            self._surface = tabs.host
            self.root = tabs.create_server_conversion(properties)
        self.setParent(self._surface)
        self.root.start.connect(self._start)
        self.root.cancel.connect(self._cancel_or_close)
        self.root.chooseDirectory.connect(lambda url: self.root.setProperty("directory", url.toLocalFile()))
        self.root.confirmChoicePicked.connect(self._confirm_ready_choice)

    def rootObject(self):
        return self.root

    def findChild(self, *args):
        return self.root.findChild(*args)

    def property(self, name):
        return self.root.property(name)

    def setProperty(self, name, value):
        return self.root.setProperty(name, value)

    def window(self):
        return self._surface.window()

    def parentWidget(self):
        return self._surface.parentWidget()

    def isVisible(self):
        return self._surface.isVisible() if self._standalone else self.root.isVisible()

    def isHidden(self):
        return not self.isVisible()

    def setVisible(self, visible):
        (self._surface if self._standalone else self.root).setVisible(visible)

    def show(self):
        self.setVisible(True)

    def hide(self):
        self.setVisible(False)

    def eventFilter(self, watched, event):
        if self._standalone and watched is self._surface and event.type() == QEvent.Type.Close:
            self._close_surface(event)
            return True
        return super().eventFilter(watched, event)

    def _cancel_or_close(self):
        from launcher_app.ui.task_center import task_center_for
        hub = task_center_for(self)
        task_id = getattr(self, '_status_task_id', None)
        if hub and task_id and hub.cancel_confirmation(task_id):
            hub.finish_task(task_id, 'cancelled', '已取消，准备目录保留。')
            return
        if hub and task_id and self.root.property("confirmPending"):
            self._confirm_ready_choice("cancel")
            return
        if self._test_active and self._test_center is not None:
            self.root.setProperty("canCancel", False)
            self._test_center.interrupt_repair_test()
        elif self._task is not None and self._task.is_running:
            self._task.cancel()
            self.root.setProperty("canCancel", False)
            self.root.setProperty("message", t('正在取消，请稍候…'))
        else:
            if hub and task_id:
                self._hide_task_details(hub)
            else:
                self.reject()

    def _bind_progress(self, task, message):
        self._task = task
        from launcher_app.ui.task_center import task_center_for
        hub = task_center_for(self)
        if hub and getattr(self, '_status_task_id', None):
            hub.attach_background(task, self._status_task_id, finish=False)
            hub.update_task(self._status_task_id, message=message, state='running')
        self.root.setProperty("message", message)
        self.root.setProperty("indeterminate", True)
        self.root.setProperty("showProgress", True)
        self.root.setProperty("canStart", False)
        self.root.setProperty("cancelText", t('取消任务'))
        self.root.setProperty("canCancel", True)
        self.root.setProperty("editable", False)
        task.status.connect(lambda message: self.root.setProperty("message", message))
        task.progress.connect(self._update_progress)
        task.finished.connect(lambda: self._progress_finished(task))

    def _update_progress(self, done, total):
        if total <= 0:
            self.root.setProperty("indeterminate", True)
        else:
            self.root.setProperty("indeterminate", False)
            self.root.setProperty("progress", min(1000, max(0, int(done * 1000 / total))))

    def _progress_finished(self, task):
        if self._task is not task or self._test_active:
            return
        self.root.setProperty("cancelText", t('关闭'))
        self.root.setProperty("canCancel", True)
        self.root.setProperty("canStart", not self._workflow_active and supported_conversion(self.loader, self.minecraft)[0])
        self.root.setProperty("editable", not self._workflow_active)
        if self.root.property("indeterminate"):
            self.root.setProperty("indeterminate", False)
            self.root.setProperty("progress", 0)

    @staticmethod
    def _hide_task_details(hub):
        if hub.details is not None:
            hub.details.hide()
        else:
            dock = getattr(hub.owner, 'ai_dock', None)
            if dock is not None:
                dock.hide()

    def reject(self):
        from launcher_app.ui.task_center import task_center_for
        hub = task_center_for(self)
        if hub and getattr(self, '_status_task_id', None):
            self._hide_task_details(hub)
            return
        if self._test_active:
            self._cancel_or_close()
            return
        if self._task is not None and self._task.is_running:
            return
        self.hide()
        self.finished.emit(0)

    def _close_surface(self, event):
        from launcher_app.ui.task_center import task_center_for
        hub = task_center_for(self)
        if hub and getattr(self, '_status_task_id', None):
            self._hide_task_details(hub)
            event.ignore()
            return
        if self._test_active:
            self._cancel_or_close()
            event.ignore()
            return
        if self._task is not None and self._task.is_running:
            event.ignore()
            return
        event.accept()
        self.hide()
        self.finished.emit(0)

    def _start(self):
        if self._workflow_active:
            return
        if self._task is not None and self._task.is_running:
            return
        name = self.root.property("serverName").strip()
        if not name:
            inline_notice(self._surface, t('信息不完整'), t('请填写服务端名称。'))
            return
        try:
            output = compose_zip_destination(
                self.root.property("directory"), self.root.property("filename"))
        except ValueError as exc:
            inline_notice(self._surface, t('导出位置不完整'), str(exc))
            return
        if Path(output).exists():
            inline_notice(self._surface, t('文件已存在'), t('请选择一个尚不存在的新文件名。'))
            return
        selected_world = self.root.property("world") or None
        def work(task):
            java = _select_java(self.game_dir, self.minecraft, task)
            result = build_candidate_server_pack(
                self.instance_dir, output, name=name, minecraft=self.minecraft,
                loader=self.loader, loader_version=self.loader_version, java=java,
                selected_world=selected_world,
                status_callback=task.report_status,
                progress_callback=task.report_progress,
                prepare_only=True, game_dir=self.game_dir)
            return result

        task = BackgroundTask(work, self)
        self._bind_progress(task, '正在准备转换…')
        task.failed.connect(lambda message: (self.root.setProperty("message", t('转换失败：') + message),
            inline_warning(self._surface, t('转换失败'), message)))
        task.cancelled_signal.connect(lambda: self.root.setProperty("message", t('转换已取消；未完成的临时目录会自动清理。')))
        task.succeeded.connect(self._finished)
        task.start()

    def _finished(self, result):
        self._workflow_active = True
        self._prepared = result
        self.root.setProperty("indeterminate", False)
        self.root.setProperty("progress", 1000)
        self.root.setProperty("message", t('服务端准备完成，尚未打包。'))
        report = result['report']
        excluded = sum(1 for row in report['mods'] if row['action'] == 'excluded')
        message = (f'已按明确声明排除 {excluded} 个客户端 Mod，服务端文件已准备好。\n\n'
            '现在进行隔离启动测试吗？测试会根据明确的客户端类报错，自动停用未标注的客户端 Mod，'
            '并循环启动验证。你仍需明确同意 Minecraft EULA。\n'
            '测试结束后再生成 ZIP；跳过测试则直接打包，并标注尚未测试。')
        self._ready_result = result
        self.root.setProperty("confirmMessage", message)
        self.root.setProperty("confirmChoices", [
            {"key": "test", "label": t('开始测试')},
            {"key": "package", "label": t('直接打包')}])
        self.root.setProperty("confirmPending", True)

    def _confirm_ready_choice(self, key):
        result = getattr(self, "_ready_result", None)
        self._ready_result = None
        self.root.setProperty("confirmPending", False)
        if key == "cancel":
            self._workflow_active = False
            self.root.setProperty("message", t('已取消等待确认，准备目录保留。'))
            from launcher_app.ui.task_center import task_center_for
            hub = task_center_for(self)
            task_id = getattr(self, '_status_task_id', None)
            if hub and task_id:
                hub.finish_task(task_id, 'cancelled', '已取消等待确认，准备目录保留。')
        elif key == "test":
            if result is not None:
                self._import_for_test(result)
        elif key == "package":
            if result is not None:
                self._package_prepared(result, {'outcome': 'untested', 'disabled': []})

    def _find_server_home(self):
        widget = self._owner_context
        while widget is not None:
            if hasattr(widget, 'server_center') and hasattr(widget, '_server_tab_index'):
                return widget
            if hasattr(widget, 'home_panel'):
                return widget.home_panel
            widget = widget.parentWidget()
        # InstanceManagerDialog is an unparented overlay in the main window.
        for window in QGuiApplication.topLevelWindows():
            home = getattr(window, 'home_panel', None)
            if home is not None:
                return home
        return None

    def _import_for_test(self, result):
        home = self._find_server_home()
        if home is None:
            task_warning(self._surface, t('无法进入测试'), t('找不到服务端页面，将按未测试状态打包。'))
            self._package_prepared(result, {'outcome': 'untested', 'disabled': []})
            return
        center = home.server_center
        if getattr(center, '_busy', False) or center._repair is not None:
            task_warning(self._surface, t('暂时无法进入测试'),
                t('另一个服务端任务仍在进行，本次将按未测试状态打包。'))
            self._package_prepared(result, {'outcome': 'untested', 'disabled': []})
            return
        try:
            server = center.select_package(result['folder'])
        except ValueError as exc:
            task_warning(self._surface, t('无法进入测试'), str(exc))
            self._package_prepared(result, {'outcome': 'untested', 'disabled': []})
            return
        self._test_active = True
        self._test_center = center
        self._test_server_id = server['id']
        if getattr(self, '_status_task_id', None):
            self._previous_center_task_id = getattr(center, '_status_task_id', None)
            center._status_task_id = self._status_task_id
            center._status_managed_workflow = True
        self.root.setProperty("indeterminate", True)
        self.root.setProperty("cancelText", t('中断测试'))
        self.root.setProperty("canCancel", True)
        self.root.setProperty("canStart", False)
        self.root.setProperty("message", t('正在准备第 1 轮测试…'))
        self.root.setProperty("summary", t('已启动 0 轮 · 测试中已停用 0 个 Mod'))
        center.repair_progress.connect(self._show_test_progress)
        def on_finished(summary):
            if summary['serverId'] != server['id']:
                return
            center.repair_finished.disconnect(on_finished)
            center.repair_progress.disconnect(self._show_test_progress)
            self._test_active = False
            self._show_test_progress(dict(summary, stage=(
                '测试通过，正在准备打包…' if summary['outcome'] == 'ready' else
                '测试已中断，正在保存候选服务端…' if summary['outcome'] == 'cancelled' else
                '测试未通过，正在准备候选服务端…')))
            self._package_prepared(result, summary, center=center, server=server)
        center.repair_finished.connect(on_finished)
        QTimer.singleShot(0, lambda: center.start_repair_test(auto_exclude=True))

    def _show_test_progress(self, state):
        if state.get('serverId') != self._test_server_id:
            return
        disabled = state.get('disabled', [])
        self.root.setProperty("message", state.get('stage', '正在测试…'))
        from launcher_app.ui.task_center import task_center_for
        hub = task_center_for(self)
        if hub and getattr(self, '_status_task_id', None):
            hub.update_task(self._status_task_id, message=state.get('stage', '正在测试…'), state='running', total=0)
        self.root.setProperty("summary",
            t('已启动 {v0} 轮 · 测试中已停用 {v1} 个 Mod').format(v0=(state.get('rounds', 0)), v1=(len(disabled))))
        self.root.setProperty("disabledMods", '\n'.join('已停用：' + name for name in disabled))

    def _package_prepared(self, prepared, summary, *, center=None, server=None):
        from launcher_app.servers.server_pack_builder import archive_prepared_server
        def work(task):
            # Stop the test before packaging so configs and selected saves are stable.
            from launcher_app.servers.server_center import ServerCenterController
            ServerCenterController._stop_test_processes(Path(prepared['folder'], 'server'))
            return archive_prepared_server(prepared, summary['disabled'],
                outcome=summary['outcome'], status_callback=task.report_status,
                progress_callback=task.report_progress)
        def done(output):
            label = '候选服务端' if summary['outcome'] not in ('ready', 'untested') else '服务端'
            note = ('启动测试通过，仍需进服验证玩法。' if summary['outcome'] == 'ready' else
                    '未执行启动测试。' if summary['outcome'] == 'untested' else '测试未通过，需要继续修复。')
            self.root.setProperty("indeterminate", False)
            self.root.setProperty("progress", 1000)
            self.root.setProperty("message", t('{v0}已生成：{v1}').format(v0=(label), v1=(output)))
            from launcher_app.ui.task_center import task_center_for
            hub = task_center_for(self)
            if hub and getattr(self, '_status_task_id', None):
                hub.finish_task(self._status_task_id, message=f'{label}已打包：{output}\n{note}')
            else:
                task_notice(self._surface, t('导出完成'),
                    t('{v0}已打包：\n{v1}\n\n测试中排除 {v2} 个 Mod。\n{v3}').format(v0=(label), v1=(output), v2=(len(summary["disabled"])), v3=(note)))
            if center is not None:
                center._status_managed_workflow = False
                center.offer_test_instance_cleanup(server)
                center._status_task_id = getattr(self, '_previous_center_task_id', None)
            else:
                from launcher_app.servers.server_center import ServerCenterController
                try:
                    ServerCenterController._delete_test_instance(
                        {'id': Path(prepared['folder']).name, 'path': str(Path(prepared['folder'], 'server'))},
                        Path(prepared['folder']))
                except (OSError, ValueError, RuntimeError) as exc:
                    task_warning(self._surface, t('临时目录未清理'),
                        t('ZIP 已生成，准备目录仍保留：{v0}\n{v1}').format(v0=(prepared["folder"]), v1=(exc)))
            self.root.setProperty("cancelText", t('关闭'))
        task = BackgroundTask(work, self)
        self._bind_progress(task, '正在停止测试服务端并生成 ZIP…')
        task.succeeded.connect(done)
        task.failed.connect(lambda message: task_warning(self._surface, t('打包失败'),
            message + t('\n准备的服务端目录已保留：') + prepared['folder']))
        task.cancelled_signal.connect(lambda: self.root.setProperty("message",
            t('打包已取消，准备目录已保留：') + prepared['folder']))
        task.start()


def open_server_pack_builder(parent, *, instance_id, instance_dir, game_dir,
                             minecraft, loader, loader_version):
    from launcher_app.ui.task_center import task_center_for
    import hashlib
    hub = task_center_for(parent)
    task_id = 'server-export-' + hashlib.sha256(
        os.path.normcase(os.path.abspath(instance_dir)).encode('utf-8')).hexdigest()[:20]
    if hub and task_id in hub.tasks:
        record = hub.tasks[task_id]
        if record.state in ('running', 'idle') or hub.tabs.indexOf(record.page) >= 0:
            hub.show_task(task_id)
            return record.page
    dialog = ServerPackBuilderDialog(
        instance_id=instance_id, instance_dir=instance_dir, game_dir=game_dir,
        minecraft=minecraft, loader=loader, loader_version=loader_version,
        parent=parent, tabs=hub.tabs if hub else None)
    dialogs = getattr(parent, '_server_builder_dialogs', [])
    dialogs.append(dialog)
    parent._server_builder_dialogs = dialogs
    dialog.finished.connect(lambda _code: dialogs.remove(dialog) if dialog in dialogs else None)
    if hub:
        dialog._status_managed_workflow = True
        task_id = hub.begin_task('导出服务端 · ' + instance_id, task_id=task_id,
                                 page=dialog, cancel=dialog._cancel_or_close)
        hub.update_task(task_id, state='idle')
        hub.show_task(task_id)
    else:
        dialog.show()
    return dialog
