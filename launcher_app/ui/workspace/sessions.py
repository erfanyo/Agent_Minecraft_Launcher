from launcher_app.ui.confirmation import modal_question
from launcher_app.ui.ui_notifications import task_warning, action_question
import os
from launcher_app.core.log_privacy import redact_text
from PySide6.QtCore import Qt, QTimer
from launcher_app.ui.dialog_buttons import StandardButton
from launcher_app.core.background_tasks import BackgroundTask
from launcher_app.resources.fetch_versions import fetch_version_detail
from launcher_app.core.i18n import t
from launcher_app.instances.instance_metadata import HORIZON_EDITION
import paths
from settings import load_settings


class SessionActions:
    def _scan_running_servers(self):
        if self._server_running_task is not None and self._server_running_task.is_running:
            return
        from launcher_app.servers.server_packs import list_servers
        from launcher_app.servers.server_host_client import managed_status
        game_root = paths.GAME_DIR
        def scan(task):
            from launcher_app.core.task_context import checkpoint
            running = []
            seen = set()
            for server in list_servers(game_root):
                checkpoint()
                state = managed_status(server['path'])
                if state and state.get('running') and state.get('pid') not in seen:
                    seen.add(state.get('pid'))
                    running.append((server['name'], state.get('pid')))
            return running
        task = BackgroundTask(scan, self)
        self._server_running_task = task
        task.succeeded.connect(self._apply_running_servers)
        task.start()

    def _apply_running_servers(self, running):
        status = self.title_bar.rootObject()
        text = t("尚未启动服务端")
        hint = t("显示由 AMCL 托管的运行中服务端")
        if running:
            text = ("已启动服务端:" + running[0][0] if len(running) == 1
                    else f"已启动服务端:{len(running)}个")
            hint = t("运行中的服务端:\n") + "\n".join(
                f"{name} · PID {pid}" for name, pid in running)
        status.setProperty("serverText", text)
        status.setProperty("serverHint", hint)
        status.setProperty("serverActive", bool(running))
        self._sync_combined_status(status)

    def _scan_running_games(self):
        self._update_running_label()
        self._scan_running_servers()
        if self._running_scan_task is not None and self._running_scan_task.is_running:
            return
        from launcher_app.instances.instances import scan_instances, detect_running_clients
        directories = {row['id']: self.game_dir_for(row['id']) for row in scan_instances()}
        task = BackgroundTask(lambda current: detect_running_clients(directories), self)
        self._running_scan_task = task
        task.succeeded.connect(self._apply_running_games)
        task.start()

    def _apply_running_games(self, clients):
        self.running_games.set_detected(clients)
        self._update_running_label()

    def _update_running_label(self):
        """刷新顶部的"已有 x 个运行中的实例"(悬停显示具体实例)"""
        live = self.running_games.live(self.game_sessions.running_processes)
        self._running_instances = set(live.values()) - {''}
        n = len(live)
        text = t("尚未启动游戏")
        hint = t("启动实例后这里会显示运行中的游戏")
        if n:
            text = f"已启动实例:{n}个" if n > 1 else "已启动实例：" + next(iter(live.values()))
            hint = t("运行中的实例:\n") + "\n".join(
                f"{name}（PID {pid}）" for pid, name in live.items())
        status = self.title_bar.rootObject()
        status.setProperty("gameText", text)
        status.setProperty("gameText", text)
        status.setProperty("gameHint", hint)
        status.setProperty("gameActive", bool(n))
        self._sync_combined_status(status)

    def _sync_combined_status(self, status):
        """合并顶部「游戏 / 服务端」为一个「尚未启动实例」标签，悬停详情分别显示各自状态。"""
        game_on = bool(status.property("gameActive"))
        server_on = bool(status.property("serverActive"))
        game_text = str(status.property("gameText") or t("尚未启动游戏"))
        server_text = str(status.property("serverText") or t("尚未启动服务端"))
        game_hint = str(status.property("gameHint") or "")
        server_hint = str(status.property("serverHint") or "")
        if game_on and server_on:
            text = t("游戏与服务端运行中")
        elif game_on:
            text = game_text
        elif server_on:
            text = server_text
        else:
            text = t("尚未启动实例")
        game_line = (game_hint or game_text) if game_on else t("尚未启动游戏")
        server_line = (server_hint or server_text) if server_on else t("尚未启动服务端")
        status.setProperty("combinedText", text)
        status.setProperty("combinedHint", f"{game_line}\n{server_line}")
        status.setProperty("combinedActive", game_on or server_on)

    def game_dir_for(self, version_id: str) -> str:
        """PCL2 风格:versions/<版本ID>/ 就是该版本的实例(游戏目录)。
        版本隔离关闭时所有版本共用一个目录。"""
        return self.instance_installer.game_dir_for(version_id)

    def load_version_data(self, v: dict) -> dict:
        """取版本的完整数据:本地的(Mod 版本)从磁盘读并解析继承链,
        原版从 Mojang 清单拉取。"""
        return self.game_launcher.load_version_data(v)

    def load_versions(self):
        """后台拉取版本清单，主窗口先显示并保持可操作。"""
        self.statusBar().showMessage("正在获取版本列表...")
        self.version_manifest.refresh()

    def _on_version_manifest_failed(self, error: str):
        """离线启动后持续低频重试，网络恢复时自动补上版本列表。"""
        delay = self._manifest_retry_delay_ms
        self.statusBar().showMessage(
            f"暂时无法联网，恢复网络后会自动刷新版本列表（{delay // 1000} 秒后重试）")
        if not self._manifest_retry_timer.isActive():
            self._manifest_retry_timer.start(delay)
        self._manifest_retry_delay_ms = min(delay * 2, 30000)

    def _apply_version_manifest(self, manifest: dict):
        """只在 GUI 线程更新版本相关控件。"""
        if not isinstance(manifest, dict) or not manifest.get("latest"):
            self.statusBar().showMessage("版本列表格式无效")
            return

        self._manifest_retry_timer.stop()
        self._manifest_retry_delay_ms = 3000

        self.resource_center.set_latest_versions(manifest['latest']['release'],
                                                 manifest['latest']['snapshot'])
        self.resource_center.set_version_manifest(manifest)
        guide = getattr(self, '_guide_driver', None)
        if guide is not None:
            QTimer.singleShot(0, guide.refresh_current_target)

        self.statusBar().showMessage(f"加载完成(最新正式版 {manifest['latest']['release']})")

    def on_select_version(self, current, _previous):
        """选中某个版本时,拉取并显示它的详细信息(分组节点没有数据,忽略)"""
        if current is None:
            return
        v = current.data(0, Qt.ItemDataRole.UserRole)
        if v is None:
            return
        self.selected_version = v  # 记住,供"开始下载实例"按钮使用
        self.statusBar().showMessage(f"选中: {v['id']} ({v['type']})")

    def install_selected(self):
        """安装当前选中版本(等价于向导里选"原版 + 无加载器")"""
        v = self.selected_version
        if v is None or v.get("local"):
            self.statusBar().showMessage("请先选中一个原版版本")
            return
        self.statusBar().showMessage(f"正在获取 {v['id']} 的安装信息...")
        try:
            d = fetch_version_detail(v["url"])
        except Exception as e:
            self.statusBar().showMessage(f"获取版本信息失败: {e}")
            return
        if self._install_detail(d):
            self.statusBar().showMessage(f"安装完成:{d['id']} 所有文件已就绪 ✅")

    def install_version(self, version_id: str, status_cb=None, progress_cb=None,
                        repository_only: bool = False) -> bool:
        """兼容旧调用；安装业务由 InstanceInstallService 处理。"""
        return self.instance_installer.install_version(
            version_id,
            status_cb or self.statusBar().showMessage,
            progress_cb or self._set_progress,
            repository_only,
        )

    def _install_detail(self, d: dict, status_cb=None, progress_cb=None,
                        repository_only: bool = False) -> bool:
        """兼容旧调用；安装已获取的版本详情。"""
        return self.instance_installer.install_detail(
            d,
            status_cb or self.statusBar().showMessage,
            progress_cb or self._set_progress,
            repository_only,
        )

    def _start_launch_button_animation(self):
        """Keep launch progress visible inside the primary button."""
        from launcher_app.ui.ui_anim import is_animations_enabled
        if not hasattr(self, '_launch_button_timer'):
            self._launch_button_timer = QTimer(self)
            self._launch_button_timer.setInterval(180)
            self._launch_button_timer.timeout.connect(self._advance_launch_button_animation)
        self._launch_button_generation = getattr(self, '_launch_button_generation', 0) + 1
        self._launch_button_frame = 0
        self.launch_btn.setText(t('启动中…'))
        self.ai_focus_sidebar.set_launch_state("starting")
        if is_animations_enabled():
            self._launch_button_timer.start()

    def _advance_launch_button_animation(self):
        self._launch_button_frame = (self._launch_button_frame + 1) % 4
        if self.home_panel.tabs.currentIndex() != self.home_panel._server_tab_index:
            self.launch_btn.setText(t('启动中') + '·' * self._launch_button_frame)

    def _stop_launch_button_animation(self):
        self._launch_button_generation = getattr(self, '_launch_button_generation', 0) + 1
        timer = getattr(self, '_launch_button_timer', None)
        if timer is not None:
            timer.stop()
        if self.home_panel.tabs.currentIndex() != self.home_panel._server_tab_index:
            self.home_panel._update_client_launch_target(self.home_panel.current_instance())
        self.ai_focus_sidebar.set_launch_state("idle")

    def _show_launch_button_success(self):
        timer = getattr(self, '_launch_button_timer', None)
        if timer is not None:
            timer.stop()
        self._launch_button_generation = getattr(self, '_launch_button_generation', 0) + 1
        generation = self._launch_button_generation
        if self.home_panel.tabs.currentIndex() != self.home_panel._server_tab_index:
            self.launch_btn.setText(t('✓ 启动成功'))
        self.ai_focus_sidebar.set_launch_state("success")
        QTimer.singleShot(1800, lambda: self._stop_launch_button_animation()
                          if self._launch_button_generation == generation else None)

    def _ask_inline_launch_confirm(self, v):
        """共享首页：已有实例运行时，在启动按钮上方展开内联确认。"""
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is None:
            return False
        try:
            root.setProperty("launchConfirmPrompt", t(
                '已有游戏正在运行，是否继续启动「{v0}」？\n多开会增加内存占用，同一实例共用存档时请勿同时进入同一个世界。').format(v0=(v['id'])))
            root.setProperty("launchConfirmPending", True)
        except Exception:
            return False
        return True

    def _confirm_extra_launch(self):
        self.launch_selected(_confirmed_extra=True)

    def launch_selected(self, _processes_checked=False, _confirmed_extra=False):
        """启动当前选中版本:准备 Java → 拼命令 → 拉起进程 → 日志实时显示"""
        v = self.selected_version
        if v is None:
            self.statusBar().showMessage("请先在列表里选中一个版本")
            return
        preparation = getattr(self, '_launch_preparation', None)
        if ((self._launch_task is not None and self._launch_task.is_running)
                or (preparation is not None and preparation.busy) or self.download_tasks.is_running):
            self.statusBar().showMessage("正在准备或安装，等这一小步完成再启动吧")
            return

        if not _processes_checked:
            from launcher_app.instances.instances import scan_instances, detect_running_clients
            directories = {row['id']: self.game_dir_for(row['id']) for row in scan_instances()}
            task = BackgroundTask(lambda current: detect_running_clients(directories), self)
            self._launch_task = task
            self.launch_btn.setEnabled(False)
            self.statusBar().showMessage('正在检测已启动的游戏…')

            def detected(clients):
                self._launch_task = None
                self.launch_btn.setEnabled(True)
                self._apply_running_games(clients)
                self.selected_version = v
                self.launch_selected(_processes_checked=True, _confirmed_extra=_confirmed_extra)

            task.succeeded.connect(detected)
            task.failed.connect(self._on_launch_prepare_failed)
            task.start()
            return

        self._update_running_label()
        if v.get('edition') == HORIZON_EDITION and v['id'] in self._running_instances:
            self.statusBar().showMessage(t('该 Horizon 实例已在运行。'))
            return
        if self._running_instances and not _confirmed_extra:
            if self._ask_inline_launch_confirm(v):
                return
            if action_question(self, t('启动另一个实例'),
                    t('已有游戏正在运行，是否继续启动「{v0}」？\n多开会增加内存占用，同一实例共用存档时请勿同时进入同一个世界。').format(v0=(v['id'])),
                    StandardButton.Yes | StandardButton.No,
                    StandardButton.Yes) != StandardButton.Yes:
                return

        self.statusBar().showMessage(f"正在获取 {v['id']} 的启动信息...")

        from launcher_app.instances.launch_preparation import LaunchRequest
        from launcher_app.runtime.launch_preparation_controller import LaunchPreparationController
        controller = getattr(self, '_launch_preparation', None)
        if controller is None:
            controller = LaunchPreparationController(lambda: paths.GAME_DIR, self)
            controller.status.connect(self._on_download_status)
            controller.progress.connect(self._on_download_progress)
            controller.failed.connect(self._on_launch_prepare_failed)
            controller.cancelled.connect(self._on_download_cancelled)
            controller.prepared.connect(self._start_prepared_game)
            self._launch_preparation = controller
        request = LaunchRequest.capture(v, load_settings(), paths.GAME_DIR, paths.RUNTIME_DIR)
        task = controller.create_task(request)
        self._launch_task = task
        self.launch_btn.setEnabled(False)
        self._start_launch_button_animation()
        self._dl_log = []
        self._dl_progress = (0, 1)
        self.dl_indicator.set_progress(0, 1)
        self.dl_indicator.setToolTip(t('正在准备启动，点击查看详情'))
        if hasattr(self, 'task_center'):
            self._ensure_dl_overlay(create_download=True, task_title='启动准备')
            self.task_center.begin_task('启动准备', task_id='download', cancel=self._cancel_current_task)
        self.dl_indicator.show()
        task.start()

    def _on_launch_prepare_failed(self, error):
        if hasattr(self, 'task_center'):
            self.task_center.finish_task('download', 'failed', redact_text(error, self.settings))
        self._stop_launch_button_animation()
        self.ai_focus_sidebar.set_launch_state("failed")
        self.launch_btn.setEnabled(True)
        self.dl_indicator.set_failed(True)
        self.dl_indicator.setToolTip(t('启动准备失败，点击查看状态与日志'))
        task_warning(self, t('启动准备没完成'), redact_text(error, self.settings))

    def _start_prepared_game(self, plan, v):
        # 准备阶段可能刷新了正版令牌；下次启动须读取刚保存的凭证。
        self.settings = load_settings()
        if v.get('edition') != HORIZON_EDITION and self._memory_actions().offer(plan, v, self._start_game_after_memory):
            return
        self._start_game_after_memory(plan, v)

    def _local_ai_process(self):
        return getattr(getattr(self.ai_dock, '_local_engine', None), 'proc', None)

    def _memory_actions(self):
        controller = getattr(self, '_memory_launch_controller', None)
        if controller is None:
            from settings import update_setting
            from launcher_app.ui.memory_launch_card import MemoryLaunchController, MemoryLaunchPorts
            controller = MemoryLaunchController(self, MemoryLaunchPorts(
                read_settings=load_settings, write_setting=update_setting,
                current_process=lambda: self.game_process, local_ai_process=self._local_ai_process,
                stop_local_ai=self.ai_dock.stop_local_engine,
                history_dir=lambda instance: os.path.join(paths.GAME_DIR, 'versions', instance)))
            self._memory_launch_controller = controller
        return controller

    def _start_game_after_memory(self, plan, v, exit_after=False):
        self._start_launch_button_animation()
        d = plan.detail
        game_dir = plan.game_dir
        java_exe = plan.java_exe
        cmd = plan.command

        # 3) 展开日志面板,显示要执行的命令(方便你理解"启动"到底是什么)
        # 3) 清空并写入要执行的命令到游戏日志(在「实例详情 → 游戏日志」里看)
        self.log_view.clearLog()
        self.log_view.appendLog(redact_text("> " + " ".join(cmd), self.settings))
        # 首次运行提示:还没生成过完整游戏目录(saves/配置)时告诉用户
        if plan.first_run:
            self.statusBar().showMessage(
                f"首次运行 {d['id']}:将生成完整游戏目录(存档/配置在 {game_dir})")
        else:
            self.statusBar().showMessage("游戏启动中...")
        self.launch_btn.setEnabled(False)

        self._game_integrations().before_launch(self.settings)

        try:
            launched = self._game_runtime().start(plan, v, paths.GAME_DIR, independent=exit_after)
            self.game_process = launched.process
        except Exception as e:
            self._stop_launch_button_animation()
            self.ai_focus_sidebar.set_launch_state("failed")
            self.statusBar().showMessage(f"启动失败: {e}")
            self.dl_indicator.set_failed(True)
            self.dl_indicator.setToolTip(t('启动失败，点击查看状态与日志'))
            if hasattr(self, 'task_center'):
                self.task_center.finish_task('download', 'failed', redact_text(str(e), self.settings))
            self.launch_btn.setEnabled(True)
            return

        self._show_launch_button_success()
        self.launch_btn.setEnabled(True)
        self.dl_indicator.set_completed(True)
        self.dl_indicator.setToolTip(t('游戏已启动，点击查看状态与日志'))
        if hasattr(self, 'task_center'):
            self.task_center.finish_task('download', message='游戏已启动')

        self._game_runtime().record_started(self.settings)
        self._running_instances.add(launched.runtime_id)
        self._update_running_label()
        from copy import deepcopy
        integration_options = {'use_bridge': False} if v.get('edition') == HORIZON_EDITION else {}
        self._game_integrations().started(
            self.game_process, launched.instance_id, deepcopy(self.settings), launched.game_root, self.ai_context(),
            **integration_options)

        if exit_after:
            self._memory_actions().exit_when_ready(self.game_process)

    def _on_game_log_line(self, line: str):
        line = redact_text(line, self.settings)
        self.log_view.appendLog(line)
        self._game_integrations().log(line)

    def _on_game_process_exited(self, code: int):
        self._stop_launch_button_animation()
        self.launch_btn.setEnabled(True)
        self.statusBar().showMessage(f"游戏进程已退出(退出码 {code})")
        current = self._game_runtime().current
        inst_id = current.instance_id if current is not None else None
        if inst_id:
            self._running_instances.discard(inst_id)
        self._update_running_label()
        self._scan_running_games()
        self._game_integrations().stopped(code, next(iter(self.game_sessions.running_processes), None))
        if code not in (0, None):
            self.dl_indicator.set_failed(True)
            self.dl_indicator.setToolTip(t('游戏异常退出（{v0}），点击查看日志').format(v0=(code)))
            self._auto_debug(code)
        elif self._detect_log_crash():
            self.dl_indicator.set_failed(True)
            self.dl_indicator.setToolTip(t('发现崩溃报告，点击查看日志'))
            self._auto_debug(0)

    def _game_runtime(self):
        runtime = getattr(self, '_runtime_game', None)
        if runtime is None:
            from settings import update_setting
            from launcher_app.runtime.game_runtime import GameRuntime
            runtime = GameRuntime(self.game_sessions, self.running_games,
                                  lambda instance: update_setting('last_played_instance', instance))
            self._runtime_game = runtime
        return runtime

    def _game_integrations(self):
        integration = getattr(self, '_game_integration', None)
        if integration is None:
            from launcher_app.ai.game_integration import GameIntegration, GameIntegrationPorts
            integration = GameIntegration(GameIntegrationPorts(
                stop_local_engine=self.ai_dock.stop_local_engine,
                game_running=self.ai_dock.set_game_running, game_stopped=self.ai_dock.set_game_stopped,
                skill_started=self.skill_mgr.on_game_start, skill_stopped=self.skill_mgr.on_game_stop,
                skill_log=self.skill_mgr.on_game_log,
                show_status=lambda text: self.statusBar().showMessage(text)))
            self._game_integration = integration
        return integration

    def _start_in_game_ai(self, instance_id: str):
        from copy import deepcopy
        self._game_integrations().start_bridge(instance_id, deepcopy(self.settings), paths.GAME_DIR, self.ai_context())

    def _stop_in_game_ai(self):
        integration = getattr(self, '_game_integration', None)
        if integration is not None:
            integration.stop_bridge()

    def _toggle_log(self, checked: bool):
        """打开共用详情标签，并切到当前实例的游戏日志。"""
        if hasattr(self, "instance_details") and self.instance_details.shell is not None:
            inst = self.home_panel.current_instance()
            if inst is None:
                return
            self._show_instance_details(inst)
            self.instance_details.shell.switch_by_label("游戏日志")

    # ---- 自动 debug:游戏异常退出时收集日志,让 AI 分析 ----
    def _detect_log_crash(self) -> bool:
        """很多崩溃(如 F3+C 调试崩溃、Mod 崩溃)退出码是 0,但留下了崩溃报告或日志特征。
        这里只判断"本次运行是否发生崩溃",不弹窗。"""
        return self._game_runtime().has_crash()

    def _auto_debug(self, code: int):
        """游戏异常退出(退出码非 0 或检测到本次崩溃):自动抓最新日志 + 崩溃报告,问用户是否让 AI 分析"""
        runtime = self._game_runtime()
        if runtime.current is None:
            return
        msg = runtime.crash_report(code)
        preview = msg[:400] + ("…" if len(msg) > 400 else "")
        def analyze():
            self.ai_dock.ask(f"我的游戏异常退出了(退出码 {code}),帮我分析原因和解决办法:\n{msg}")
        prompt = t('{v0}\n\n要让 AI 助手分析原因并给出解决办法吗?').format(v0=(preview))
        show_inline = getattr(self, "_prompt_system_confirm", None)
        if callable(show_inline) and show_inline(prompt, analyze, confirm_label=t('让 AI 分析')):
            return
        if modal_question(
                self, t('游戏异常退出'),
                prompt, StandardButton.Yes | StandardButton.No, StandardButton.Yes) == StandardButton.Yes:
            analyze()

    def create_instance(self, version: str, loader_key, modrinth_loader,
                        shader: bool, optimize: bool,
                        loader_version: str | None = None,
                        shader_version: str | None = None,
                        optimize_versions: dict | None = None,
                        fabric_api_version: str | None = None,
                        status_cb=None, progress_cb=None):
        """兼容窗口和插件旧调用；实际流程由安装服务执行。"""
        return self.instance_installer.create_instance(
            version, loader_key, modrinth_loader, shader, optimize,
            loader_version=loader_version,
            shader_version=shader_version,
            optimize_versions=optimize_versions,
            fabric_api_version=fabric_api_version,
            status_cb=status_cb or self.statusBar().showMessage,
            progress_cb=progress_cb or self._set_progress,
        )

    def _install_mod(self, slug: str, game_version: str, loader: str,
                     mods_dir: str, kind: str, version_number: str | None = None,
                     status_cb=None, progress_cb=None):
        """兼容旧调用；下载一个可选 Mod。"""
        return self.instance_installer.install_mod(
            slug, game_version, loader, mods_dir, kind, version_number,
            status_cb or self.statusBar().showMessage, progress_cb,
        )

    # ---- 下载 Mod 选项卡 ----
