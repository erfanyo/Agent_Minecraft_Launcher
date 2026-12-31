import sys
from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from launcher_app.core.task_controllers import DownloadTaskController, VersionManifestController
from launcher_app.ai.assistant import AIChatScene
from launcher_app.ai.chat_view import ChatMessageModel, _transcript_properties
from launcher_app.ui.download_indicator import DownloadIndicatorScene
from launcher_app.resources.fetch_versions import fetch_version_manifest
import launcher_app.core.i18n as i18n
from launcher_app.core.i18n import t
from launcher_app.instances.instance_install_service import InstanceInstallService
from launcher_app.instances.game_launch_service import GameLaunchService
from launcher_app.runtime.game_session_controller import GameSessionController
from launcher_app.instances.instance_catalog_service import InstanceCatalogService
import paths
from settings import load_settings, save_settings
from launcher_app.extensions.skill_manager import SkillManager


from pathlib import Path
from .window_frame import WindowFrame
from .sessions import SessionActions
from .library import LibraryActions
from .tasks import TaskActions
from .panels import WorkspacePanels
from .window_events import WindowEvents
from launcher_app.ui.workspace.workspace_shell import WorkspaceShell


class _StatusBridge(QObject):
    messageChanged = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._text = ""
        self._visible = True

    def showMessage(self, text, timeout=0):
        self._text = str(text)
        self.messageChanged.emit(self._text)

    def clearMessage(self):
        self._text = ""
        self.messageChanged.emit("")

    def isVisible(self):
        return self._visible

    def hide(self):
        self._visible = False

    def setVisible(self, visible):
        self._visible = bool(visible)


