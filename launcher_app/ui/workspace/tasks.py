from launcher_app.core.log_privacy import redact_text
from launcher_app.resources.downloader import failure_advice
from launcher_app.ui.download_indicator import bind_download_detail, download_detail_labels
from launcher_app.core.i18n import t
from launcher_app.instances.instance_metadata import HORIZON_EDITION
import paths


class TaskActions:
    def _pack_imports(self):
        controller = getattr(self, '_pack_import_controller', None)
        if controller is None:
            from launcher_app.ui.pack_import_controller import PackImportController
            from launcher_app.ui.smart_import_ui import start_smart_import
            from launcher_app.ui.cloud_download import choose_classic_archive
            from launcher_app.ui.import_safety import check_before_import
            from launcher_app.resources.folder_instance_import import start_import
            controller = PackImportController(
                parent=self,
                smart_enabled=lambda: getattr(getattr(self, 'skill_mgr', None), 'is_enabled', lambda _: False)('smart_import') is True,
                smart_import=lambda path, **kw: start_smart_import(self, path, **kw),
                choose_archive=lambda: choose_classic_archive(self),
                check_archive=lambda path, ready: check_before_import(
                    self, path, ready, require_modpack_format=True),
                import_server=self._import_server_archive,
                import_directory=lambda path: start_import(self, [path]),
                submit=self._run_download, game_root=lambda: paths.GAME_DIR,
                show_status=lambda text: self.statusBar().showMessage(text))
            self._pack_import_controller = controller
        return controller

    def _import_server_archive(self, path):
        self.home_panel.tabs.setCurrentIndex(self.home_panel._server_tab_index)
        self.home_panel.server_center.scan_import(path)

    def _prompt_pack_import_text(self, prompt, default, callback):
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is None:
            return False
        self._pending_pack_import_prompt = ("text", callback)
        root.setProperty("packImportPrompt", str(prompt))
        root.setProperty("packImportTextValue", str(default or ""))
        root.setProperty("packImportTextPending", True)
        return True

    def _confirm_pack_import_text(self, value):
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is not None:
            root.setProperty("packImportTextPending", False)
        pending = getattr(self, "_pending_pack_import_prompt", None)
        self._pending_pack_import_prompt = None
        if pending and pending[0] == "text":
            pending[1]((value or "").strip())

    def _prompt_pack_import_choice(self, prompt, options, callback):
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is None:
            return False
        self._pending_pack_import_prompt = ("choice", callback)
        root.setProperty("packImportChoicePrompt", str(prompt))
        root.setProperty("packImportChoices", [{"key": str(o), "label": str(o)} for o in options])
        root.setProperty("packImportChoicePending", True)
        return True

    def _confirm_pack_import_choice(self, key):
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is not None:
            root.setProperty("packImportChoicePending", False)
        pending = getattr(self, "_pending_pack_import_prompt", None)
        self._pending_pack_import_prompt = None
        if pending and pending[0] == "choice":
            pending[1](str(key or ""))

    def _prompt_import_review(self, message, on_confirm):
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is None:
            return False
        self._pending_import_review = on_confirm
        root.setProperty("importReviewMessage", str(message))
        root.setProperty("importReviewPending", True)
        return True

    def _confirm_import_review(self):
        action = getattr(self, "_pending_import_review", None)
        self._pending_import_review = None
        if callable(action):
            action()

    def _prompt_smart_import_source(self, prompt, options, callback):
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is None:
            return False
        self._pending_smart_import_source = callback
        root.setProperty("smartSourceChoicePrompt", str(prompt))
        root.setProperty("smartSourceChoices", [
            {"key": str(key), "label": str(label)} for key, label in options])
        root.setProperty("smartSourceChoicePending", True)
        return True

    def _confirm_smart_import_source(self, key):
        action = getattr(self, "_pending_smart_import_source", None)
        self._pending_smart_import_source = None
        if callable(action):
            action(str(key or ""))

    def import_modpack(self, path=None, *, safety_checked=False):
        return self._pack_imports().import_archive(path, safety_checked=safety_checked)

    # ---- 下载新实例:左侧菜单 → 分类面板 → 后台下载 ----
    def start_instance_download(self):
        """读取 DownloadTab 的汇总选择,后台线程创建实例(不卡界面)"""
        st = self.download_tab.state()
        if not st["version"]:
            self.download_tab.set_status(t('请先选择一个 Horizon 构建') if st.get('edition') == HORIZON_EDITION
                                         else t('请先选一个游戏版本'))
            return
        if st.get('edition') == HORIZON_EDITION and st.get('instance_id'):
            self._update_running_label()
            if st['instance_id'] in self._running_instances:
                self.download_tab.set_status(t('请先关闭该 Horizon 实例，再更换版本。'))
                return
        from launcher_app.instances.install_requests import InstanceCreateJob
        job = InstanceCreateJob(st, paths.GAME_DIR, self.settings.get('version_isolation'))
        self._run_download(job.run)

    # ---- 后台下载:统一任务对象用 Qt 信号把进度搬回主线程 ----
    def _run_download(self, worker_fn):
        """后台执行下载任务，并统一处理状态、进度、结果和异常。"""
        if self.download_tasks.is_running or (self._launch_task is not None and self._launch_task.is_running):
            self.statusBar().showMessage("已有下载任务正在进行，请等待它完成")
            return
        self._busy_download(True)
        # 左下角指示器:显示 + 归零;下载 tab 进度条也归零
        self._dl_log = []
        self._dl_progress = (0, 1)
        self.dl_indicator.set_progress(0, 1)
        self.dl_indicator.set_completed(False)
        if hasattr(self, 'task_center'):
            self._ensure_dl_overlay(create_download=True)
            self.task_center.begin_task('下载', task_id='download', cancel=self._cancel_current_task)
        self.dl_indicator.setToolTip(t('下载中,点击查看详情'))
        self.dl_indicator.show()
        try:
            self.download_tab.set_progress(0, 1)
        except Exception:
            pass

        if not self.download_tasks.start(worker_fn):
            self._busy_download(False)
            self.statusBar().showMessage("已有下载任务正在进行，请等待它完成")

    def _on_download_status(self, message: str):
        message = redact_text(message, self.settings)
        self.download_tab.set_status(message)
        self.statusBar().showMessage(message)
        self._dl_log.append(message)
        if hasattr(self, 'task_center'):
            self.task_center.update_task('download', message=message)

    def _on_download_progress(self, done: int, total: int):
        self.download_tab.set_progress(done, total)
        self.dl_indicator.set_progress(done, total)
        self._dl_progress = (done, total)
        if hasattr(self, 'task_center'):
            self.task_center.update_task('download', done=done, total=total)

    def _on_download_done(self, ok: bool, error: str):
        error = redact_text(error, self.settings)
        if hasattr(self, 'task_center'):
            self.task_center.finish_task('download', 'completed' if ok else 'failed', error or '下载完成')
        if ok:
            self.statusBar().showMessage("下载任务完成")
            self._dl_log.append("✅ 下载任务完成")
            self.dl_indicator.setToolTip(t('下载完成,点击查看详情'))
            self.dl_indicator.set_completed(True)
        else:
            self.statusBar().showMessage(f"下载失败: {error}")
            self._dl_log.append(f"❌ 下载失败: {error}")
            self.dl_indicator.setToolTip(t('下载失败,点击查看详情'))
            self.dl_indicator.set_completed(False)
        self.dl_indicator.set_progress(1, 1)
        self.dl_indicator.set_completed(ok)
        self.dl_indicator.set_failed(not ok)
        if not ok:
            advice = failure_advice(error)
            self._dl_log.append(advice)
            self.download_tab.set_status(f"下载失败：{error}\n{advice}")
            self.dl_indicator.setToolTip(t('下载失败\n{v0}\n点击查看详情').format(v0=(advice)))
        self._dl_finish(ok)
        job = getattr(self.download_tasks.last_worker, '__self__', None)
        if getattr(job, 'selection', {}).get('edition') == HORIZON_EDITION:
            self.download_tab.horizon_install_finished(ok)
        if not ok and '[CF_MISSING_REPORT]' in error:
            from launcher_app.resources.cf_manual import show_missing_dialog
            show_missing_dialog(self, error, self._retry_download)

    def _on_download_cancelled(self):
        if hasattr(self, 'task_center'):
            self.task_center.finish_task('download', 'cancelled', '已取消')
        if self._launch_task is not None:
            self._stop_launch_button_animation()
        self._dl_log.append("已取消下载。已校验的文件会保留，重试时会尽量复用。")
        self.dl_indicator.set_progress(0, 1)
        self.dl_indicator.set_waiting()
        self.dl_indicator.setToolTip(t('下载已取消，点击查看详情'))
        self._busy_download(False)

    def _cancel_current_task(self):
        if self._launch_task is not None and self._launch_task.is_running:
            self._launch_task.cancel()
        else:
            self.download_tasks.cancel()
        self.dl_indicator.setToolTip(t('正在收尾，稍等一下…'))

    def _retry_download(self):
        if self.download_tasks.state not in {'failed', 'cancelled'}:
            return
        worker = self.download_tasks.last_worker
        if worker is not None:
            self._run_download(worker)

    def _ensure_dl_overlay(self, *, create_download=False, task_title="下载"):
        """把启动器日志与(可选)下载任务注册为任务中心标签页;幂等。

        旧的 ContentOverlay 全屏覆盖层已随任务中心落地删除:详情统一由
        状态球 → 任务中心呈现,不再保留第二套展示路径。
        """
        if not hasattr(self, 'task_center'):
            return
        if 'launcher-log' not in self.task_center.tasks:
            self.task_center.begin_task('启动器日志', task_id='launcher-log', page=self.log_view)
            self.task_center.update_task('launcher-log', state='idle')
        elif self.task_center.tabs.count() == 0:
            self.task_center.register_page('launcher-log', self.log_view)
        if create_download and 'download' not in self.task_center.tasks:
            def live():
                return (list(self._dl_log), self._dl_progress[0], self._dl_progress[1])
            page = self.task_center.tabs.create_download(download_detail_labels())
            bind_download_detail(page, self._dl_log, self._dl_progress[0], self._dl_progress[1],
                live=live, cancel=self._cancel_current_task, retry=self._retry_download,
                running=lambda: self.download_tasks.is_running or (self._launch_task is not None and self._launch_task.is_running),
                retryable=lambda: self.download_tasks.state in {'failed', 'cancelled'})
            self.task_center.begin_task(task_title, task_id='download', page=page,
                                        cancel=self._cancel_current_task)
            self.task_center.update_task('download', state='idle')

    def open_download_detail(self):
        """点击状态球且无待办/失败任务时:打开任务中心详情。"""
        self._ensure_dl_overlay()
        if hasattr(self, 'task_center'):
            self.task_center.present()

    def _dl_finish(self, _ok):
        self._busy_download(False)
        self.load_versions()
        self.refresh_instances()

    def _busy_download(self, busy: bool):
        self.download_tab.set_busy(busy)
        self.launch_btn.setEnabled(not busy)

    def _set_progress(self, done: int, total: int):
        """通用进度回调(实例下载 / Java 下载共用):显示在左下角圆环指示器上"""
        self.dl_indicator.set_progress(done, total)
        if done < total:
            self.dl_indicator.set_completed(False)
        self.dl_indicator.setToolTip(t('下载中,点击查看详情'))
        self.dl_indicator.show()

    def report_download_progress(self, title: str, status: str, done: int, total: int):
        """通用下载进度入口(本地模型 / AI 发起的 Mod 下载共用):写进下载日志 + 更新左下角圆环指示器。
        title 用作圆环 tooltip/详情里的标识;status 为状态消息(可为空)。这样点圆环 → 下载详情也能看到。"""
        status = redact_text(status, self.settings)
        if status:
            self.status_bubble.report(f"{title} · {status}", False)
            self._dl_log.append(redact_text(status, self.settings))
        self._dl_progress = (done, total)
        self.dl_indicator.set_progress(done, total)
        if done < total:
            self.dl_indicator.set_completed(False)
        if status and "失败" in status:
            self.dl_indicator.setToolTip(t('{v0}失败,点击查看详情').format(v0=(title)))
        elif status and ("完成" in status or "已就绪" in status.lower()):
            self.dl_indicator.setToolTip(t('{v0}完成,点击查看详情').format(v0=(title)))
        else:
            self.dl_indicator.setToolTip(t('正在下载{v0},点击查看详情').format(v0=(title)))
        self.dl_indicator.show()

    def report_download_done(self, title: str, ok: bool, msg: str):
        """通用下载结束入口:写日志 + 满环 + 收起(2s)。"""
        msg = redact_text(msg, self.settings)
        self.status_bubble.report(f"{title} · {msg}", not ok)
        self._dl_log.append(msg)
        self._dl_progress = (1, 1)
        self.dl_indicator.set_progress(1, 1)
        self.dl_indicator.set_completed(ok)
        self.dl_indicator.setToolTip(f"{title}" + (t('完成,点击查看详情') if ok else t('失败,点击查看详情')))
        self.dl_indicator.set_failed(not ok)
        if not ok:
            advice = failure_advice(msg)
            self._dl_log.append(advice)
            self.dl_indicator.setToolTip(t('{v0}失败\n{v1}\n点击查看详情').format(v0=(title), v1=(advice)))
        self.dl_indicator.show()

    def model_download_progress(self, status: str, done: int, total: int):
        """本地模型下载进度回调:写进下载日志 + 更新左下角圆环指示器,
        这样点圆环 → 下载详情也能看到模型下载进度(不只是主界面圆环动)。"""
        self.report_download_progress("本地模型", status, done, total)

    def model_download_done(self, ok: bool, msg: str):
        """本地模型下载结束:写日志 + 满环 + 收起(2s)。"""
        self.report_download_done("本地模型", ok, msg)
