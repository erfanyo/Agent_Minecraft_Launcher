from launcher_app.ui.ui_notifications import inline_notice
import os
import time
from launcher_app.core.log_privacy import redact_text
from PySide6.QtCore import Qt, QTimer
from launcher_app.core.i18n import t
import paths
from settings import load_settings, save_settings


class WindowEvents:
    def maybe_prompt_plugin_for_mods(self):
        """检测到对应 Mod 后，以不阻断操作的卡片提示可选插件。

        见 ``plugin_prompt`` 与 docs/PLUGIN_IDEAS.md 的红线:**只问一次**、把拒绝也
        记住、绝不静默启用。这里仅在启动后调用一次。
        """
        try:
            import launcher_app.extensions.plugin_prompt as pp
            installed = pp.installed_mod_names(paths.GAME_DIR)
            if not installed:
                return
            pending = pp.pending_prompts(self.settings, installed,
                                         pp.missing_candidates(self.settings))
        except Exception:
            return                       # 探测失败不该影响启动
        if not pending or not self.isVisible():
            return                       # 测试/后台场景不展示
        self._plugin_notice_queue = list(pending)
        self._show_next_plugin_notice()

    def _show_next_plugin_notice(self):
        """一次只展示一个提示；没有 modal event loop，其他页面始终可操作。"""
        if getattr(self, '_plugin_notice', None) is not None:
            return
        queue = getattr(self, '_plugin_notice_queue', [])
        if not queue:
            return
        item = queue.pop(0)
        self._plugin_notice = True
        self._plugin_notice_item = item
        if not getattr(self, '_plugin_notice_signal_connected', False):
            self.plugin_notice_decided.connect(self._finish_plugin_notice)
            self._plugin_notice_signal_connected = True
        text = t('检测到 {v0}；插件「{v1}」可提供对应的管理界面。启用后下次启动生效，也能在「设置 → 插件」里调整。').format(
            v0=(', '.join(item['mods'])), v1=(item['name']))
        self.show_plugin_notice(text, t('启用插件'), t('暂不启用'))

    def _finish_plugin_notice(self, declined):
        item = getattr(self, '_plugin_notice_item', None)
        if item is None:
            return
        import launcher_app.extensions.plugin_prompt as pp
        data = pp.remember(load_settings(), item['id'], declined=declined)
        if not declined:
            enabled = set(data.get('plugins_enabled', []) or [])
            enabled.add(item['id'])
            data['plugins_enabled'] = sorted(enabled)
            disabled = set(data.get('plugins_disabled', []) or [])
            disabled.discard(item['id'])
            data['plugins_disabled'] = sorted(disabled)
        save_settings(data)
        self.settings = data
        self.hide_plugin_notice()
        self._plugin_notice = None
        self._plugin_notice_item = None
        self.statusBar().showMessage(
            '已启用插件，下次启动生效' if not declined else '已记住，下次不再提醒该插件', 4000)
        QTimer.singleShot(0, self._show_next_plugin_notice)

    def closeEvent(self, event):
        self.settings_center.flush_autosave()
        if getattr(self.home_panel.server_center, '_busy', False):
            inline_notice(self, t('服务端任务尚未结束'), t('请等待服务端扫描、导入或补全任务结束后再关闭启动器。'))
            event.ignore()
            return
        """窗口关闭:卸载本地 AI 引擎(llama-server),确保无残留进程。"""
        self._save_window_geometry()
        self.download_tasks.cancel()
        if self._launch_task is not None:
            self._launch_task.cancel()
        self.version_manifest.cancel()
        self.game_sessions.detach()
        self._stop_in_game_ai()
        memory = getattr(self, '_memory_launch_controller', None)
        if memory is not None:
            memory.close()
        self._running_scan_timer.stop()
        if self._running_scan_task is not None:
            self._running_scan_task.cancel()
        if self._server_running_task is not None:
            self._server_running_task.cancel()
        if hasattr(self, "ai_dock"):
            try:
                self.ai_dock.shutdown()
                if self.ai_dock.isFloating():
                    # A Quick surface that has crossed the native/embedded boundary
                    # must be embedded again before its parent window is destroyed.
                    self.ai_dock.hide()
                    self.ai_dock.setFloating(False)
            except Exception:
                pass
        super().closeEvent(event)

    # ---- AI 助手 ----
    def _log_feedback_setup(self):
        """启动器反馈进日志:状态栏消息 + 未捕获异常 → 「启动器日志」(并写文件供 AI 读取)。"""
        self.statusBar().messageChanged.connect(
            lambda m: self._log_feedback(m, "状态"))
        # 日志文件(供 AI 定位问题读取):.minecraft/logs/launcher.log
        try:
            self._launcher_log_path = os.path.join(paths.GAME_DIR, "logs", 'launcher.log')
            os.makedirs(os.path.dirname(self._launcher_log_path), exist_ok=True)
        except Exception:
            self._launcher_log_path = None
        # 未捕获异常 → 记录(主线程);worker 线程由各自 try/except 报
        import sys as _sys
        _sys.excepthook = self._excepthook

    def _log_feedback(self, text, tag="", force=False):
        """把一条反馈写进「启动器日志」(线程安全:经 QTimer 回主线程 append)+ 日志文件。"""
        from shiboken6 import isValid
        if not isValid(self):
            return
        text = redact_text(text, self.settings).strip()
        if not text:
            return
        line = f"[{time.strftime('%H:%M:%S')}]{(' ' + str(tag)) if tag else ''} {text}"
        def _ap():
            if hasattr(self, "status_bubble"):
                if tag == "状态":
                    self.status_bubble.report_status(text)
                elif tag == "异常":
                    self.status_bubble.report(text.splitlines()[-1], True)
            self.log_view.appendLog(line)
            if self._launcher_log_path:
                try:
                    with open(self._launcher_log_path, "a", encoding="utf-8") as f:
                        f.write(line + "\n")
                except Exception:
                    pass
        QTimer.singleShot(0, self, _ap)

    def _excepthook(self, etype, evalue, tb):
        import traceback
        self._log_feedback("未捕获异常:\n" + "".join(traceback.format_exception(etype, evalue, tb)),
                           "异常", force=True)

    def _build_drop_overlay(self):
        """拖入文件时的覆盖层:整窗发白,提示「松手 → 尝试作为整合包安装」。"""
        self.workspace_shell.set_drop_overlay_text(t("RELEASE_TO_INSTALL_AS_MODPACK"))
        self.workspace_shell.hide_drop_overlay()

        # AI 浮窗专用落点；使用 Qt 拖放协议而非顶层窗口坐标，Wayland 也能识别。
    def _on_my_instances_page(self) -> bool:
        """当前是否在「我的实例」页(只有在这页,拖入文件才当作整合包安装)。"""
        return getattr(self, "_my_inst_tab_idx", 0) == self.main_tabs.currentIndex()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and self._on_my_instances_page():
            e.acceptProposedAction()
            if hasattr(self, "show_drop_overlay"):
                self.show_drop_overlay()
        else:
            e.ignore()

    def dragMoveEvent(self, e):
        if e.mimeData().hasUrls() and self._on_my_instances_page():
            e.acceptProposedAction()

    def dragLeaveEvent(self, e):
        if hasattr(self, "hide_drop_overlay"):
            self.hide_drop_overlay()

    def dropEvent(self, e):
        if hasattr(self, "hide_drop_overlay"):
            self.hide_drop_overlay()
        if e.mimeData().hasUrls() and self._on_my_instances_page():
            folders = []
            for u in e.mimeData().urls():
                path = u.toLocalFile()
                if u.isLocalFile() and os.path.isdir(path):
                    folders.append(path)
                elif u.isLocalFile() and path:
                    self.install_modpack_from_path(path)
            if folders:
                enabled = getattr(getattr(self, 'skill_mgr', None), 'is_enabled',
                                  lambda _name: False)('smart_import') is True
                if enabled:
                    for folder in list(dict.fromkeys(folders)):
                        self.install_modpack_from_path(folder)
                else:
                    from launcher_app.resources.folder_instance_import import start_import
                    start_import(self, list(dict.fromkeys(folders)))
            e.setDropAction(Qt.DropAction.CopyAction)
            e.accept()
        else:
            e.ignore()   # 其它页面:不当作整合包,交由该页控件处理(如实例详情列表拷入文件夹)

    def install_modpack_from_path(self, path: str, *, safety_checked=False):
        return self._pack_imports().import_archive(path, safety_checked=safety_checked, classic=False)

    def _place_download_ball(self):
        """状态球在内容区右下角；手动拖动后按相对位置随窗口缩放。"""
        if not hasattr(self, "dl_indicator"):
            return
        if self.dl_indicator._dragging is not None:
            return
        central = self.dl_indicator.parentWidget()
        if central is None or central.width() <= 0 or central.height() <= 0:
            return
        margin = 12
        width = max(0, central.width() - self.dl_indicator.width())
        height = max(0, central.height() - self.dl_indicator.height())
        relative = self.dl_indicator._relative_position
        if relative is None:
            x, y = max(0, width - margin), max(0, height - margin)
        else:
            x, y = round(width * relative[0]), round(height * relative[1])
        self.dl_indicator.move(x, y)