class MainWindow(WindowFrame, SessionActions, LibraryActions, TaskActions, WorkspacePanels, WindowEvents, WorkspaceShell):
    def __init__(self, *, bundled_packs_future=None):
        super().__init__()
        self._status_bridge = _StatusBridge(self)
        self.setWindowTitle("Agent Minecraft Launcher")
        self.setMinimumSize(700, 560)
        self.selected_version = None  # 记住当前选中的版本,供"下载"按钮使用
        self.settings = load_settings()  # 启动器配置(用户名/内存/版本隔离)
        self.instance_installer = InstanceInstallService(
            lambda: paths.GAME_DIR,
            lambda: bool(self.settings.get("version_isolation")),
        )
        self.game_launcher = GameLaunchService(
            lambda: paths.GAME_DIR,
            lambda: paths.RUNTIME_DIR,
            lambda: self.settings,
            save_settings,
            self.instance_installer.game_dir_for,
        )
        self.instance_catalog = InstanceCatalogService(
            lambda: paths.GAME_DIR,
            self.instance_installer.game_dir_for,
        )
        # 预留:自定义配色主题(以后 UI 可能出自定义配色方案)。从设置读 ui_custom_colors 应用。
        from launcher_app.ui.ui_style import load_theme_from_settings
        load_theme_from_settings(self.settings)
        from launcher_app.ui.ui_anim import set_animations_enabled
        set_animations_enabled(self.settings.get("ui_animations_enabled", True))
        i18n.set_language(self.settings.get("language", "auto"))  # 界面语言(跟随系统/设置)

        # ---- 语言包(第三方/玩梗语言):加载 内置语言包 + AMCL/languages/*.json + 插件注册的包 ----
        # 语言包 = 用 {"原文": "替换文本"} 覆盖启动器所有文本;可选,切换后重启生效。
        try:
            import launcher_app.core.i18n as _i18n
            import os as _os
            _n = 0
            # ① 内置产品数据语言包(仓库根 languages/,如机翻生成的 en/fr/es...json)
            _bundle_dir = _os.path.join(Path(__file__).resolve().parents[3], "languages")
            prepared = bundled_packs_future.result() if bundled_packs_future is not None else None
            _n += _i18n.load_packs_from_dir(_bundle_dir, prepared=prepared)
            # ② 用户第三方语言包(AMCL/languages/)
            _user_dir = paths.data_dir("languages")
            _n += _i18n.load_packs_from_dir(_user_dir)
            _lang = self.settings.get("language", "auto")
            # Resolve auto again after packs load, so English systems also use
            # the bundled English overlay rather than only the legacy table.
            _i18n.set_language(_lang)
            QGuiApplication.instance().setLayoutDirection(
                Qt.LayoutDirection.RightToLeft if _i18n.is_rtl() else Qt.LayoutDirection.LeftToRight)
            print(f"[语言包] 内置+用户共加载 {_n} 个(内置:{_bundle_dir}, 用户:{_user_dir});当前语言 {_i18n.get_language()}")
        except Exception as e:
            print(f"[语言包] 加载异常:{type(e).__name__}: {e}")

        # ---- 插件系统:启动时静态装载插件(plugins/*.py),登记工具/页面/设置/技能 ----
        # 被禁用的插件(settings["plugins_disabled"])跳过;默认关闭的插件需显式启用。
        # 提前到这里装载(先于 设置中心/技能管理器 创建),让插件登记内容立即可见。
        try:
            import launcher_app.extensions.plugin_manager as plugin_manager
            _loaded = plugin_manager.load_all(self.settings, include_builtin=True)
            from launcher_app.features.registry import FEATURE_IDS
            print(f"[本体] 注册 {len(FEATURE_IDS)} 项功能")
            print(f"[插件] 装载 {len([k for k, v in _loaded.items() if v])} 个插件")
        except Exception as e:
            print(f"[插件] 装载异常:{type(e).__name__}: {e}")

        # ---- 无边框自定义标题栏(名称位置按平台,见 frameless_titlebar.py) ----
        self.setWindowTitle("AMCL")   # 任务栏/系统标题
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        if sys.platform.startswith('linux'):
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._running_instances = set()
        self._server_running_task = None
        self._ai_focus_mode = False
        # 边缘缩放手柄(Linux 无边框窗口专用;Windows 走 WM_NCHITTEST,手柄不影响)
        self._qml_resize_handles = True
        if sys.platform != "win32":
            self._setup_resize_handles()
        # 菜单栏已取消(2026-08-25):「文件/查看/设置/AI/联机/帮助」全部移除。
        # - 导入整合包 → 下载新资源 → 实例 →「导入整合包」按钮
        # - 检查更新 / 引导教程(重播) → 放到 设置 → 系统
        # - 打开游戏目录 / 清空实例 / 刷新版本列表 意义不大,不再放外层入口
        # 相关方法(load_versions/import_modpack/open_game_dir/clear_instances/open_update_dialog)仍保留可调用。

        # ---- 工作区页面共用一个 Quick 场景;旧设置/AI 焦点/插件页仍走 QWidget 回退 ----
        from launcher_app.ui.workspace.scene_tabs import ShellPageHost
        self.workspace_shell = self
        shell = self
        shell.attach_title("AMCL", self)
        self.title_bar = shell.title_bar

        # ---- Tab「我的实例」:仿 PCL2 首页(左 1/3 登录+当前选择+启动按钮,右 2/3 实例/更新日志/动态) ----
        from launcher_app.ui.version_home_qml import VersionHomeScene, version_home_properties
        home_page = shell.create_page("VersionHome.qml", version_home_properties(), name="versionHome")
        tab_a = VersionHomeScene(self, home_page, shell)
        self.home_panel = tab_a                     # 保留引用,便于刷新登录显示等
        self.instance_list = tab_a.instance_list    # 版本列表(兼容旧引用:右键/视图/双击)
        self.launch_btn = tab_a.launch_btn          # 启动游戏大按钮
        tab_a.launch_requested.connect(self.launch_selected_instance)
        tab_a.launch_confirmed.connect(self._confirm_extra_launch)
        tab_a.instance_action_confirmed.connect(self._confirm_pending_instance_action)
        tab_a.server_force_stop_confirmed.connect(self._confirm_pending_server_force_stop)
        tab_a.command_setup_confirmed.connect(self._confirm_pending_command_setup)
        tab_a.instance_rename_confirmed.connect(self._confirm_pending_instance_rename)
        tab_a.cloud_link_confirmed.connect(self._confirm_cloud_link_import)
        tab_a.pack_import_text_confirmed.connect(self._confirm_pack_import_text)
        tab_a.pack_import_choice_chosen.connect(self._confirm_pack_import_choice)
        tab_a.server_prompt_text_confirmed.connect(self._confirm_server_runtime_text)
        tab_a.server_prompt_choice_chosen.connect(self._confirm_server_runtime_choice)
        tab_a.import_review_confirmed.connect(self._confirm_import_review)
        tab_a.smart_source_choice_chosen.connect(self._confirm_smart_import_source)
        tab_a.system_confirm_decided.connect(self._confirm_system_confirm)
        tab_a.system_choice_chosen.connect(self._confirm_system_choice)
        tab_a.refresh_requested.connect(self.refresh_instances)
        tab_a.open_instance_manager_requested.connect(self._home_open_instance_manager)
        tab_a.open_settings_requested.connect(self.open_settings)
        tab_a.login_changed.connect(self._on_login_changed)
        tab_a.one_click_config_requested.connect(self._one_click_config_kind)
        tab_a.import_modpack_requested.connect(self.import_modpack)
        tab_a.import_cloud_requested.connect(self._request_cloud_link_import)
        tab_a.open_resources_requested.connect(self._open_resource_page)
        tab_a.tutorial_requested.connect(self.open_tutorial)
        tab_a.instance_details_requested.connect(self._open_details_for_current)
        tab_a.smart_import_requested.connect(self._smart_import_path)

        # ---- 「下载新资源」综合入口 ----
        from launcher_app.ui.resource_center import ResourceCenterScene
        resource_page = shell.create_page(
            "ResourceCenter.qml", {"entries": [], "active": -1}, name="resources")
        self.resource_center = ResourceCenterScene(
            self, resource_page, shell, auto_load_versions=False)
        self.resource_center.set_ui_mode(self.settings.get("ui_mode", "beginner"))
        self.download_tab = self.resource_center.download_tab
        self.resource_center.set_hooks(
            instance_dir=self.game_dir_for,
            on_download=self._resource_download,
            on_start_instance=self.start_instance_download,
            on_import_modpack=self.import_modpack,
            on_modpack_download=self._resource_download_modpack)

        # Quick 列表直接报告右键目标和拖入目录，不再依赖隐藏控件的事件。
        tab_a.library_view.menu_requested.connect(self._show_instance_menu)
        tab_a.library_view.command_requested.connect(self._on_instance_menu_command)
        from launcher_app.resources.folder_instance_import import start_import
        self.instance_list.folders_dropped.connect(lambda folders: start_import(self, folders))

        # ---- 主选项卡(我的实例 / 共用详情 / 下载新资源) ----
        self.main_tabs = ShellPageHost(self)
        self.main_tabs.setObjectName("workspacePages")
        self.main_tabs.add_scene_page(tab_a, "versionHome", t("MY_INSTANCES"))
        self._my_inst_tab_idx = 0   # 「我的实例」= 主标签第 0 页(拖入文件 → 当作整合包安装)
        # 客户端与服务端详情共用一个顶层标签页。
        from launcher_app.ui.instance_manager import InstanceManagerScene
        instance_page = shell.create_page(
            "InstanceDetails.qml", {"entries": [], "active": -1}, name="instanceDetails")
        self.instance_details = InstanceManagerScene(self, instance_page, shell)
        self.instance_details.setObjectName("instance_details")
        tab_a.instance_selected.connect(self._on_instance_selected)
        from launcher_app.servers.server_details import ServerDetailsScene
        server_page = shell.create_page(
            "ServerDetails.qml", {"entries": [], "active": -1}, name="serverDetails")
        self.server_details = ServerDetailsScene(self, server_page, shell)
        self.server_details.setObjectName("server_details")
        tab_a.server_center.selection_changed.connect(self._on_server_selected)
        tab_a.server_center.running_changed.connect(lambda _running: self._scan_running_servers())
        from launcher_app.ui.quick_center import PageHandle
        details_page = shell.create_page("DetailsEmpty.qml", {}, name="detailsEmpty")
        self.details_placeholder = PageHandle(details_page, self)
        self.detail_pages = (self.instance_details, self.server_details, self.details_placeholder)
        self.main_tabs.add_scene_page(self.instance_details, "instanceDetails", t("INSTANCE_DETAILS"))
        self.main_tabs.add_scene_page(self.resource_center, "resources", t("RESOURCES"))
        from launcher_app.ui.online_center import OnlineCenterScene
        online_page = shell.create_page(
            "OnlineCenter.qml", {"entries": [], "active": -1}, name="online")
        self.online_center = OnlineCenterScene(self, online_page, shell)
        self.online_center.setObjectName("online_center")
        self.main_tabs.add_scene_page(self.online_center, "online", t("联机"))
        self.main_tabs.add_scene_page(self.server_details, "serverDetails", t("服务端详情"))
        self.main_tabs.add_scene_page(self.details_placeholder, "detailsEmpty", "")
        # 设置页嵌入同一个共享 Quick 场景；壁纸预览使用共享 shell 作为目标 surface。
        from settings.center import SettingsCenterScene
        settings_item = shell.create_page("SettingsCenter.qml", {
            "entries": [], "active": -1,
            "hint": t("设置自动保存；插件启停需重启后生效"),
        }, name="settings")
        self.settings_center = SettingsCenterScene(
            self, settings_item, shell, settings=self.settings)
        self.settings_center.applied.connect(self._on_settings_applied)
        self.settings_center.visual_changed.connect(self._on_visual_settings_changed)
        self.settings_center.runtime_changed.connect(self._on_runtime_settings_changed)
        self.settings_page = self.settings_center
        self.settings_surface = shell
        self.main_tabs.add_scene_page(self.settings_center, "settings", "", nav=False)

        # ---- 插件注册的主标签页(与下载新资源平级) ----
        try:
            import launcher_app.extensions.plugin_manager as plugin_manager
            from launcher_app.extensions.qml_page import QmlPage, LegacyWidgetPage
            from PySide6.QtCore import QObject
            for _label, _build in plugin_manager.MAIN_TABS:
                try:
                    descriptor = getattr(_build, "__self__", None)
                    if isinstance(descriptor, LegacyWidgetPage):
                        # 老第三方 QWidget 插件独立窗口补丁：QWidget 在独立顶层窗口打开，
                        # 共享 QML 场景里放一个按钮占位页负责唤起它。
                        from PySide6.QtWidgets import QMainWindow
                        widget = descriptor.build_fn()
                        win = QMainWindow(self)
                        win.setWindowTitle(_label)
                        win.setCentralWidget(widget)
                        win.resize(800, 600)
                        name = f"plugin:{_label}"
                        item = shell.create_inline_page(
                            'import QtQuick\nimport QtQuick.Controls.Basic\n'
                            'Button { objectName: "legacyOpen"; text: "在独立窗口打开" }',
                            name=name)
                        btn = item.findChild(QObject, "legacyOpen")
                        if btn is not None:
                            btn.clicked.connect(lambda w=win: (w.show(), w.raise_()))
                        self.main_tabs.add_inline_page(item, name, _label)
                        continue
                    if not isinstance(descriptor, QmlPage):
                        # 2.0 只接受 QML 页面；外部插件的 QWidget 工厂已包装为独立窗口。
                        continue
                    name = f"plugin:{_label}"
                    item = shell.create_inline_page(descriptor.source, name=name)
                    if descriptor.setup:
                        descriptor.setup(item)
                    self.main_tabs.add_inline_page(item, name, _label)
                except Exception:
                    pass
        except Exception:
            pass
        self.main_tabs.currentChanged.connect(self._on_main_tab_changed)

        # ---- 启动器日志:在 AI 工作区创建后接入任务中心 ----
        self._log_feedback_setup()

        # ---- 共享 QML shell 自己绘制背景/壁纸;MainWindow 只保留顶层窗口外壳 ----
        from launcher_app.ai.ai_focus_mode import AIFocusSidebarScene, _sidebar_properties
        ai_sidebar_page = shell.create_page(
            "AiSidebar.qml", _sidebar_properties(), name="aiSidebar")
        self.ai_focus_sidebar = AIFocusSidebarScene(self, ai_sidebar_page, shell, self)
        self.ai_focus_sidebar.installEventFilter(self)
        from launcher_app.ui.wallpaper_preview import WallpaperPreview
        self.wallpaper_preview = WallpaperPreview(self)
        self.settings_center.wallpaper_preview.connect(self.wallpaper_preview.preview)
        self.main_tabs.add_scene_page(self.ai_focus_sidebar, "aiSidebar", "", nav=False)
        self._settings_open = False
        self._position_resize_handles()
        self._background = self
        self.apply_background()

        from launcher_app.ui.keyboard_nav import install_global_nav
        self._input_navigation = install_global_nav(self)

        self.main_tabs.attach_navigation(self.title_bar, self)

        # 技能状态属于 AI 内嵌管理页的初始数据，必须先于 AI 页面创建。
        self.skill_mgr = SkillManager(self, self.settings)

        # ---- AI 助手/任务/日志:放在共享 WorkspaceShell 的侧栏里 ----
        ai_messages = ChatMessageModel()
        ai_page = shell.create_side_page(
            "AiTranscript.qml", _transcript_properties(ai_messages, False), name="ai")
        self.ai_dock = AIChatScene(self, ai_page, ai_messages, self.settings)
        self.ai_dock.attach_shell(shell)
        self.ai_dock.archive_changed.connect(self.ai_focus_sidebar.refresh_sessions)
        self.ai_dock.conversation_changed.connect(self.ai_focus_sidebar.refresh_sessions)
        self.log_view = self.ai_dock._container.create_log_page()
        def log_pin(pos):
            selected = self.log_view.property("selectedText")
            return {"id": "game-log", "name": "游戏日志选段" if selected else "最近游戏日志",
                    "kind": "log", "content": selected.replace("\u2029", "\n") if selected
                    else self.log_view.property("text")[-4000:]}
        self.log_view.ai_pin_provider = log_pin
        self.ai_dock.installEventFilter(self)
        self.ai_dock.visibilityChanged.connect(self._on_ai_visibility)
        self.ai_dock.topLevelChanged.connect(lambda _floating: QTimer.singleShot(0, self._update_window_shape))
        self.ai_dock.visibilityChanged.connect(lambda _visible: QTimer.singleShot(0, self._update_window_shape))
        self.ai_dock.hide()


        # 游戏日志已挪进实例详情,不再有独立 dock(AI 助手单独在右侧作标签页)

        # ---- 技能管理器已在 AI 页面前创建，这里同步其他入口的初始状态 ----
        self.home_panel.set_smart_import_enabled(
            self.skill_mgr.is_enabled('smart_import'))

        # 游戏进程相关的运行时状态
        self.game_process = None
        self._launch_task = None
        self.game_sessions = GameSessionController(self)
        self.game_sessions.line_received.connect(self._on_game_log_line)
        self.game_sessions.exited.connect(self._on_game_process_exited)
        self.game_sessions.background_exited.connect(self._scan_running_games)
        from launcher_app.runtime.running_games import RunningGames
        self.running_games = RunningGames()
        self._running_scan_task = None
        self._running_scan_timer = QTimer(self)
        self._running_scan_timer.setInterval(2500)
        self._running_scan_timer.timeout.connect(self._scan_running_games)
        self._running_scan_timer.start()
        QTimer.singleShot(0, self._scan_running_games)
        self.download_tasks = DownloadTaskController(self)
        self.download_tasks.status.connect(self._on_download_status)
        self.download_tasks.progress.connect(self._on_download_progress)
        self.download_tasks.completed.connect(self._on_download_done)
        self.download_tasks.cancelled.connect(self._on_download_cancelled)
        self.version_manifest = VersionManifestController(fetch_version_manifest, self)
        self.version_manifest.loaded.connect(self._apply_version_manifest)
        self.version_manifest.failed.connect(self._on_version_manifest_failed)
        self._manifest_retry_delay_ms = 3000
        self._manifest_retry_timer = QTimer(self)
        self._manifest_retry_timer.setSingleShot(True)
        self._manifest_retry_timer.timeout.connect(self.load_versions)

        # 应用视图模式(图标/列表,来自设置)
        self.set_view_mode(self.instance_list,
                           self.settings.get("view_icons_instances", False), "instances")

        self.refresh_instances()
        self.statusBar().showMessage("就绪")

        # 监听 versions/ 目录文件变动 → 实例列表自动刷新(如外部新增/删除实例文件夹)
        self._setup_instance_watcher()

        # 状态球作为内容区子控件，Wayland 下也能正常定位和拖动。
        self._dl_log = []                      # 本次下载的状态消息流
        self._dl_progress = (0, 1)
        # 下载球 = 悬浮球:置顶、可拖动,默认在内容区右下角(AI 子窗口左侧、主窗口侧外部)
        self.dl_indicator = DownloadIndicatorScene(self.workspace_shell, self)
        from launcher_app.ui.task_center import TaskCenter
        self.task_center = TaskCenter(self.dl_indicator, self, tabs=self.ai_dock._container.tasks,
                                      show_details=self.open_task_window)
        from launcher_app.ui.import_recovery import ImportRecoveryController
        self._import_recovery = ImportRecoveryController(self, self.task_center)
        self._ensure_dl_overlay()
        self.ai_dock.attach_task_center(self.task_center)
        self.ai_dock._dock_header.mode_button.clicked.connect(self._queue_ai_mode_change)
        self.ai_dock.tabs.currentChanged.connect(self._sync_ai_mode_entry)
        self.ai_dock.topLevelChanged.connect(self._sync_ai_mode_entry)
        self._sync_ai_mode_entry()
        self.dl_indicator.clicked.connect(self._open_status_ball)
        from launcher_app.ui.status_bubble import StatusBubbleScene
        self.status_bubble = StatusBubbleScene(self.dl_indicator, self.workspace_shell)
        self.online_center.disconnected.connect(lambda message: self.status_bubble.report(message, True))
        self.task_center.notice.connect(self.status_bubble.report)
        self.dl_indicator.shown.connect(self._place_download_ball)
        self.dl_indicator.show()
        self.dl_indicator.raise_()

        # 拖放:把文件(整合包)拖进窗口 → 覆盖层提示"松手尝试安装" → 松手导入
        self.setAcceptDrops(True)
        self._build_drop_overlay()

        # 运行中的实例指示:已在标题栏显示"已有 x 个运行中的实例"(悬停看具体是哪个)
        # (self._running_instances / _running_label 已在创建标题栏时初始化)
        self._update_running_label()

        # 状态栏隐藏:信息走启动器日志 / 下载球 / 提示条;自绘状态栏留待后续
        self.statusBar().hide()
        self._recompute_wallpaper()   # Dock geometry is now available.

        # 启动阶段结束标记。详情页已改为「用户点开才显示」的覆盖层,不再需要在
        # 这里挡住自动挂载;保留该标记供外部/测试判断窗口是否已完成初始化。
        self._ui_ready = True
        # 窗口大小/位置:放在最后恢复,确保其它控件已建好、不会在显示过程中被挤压
        self._restore_window_geometry()
        if self.settings.get("ai_focus_mode"):
            QTimer.singleShot(0, self, self._restore_ai_mode_on_startup)
        QTimer.singleShot(0, self._place_download_ball)

    def statusBar(self):
        return self._status_bridge

    def menuWidget(self):
        return None

    def centralWidget(self):
        return None

    # ---- 设置 ----
