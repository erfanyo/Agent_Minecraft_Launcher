# -*- coding: utf-8 -*-
"""
AI 助手:停靠在主窗口右侧的对话栏(类似 VS Code 的 AI 侧栏)。

- 接 OpenAI 兼容接口:DeepSeek(默认)/ Ollama 本地 / 自定义
- 对话在后台线程跑,回复经信号回到主线程,不卡界面
- 主窗口通过 ai_context() 提供上下文(选中的实例、启动器设置等)作为系统提示
"""
from launcher_app.core.i18n import t
import base64
import json
import mimetypes
import os
import subprocess
import tempfile
import threading
import time
from typing import Any, Callable, cast

import requests
from PySide6.QtCore import QEvent, QObject, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QCursor, QDesktopServices, QImage
from PySide6.QtGui import QGuiApplication

from launcher_app.ai.ai_actions import (ALWAYS_CONFIRM_ACTIONS, PERMISSIONS, PermissionDenied, permission_instructions,
                        require_launcher_write, require_workspace_write)
from launcher_app.ai.agent_tools import TOOL_FUNCS
from launcher_app.ai.assistant_ui import (
    ScreenshotPicker,
    _ChatInput,
    estimate_tokens,
    model_supports_vision,
    assistant_text_dialog,
)
from launcher_app.ai.chat_view import ChatEntry, ChatScene, coerce_entries
from launcher_app.ai.model_profiles import model_context_window, model_input_modalities
from launcher_app.ui.ui_style import muted_color, success_color, warning_color
from launcher_app.ui.ui_notifications import inline_notice
from settings import save_settings
from launcher_app.ai.assistant_defaults import _CLOUD_PROVIDERS, _LOCAL_MODES

# Public compatibility exports; headless callers use the owning modules.
from launcher_app.ai.tool_catalog import (
    CLOUD_MAX_TOKENS, CLOUD_MAX_TOOLS, CONFIRM_TOOLS, GENERAL_TOOLS, MOD_READONLY_TOOLS, RESOURCE_STRONG_KEYWORDS, TOOLS, TOOL_GROUPS, TOOL_GROUP_KEYWORDS, TOOL_GROUP_LABELS, WRITE_TOOLS, _merge_plugin_tools, _resource_mode, _tool, available_tools, groups_for_text, mcp_tools_schemas, mount_tools_for, tools_for_text
)
from launcher_app.ai.tool_executor import (
    build_executor
)
from launcher_app.ai.response_router import (
    _cloud_available_settings, _cloud_chat, _cloud_settings_headless, _friendly_cloud_error, _human_wrap_result, _local_model_downloaded, _synthesize_tool_reply, chat_completion, chat_with_tools, route_answer
)
from launcher_app.ai.assistant_defaults import (
    LOCAL_MODEL_ID, LOCAL_PROVIDER, STRATEGY_CYCLE, STRATEGY_LABELS
)
from launcher_app.runtime.process_metrics import (
    _CPU_HOT_C, _MEM_LOW_MB, _PRIORITY_BELOW_NORMAL, _PRIORITY_IDLE, _PRIORITY_NORMAL, _cpu_temperature, _process_cpu_percent, _set_process_priority_class, _system_available_memory_mb
)
# 本地推理(§8.1 拍板模型):接入路由后才启用,懒加载



class _Signals(QObject):
    run_finished = Signal()
    reply = Signal(str)
    error = Signal(str)
    no_tool = Signal()
    self_test = Signal(bool)
    tool_called = Signal(str, dict, str)   # 工具调用过程展示(从 worker 线程 emit,主线程渲染)
    user_ask = Signal(str, list, object, object)   # (问题, 选项, 结果列表引用, 事件) 主线程显示卡片
    user_ask_cancel = Signal()
    action_confirm = Signal(str, str, object, object)  # (工具名, 预览文本, 结果列表, 事件) 主线程确认
    local_dl_start = Signal()              # 需要开始下载本地模型 → 主线程开下载(带进度弹窗)
    local_dl_phase = Signal(str)           # 本地 AI 组件下载阶段说明(跨线程)
    local_dl_progress = Signal(int, int)   # 本地模型下载进度(done, total)(跨线程)
    local_dl_done = Signal(str)            # 本地模型下载完成/失败的消息(跨线程)
    local_status = Signal(str)             # 本地模型状态文字(未下载/下载中/已就绪/推理中)(跨线程)
    # ---- t13 修复:worker 线程禁止直接碰 Qt 部件,一律走队列信号回主线程 ----
    system_msg = Signal(str)               # worker → 主线程:追加一条系统消息(_append_system)
    ring_update = Signal()                 # worker → 主线程:刷新上下文占用环(_update_ctx_ring)
    dl_progress = Signal(str, str, int, int)   # worker → 主线程:(title, status, done, total) 下载进度
    dl_done = Signal(str, bool, str)           # worker → 主线程:(title, ok, msg) 下载结束
    local_idle = Signal()                      # worker → 主线程:本地推理结束(用于「用完即卸」闲置卸载)


# 本地模型类型(下拉:标签, 值)——只留「内置」;Ollama/LM Studio 已移到 _CLOUD_PROVIDERS(OpenAI 兼容 API)


class _ScenePins:
    """No-op pin overlay for chat controllers hosted in a shared Quick scene."""

    def __init__(self):
        self.records = []

    def setVisible(self, visible):
        pass

    def cancel(self):
        pass

    def message(self):
        return ""


class _SceneButton(QObject):
    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._visible = True

    def setVisible(self, visible):
        self._visible = bool(visible)

    def isVisible(self):
        return self._visible


class _SceneSnap:
    def follow(self):
        pass


class _SceneDockHeader(QObject):
    """Compatibility facade for the floating dock header in the shared scene."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.mode_button = _SceneButton(self)
        self.tasks_button = _SceneButton(self)
        self.archive_button = _SceneButton(self)
        self.chat_button = _SceneButton(self)
        self.controls = _SceneButton(self)
        self.snap = _SceneSnap()

    def refresh_theme(self, *_args):
        pass

    def update_floating_state(self, floating):
        pass

    def height(self):
        return 0


def _bind_ai_chat(controller, host, settings, history, input, *, floating_host: bool):
    """Initialize shared AI chat state and signals after history/input exist."""
    controller.main = host
    controller.settings = settings
    controller.history = history
    controller.input = input
    controller._floating = getattr(controller, "_floating", False)
    controller._features = getattr(controller, "_features", 0)
    controller._allowed_areas = getattr(controller, "_allowed_areas", Qt.DockWidgetArea.AllDockWidgetAreas)
    controller._widget = getattr(controller, "_widget", None)
    controller._docked_width = getattr(controller, "_docked_width", 360)

    controller.signals = _Signals()
    controller.signals.run_finished.connect(controller._on_run_finished, Qt.QueuedConnection)
    controller.signals.reply.connect(controller._on_reply)
    controller.signals.error.connect(controller._on_error)
    controller.signals.no_tool.connect(controller._on_no_tool)
    controller.signals.self_test.connect(controller._on_self_test)
    # 工具调用过程展示:worker 线程只 emit 信号,渲染回到主线程(跨线程操作 UI 会崩)
    controller.signals.tool_called.connect(controller._show_tool)
    # ask_user 交互:worker 线程请求 → 主线程显示输入框上方卡片 → 结果回传
    controller.signals.user_ask.connect(controller._on_user_ask_ui)
    controller.signals.user_ask_cancel.connect(controller._cancel_user_ask)
    controller.signals.action_confirm.connect(controller._on_action_confirm_ui)
    # 本地模型下载(跨线程发信号,主线程更新进度弹窗,避免跨线程碰 UI)
    controller.signals.local_dl_start.connect(controller._start_local_download)
    controller.signals.local_dl_phase.connect(controller._on_local_dl_phase)
    controller.signals.local_dl_progress.connect(controller._on_local_dl_progress)
    controller.signals.local_dl_done.connect(controller._on_local_dl_done)
    controller.signals.local_status.connect(controller._on_local_status)
    # t13 修复:worker 线程的系统消息/上下文环更新也走队列信号(跨线程直接碰 UI 会原生崩溃)
    controller.signals.system_msg.connect(controller._append_system)
    controller.signals.ring_update.connect(controller._update_ctx_ring)
    # 下载进度/结束:worker 线程报告 → 主线程写到主窗口下载日志 + 左下角圆环(详情可点开看)
    controller.signals.dl_progress.connect(controller._on_dl_progress)
    controller.signals.dl_done.connect(controller._on_dl_done)
    # 用完即卸:本地推理结束 → 主线程安排闲置卸载(§5)
    controller.signals.local_idle.connect(controller._schedule_idle_unload)

    history.form.linkChosen.connect(controller._on_anchor)
    history.form.quoteRequested.connect(controller._quote_selected_conversation)
    input.setPlaceholderText(t('问 AI 任何问题…(Enter 发送, Shift+Enter 换行;Ctrl+V 可粘贴图片)'))
    input.returnPressed.connect(controller.send)
    input.sendClicked.connect(controller.send)
    input.stopClicked.connect(controller._stop_agent_run)
    input.testClicked.connect(controller.self_test_tools)   # 🛠 已移进输入框,挨着发送
    input.imageClicked.connect(controller._pick_images)
    input.imagePasted.connect(controller._add_image_data)
    input.recentClicked.connect(controller._pick_recent_screenshots)
    # 导航集中在双层标头；正文工具区只保留运行状态和目标实例提示。
    controller.top_form = history.tools
    transcript = history.form
    transcript.openRecords.connect(controller._show_action_history)
    transcript.undoSetting.connect(controller._undo_last_setting)
    controller._preference_items = {}
    def add_option(group, label, key, description):
        controller._preference_items.setdefault(group, []).append(dict(key=key, label=t(label) + "\n" + t(description)))
    add_option(
        "response_style", "普通用户语言", "plain", "重点说明结果、影响和下一步。")
    add_option(
        "response_style", "技术详情", "technical", "附带日志证据、版本、路径和处理细节。")
    add_option(
        "confirmation_mode", "每项都确认", "per_action", "每次操作前都由你确认。")
    add_option(
        "confirmation_mode", "备份后连续处理", "backup_continue",
        "先备份再连续处理；恢复旧状态、换实例或改变世界时仍会询问。")
    add_option(
        "permission", "只读", "readonly", "AI 只能查看,不能改任何文件。")
    add_option(
        "permission", "日常可写", "launcher_write", "安装 Mod、改游戏和启动器设置(推荐)。")
    add_option(
        "permission", "工作区可写", "workspace_write", "还允许生成插件、修改启动器源码;仅在让 AI 改 AMCL 本身时开启。")
    input.form.optionChosen.connect(controller._choose_input_option)
    input.preferencesClicked.connect(controller._show_input_preferences)

    # 模型 + 思考程度入口(发送键左边,参考 Codex):选模型 + 调思考/模拟悟程度
    input.form.configureEffort.connect(controller._configure_effort_levels)
    input.modelEffortClicked.connect(controller._show_model_effort)
    input.modelSettingsClicked.connect(controller.open_settings)

    controller.pending_images = []
    input.form.removeImage.connect(controller._remove_image)
    input.questionSubmitted.connect(controller._finish_user_ask)
    input.questionCanceled.connect(controller._cancel_user_ask)
    input.applySkin.connect(controller._apply_skin_drawing)
    controller._pending_user_ask = None

    controller.tabs = history.rootObject()
    controller._focus_mode = False
    if floating_host:
        from launcher_app.ai.ai_context_pins import ContextPins
        controller.context_pins = ContextPins(controller, history)
    else:
        try:
            from launcher_app.ai.ai_context_pins import SceneContextPins
            controller.context_pins = SceneContextPins(controller, controller.main, controller.main)
        except Exception:
            controller.context_pins = _ScenePins()
    controller._skin_editor = None
    controller.archive_form = controller.tabs.findChild(QObject, "archive")
    controller.archive_form.saveRequested.connect(controller._archive_current)
    controller.archive_form.restoreRequested.connect(controller._restore_selected)
    controller.archive_form.deleteRequested.connect(controller._delete_selected)
    from launcher_app.extensions.skill_manager import SkillPanelController
    controller.skills_form = controller.tabs.findChild(QObject, "skillsMcp")
    controller.skill_panel = SkillPanelController(host.skill_mgr, controller.skills_form, controller)
    controller.skill_panel.changed.connect(controller._sync_skill_manager)
    controller.skills_form.dismiss.connect(lambda: controller.tabs.setCurrentIndex(0))
    from launcher_app.ai.quick_settings import ConnectionForm
    controller.connection_form = controller.tabs.findChild(QObject, "aiConnection")
    controller.connection_controller = ConnectionForm(controller, controller.settings, controller.connection_form)
    controller.connection_controller.changed.connect(controller._save_connection_settings)
    controller.connection_form.dismiss.connect(lambda: controller.tabs.setCurrentIndex(0))
    controller.screenshot_form = controller.tabs.findChild(QObject, "recentScreenshots")
    controller.screenshot_picker = ScreenshotPicker(controller.screenshot_form, controller)
    controller.screenshot_picker.picked.connect(controller._add_recent_screenshots)
    controller.screenshot_picker.dismissed.connect(controller._close_recent_screenshots)
    controller.tabs.currentChanged.connect(controller._on_tab_changed)

    controller._tool_id = 0              # 工具调用编号
    controller._entries = []             # 展示流(ChatEntry);渲染交给 chat_view
    controller._tool_expand_levels = {}  # 工具折叠级别:0摘要 / 1参数+结果摘要 / 2完整结果
    controller._expanded_ai = set()      # 已展开的长 AI 回答(按 _entries 中的索引)
    controller._chat_messages = []       # 真正的对话历史(喂给 LLM 的消息,不含 system)
    controller._session_instance_id = ''  # 会话首次提问时的目标实例，供左侧归档分组
    controller._session_dirty = False
    controller._local_engine = None      # 本地推理引擎(懒加载单例,见 _get_local_engine)
    controller._local_downloading = False   # 本地模型下载中标志
    controller._local_preloading = False    # 本地模型预热中标志(§8.2 冷启动预加载)
    controller._local_dlg = None            # 下载进度弹窗
    # ---- 性能策略(§5)状态:量化提示 / 主动避让 / 用完即卸 / 温控意识 ----
    controller._inferring = False           # 本地推理进行中(CPU 采样/闲置卸载据此判断)
    controller._game_running = False        # 是否有游戏进程在跑(主动避让:降推理优先级/暂停)
    controller._game_proc = None            # 运行中的游戏进程(用于判断存活)
    controller._cpu_sample = {}             # 量化提示:CPU 采样状态 {cpu, t}
    controller._idle_timer = None           # 用完即卸:闲置卸载 QTimer
    controller._hot_warned_at = 0.0         # 温控意识:上次高温提醒时间(避免刷屏)
    controller._infer_monitor_stop = threading.Event()   # CPU 采样监控线程停止标志
    controller._append_system("AI 助手就绪。选中实例后提问,我会带上实例上下文;"
                        "我还能调用工具(列实例/搜 Mod/读日志等),写操作需要\"工作区可写\"权限。")
    controller.update_vision_ui()        # 按模型是否支持多模态显示/隐藏图片按钮
    controller.update_local_status()     # 本地模型状态(未下载/已就绪)
    # §8.2 冷启动预加载:若默认就是内置本地模型,开机空闲期就预热 server
    QTimer.singleShot(2000, controller.maybe_preload_local)
    # §5 性能策略:CPU 采样监控线程(量化提示);daemon,不阻塞退出。见 shutdown() 置停。
    threading.Thread(target=controller._infer_monitor_loop, daemon=True).start()


class AIChatController:
    """Plain-Python mixin holding AI chat logic and host/floating behavior."""

    def isFloating(self):
        return self._floating

    def setFloating(self, floating):
        floating = bool(floating)
        if floating == self._floating:
            return
        visible = self.isVisible()
        geometry = self.geometry()
        global_pos = self.mapToGlobal(self.rect().topLeft())
        if floating:
            self._docked_width = max(self.minimumWidth(), self.width())
        self._floating = floating
        if floating:
            flags = Qt.WindowType.Tool
            if not self._is_wayland():
                flags |= Qt.WindowType.FramelessWindowHint
            self.setParent(self.main, flags)
            self.move(global_pos)
            self.resize(geometry.size())
        else:
            self.setParent(self.main, Qt.WindowType.Widget)
            splitter = getattr(self.main, '_assistant_splitter', None)
            if splitter is not None and splitter.indexOf(self) < 0:
                splitter.addWidget(self)
        self.setVisible(visible)
        if not floating:
            self.set_docked_width(self._docked_width)
        self.topLevelChanged.emit(floating)

    def features(self):
        value = self._features
        return getattr(value, "value", value)

    def setFeatures(self, features):
        self._features = int(getattr(features, "value", features))

    def setAllowedAreas(self, areas):
        self._allowed_areas = areas

    def set_docked_width(self, width):
        self._docked_width = max(self.minimumWidth(), int(width))
        if self._floating:
            return
        splitter = getattr(self.main, '_assistant_splitter', None)
        if splitter is not None and splitter.indexOf(self) >= 0:
            sizes = splitter.sizes()
            total = max(sum(sizes), self._docked_width + 400)
            splitter.setSizes([max(0, total - self._docked_width), self._docked_width])
        else:
            self.resize(self._docked_width, self.height())

    def setWidget(self, widget):
        if self._widget is widget:
            return
        if self._widget is not None:
            self.body_layout.removeWidget(self._widget)
        self._widget = widget
        if widget is not None:
            self.body_layout.addWidget(widget, 1)

    def widget(self):
        return self._widget

    def showEvent(self, event):
        super().showEvent(event)
        self.visibilityChanged.emit(True)

    def hideEvent(self, event):
        super().hideEvent(event)
        self.visibilityChanged.emit(False)

    def open_task_status(self):
        self.task_center.restore_pages()
        self.tabs.setCurrentIndex(2)

    def attach_task_center(self, center):
        self.task_center = center
        self._dock_header.tasks_button.clicked.connect(self.open_task_status)
        self._dock_header.tasks_button.setVisible(True)

    def _on_floating_changed(self, floating):
        if floating:
            self.clearMask()  # A docked viewport can be smaller than its floating window.
            # Also cover Probe/legacy hosts constructed without AIChatDock.__init__.
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        surface = getattr(self, "_container", None)
        if surface is not None and floating:
            # One Quick scene now owns the chat, tabs and resize handles. There
            # are no sibling native surfaces requiring WA_AlwaysStackOnTop;
            # toggling it across reparenting can lose the OpenGL frame.
            QTimer.singleShot(0, surface, surface.update)
        if self._dock_header is not None:
            self._dock_header.update_floating_state(floating)
            self._dock_header._system_move_active = False
            self._dock_header._drag_offset = None
        # Wayland keeps system decorations; Windows/X11 use the custom header.
        wayland = self._is_wayland()
        movable = 2
        raw_features = self.features()
        features = getattr(raw_features, "value", raw_features)
        wanted = features & ~movable if floating and not wayland else features | movable
        if wanted != features:
            self.setFeatures(type(raw_features)(wanted) if hasattr(raw_features, "value") else wanted)
        if wayland:
            QTimer.singleShot(0, self, self._sync_wayland_titlebar)
        self._sync_resize_frame()
        QTimer.singleShot(0, self, self._sync_resize_frame)
        # Linux window managers can publish the floating position one turn later.
        sync_wallpaper = getattr(self, "_sync_wallpaper_view", None)
        if sync_wallpaper is not None:
            QTimer.singleShot(0, self, sync_wallpaper)

    @staticmethod
    def _is_wayland():
        return QGuiApplication.platformName().startswith("wayland")

    def _sync_wayland_titlebar(self):
        header = getattr(self, "_dock_header", None)
        if self._is_wayland() and header is not None:
            header.setToolTip(t('拖动上方系统标题栏可移动 AI 浮窗')
                              if self.isFloating() else "")

    def _sync_resize_frame(self):
        frame = getattr(self, "_resize_frame", None)
        if frame is not None:
            frame.sync()

    def _sync_wallpaper_view(self):
        """按与本窗口中央区的相对位置,更新本 dock 显示的壁纸片段(共享模式)。
        效果:AI dock 的壁纸是主窗壁纸的「局部放大/平移」,横向连续;浮动后左右移动
        会切换到对应位置的片段。"""
        main = self.main
        scaled = getattr(main, "_wallpaper_scaled", None)
        c = getattr(self, "_container", None)
        if c is None:
            return
        if not hasattr(c, "mapToGlobal"):
            return
        if scaled is None:
            c.clear()
            return
        ox = getattr(main, "_wallpaper_ox", 0)
        oy = getattr(main, "_wallpaper_oy", 0)
        mask = getattr(main, "_wallpaper_mask", 0.6)
        central = (getattr(main, 'ai_focus_sidebar', None)
                   if getattr(main, '_ai_focus_mode', False)
                   else getattr(main, '_background', None))
        if central is not None and not hasattr(central, "mapToGlobal"):
            central = getattr(main, "_background", None)
        if central is None:
            return
        dg = c.mapToGlobal(c.rect().topLeft())
        cg = central.mapToGlobal(central.rect().topLeft())
        dx = dg.x() - cg.x()
        dy = dg.y() - cg.y()
        # One frame now covers both the 58px tab bar and the conversation.
        c.set_shared_view(scaled, ox + dx, oy + dy, mask)

    def moveEvent(self, e):
        super().moveEvent(e)
        self._sync_wallpaper_view()
        if self.isFloating():
            QTimer.singleShot(0, self, self._sync_wallpaper_view)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        header = getattr(self, "_dock_header", None)
        if getattr(header, "snap", None) is not None:
            header.snap.resized_by_user()
        self._sync_resize_frame()
        self._sync_wallpaper_view()

    def set_focus_mode(self, enabled: bool):
        """Center the live conversation when the dock fills the main window."""
        self._focus_mode = bool(enabled)
        self.history.form.setProperty("focusMode", self._focus_mode)
        if self._focus_mode:
            self._focus_show_history = False
        self.top_form.setProperty("focusMode", self._focus_mode)
        if self._focus_mode:
            self.context_pins.cancel()
        self.context_pins.setVisible(not self._focus_mode and self.tabs.currentIndex() == 0)
        self._update_focus_empty_state()
        self.tabs.setProperty("focusedLayout", self._focus_mode)
        if self._scene_nav is not None:
            # AI mode owns the window arrangement; do not let a header drag
            # pull the conversation out while the focus workspace is active.
            self._scene_nav.setProperty("focusMode", self._focus_mode)
            self._scene_nav.setProperty("dockDragEnabled", not self._focus_mode)

    def update_focus_target(self, inst):
        name = (inst or {}).get('name') or (inst or {}).get('id')
        self.top_form.setProperty("targetText",
            t('当前目标实例：{v0}  ·  {v1} {v2}').format(v0=(name), v1=((inst or {}).get("base", "")), v2=((inst or {}).get("loader", ""))) if name else
            t('当前目标实例：未选择  ·  发送安装或修复任务前请选择实例'))

    def _update_focus_empty_state(self):
        if not hasattr(self, 'history'):
            return
        has_user_message = any(entry.kind in ('user', 'amcl') for entry in self._entries)
        empty = (self._focus_mode and not has_user_message
                 and not getattr(self, '_focus_show_history', False))
        self.history.form.setProperty("showWelcome", empty)

    def _quote_selected_conversation(self):
        selected = self.history.form.property("selection").replace('\u2029', '\n').strip()
        if not selected:
            inline_notice(self, t('引用对话'), t('先在对话中选中想引用的文字。'))
            return
        annotation, accepted = assistant_text_dialog(
            self, t('引用对话'), t('给这段会话添加注释：'))
        if not accepted:
            return
        excerpt = selected[:2000]
        if len(selected) > 2000:
            excerpt += '\n…（引用已截断）'
        quote = '\n'.join('> ' + line for line in excerpt.splitlines())
        note = annotation.strip()
        addition = quote + (f'\n注释：{note}' if note else '')
        current = self.input.text().strip()
        self.input.setText((current + '\n\n' if current else '') + addition + '\n')
        self.input.setFocus()

    def _model_vision_support(self):
        """Explicit per-model modalities first, then the legacy name heuristic."""
        modalities = model_input_modalities(self.settings)
        if modalities is not None:
            return "image" in modalities
        return model_supports_vision(self.settings.get("ai_provider"),
                                     self.settings.get("ai_model"))

    def update_vision_ui(self):
        """按所选模型是否支持看图(多模态)显示/隐藏图片相关按钮。

        优先依据模型名判定(见 model_supports_vision);无法判定的本地/自定义模型
        才回退到用户手动的 ai_multimodal 开关。设置对话框保存后也会调用。"""
        vis = self._model_vision_support()
        if vis is None:
            on = bool(self.settings.get("ai_multimodal", False))
        else:
            on = vis
        self.input.set_vision_enabled(on)
        # 未选择模型 → 隐藏发送/自测按钮,占位提示去设置里选
        has_model = bool((self.settings.get("ai_model") or "").strip()) \
            or bool((self.settings.get("ai_local_model") or "").strip())
        self.input.set_has_model(has_model)
        # 模型不支持图片时,清掉还没发送的图片(按钮已隐藏,防止残留)
        if not on and self.pending_images:
            self.pending_images = []
            self._rebuild_thumb_row()
            self._append_system("当前模型不支持图片输入,已清除待发送的图片。")
        self._update_model_badge(vis)

    # ---- AI 策略(顶部按钮直接切换三档) ----
    def _current_strategy(self) -> str:
        s = self.settings.get("ai_strategy", "local_first") or "local_first"
        return s if s in STRATEGY_CYCLE else "local_first"

    def _set_strategy(self, key: str):
        """切换到某档策略:写 settings 并立即生效(由「模型」面板策略单选触发)。"""
        if key not in STRATEGY_CYCLE:
            return
        self.settings["ai_strategy"] = key
        if getattr(self, "main", None) is not None:
            self.main.settings["ai_strategy"] = key
        try:
            save_settings(self.settings)
        except Exception:
            pass
        self._refresh_model_effort()
        self._append_system(f"AI 策略已切换为:{STRATEGY_LABELS.get(key, key)}(立即生效)")

    def _open_ai_settings(self):
        """打开主窗口的设置对话框(AI 助手页)。"""
        try:
            if getattr(self, "main", None) is not None and hasattr(self.main, "open_settings"):
                self.main.open_settings()
        except Exception:
            pass

    def _update_model_badge(self, vis):
        """顶部策略按钮已删除;此方法保留兼容(策略/模型信息现在在「模型」面板里)。"""
        return

    def _vision_on(self) -> bool:
        vis = self._model_vision_support()
        return bool(self.settings.get("ai_multimodal", False)) if vis is None else vis

    # ---- 「偏好」气泡面板:回答方式 / 操作确认 / 文件权限 ----
    def _sync_preference_popover(self):
        """把当前设置值回填到偏好面板的选中卡片(打开前/外部改设置后同步)。"""
        self._preference_sections = [
            dict(key=key, label=t(label), current=self.settings.get("ai_" + key, default),
                 items=self._preference_items[key])
            for key, label, default in (("response_style", "回答方式", "plain"),
                                        ("confirmation_mode", "操作确认", "per_action"),
                                        ("permission", "文件权限", "launcher_write"))]

    def _show_input_preferences(self):
        self._sync_preference_popover()
        self.input.form.showChoices(self._preference_sections, "", False)

    def _choose_input_option(self, group, key):
        if group in self._preference_items:
            self._on_preference_selected(group, key)
            self._show_input_preferences()
        else:
            handlers = {"strategy": self._set_strategy, "model": self._on_input_model_changed,
                        "effort": self._on_input_effort_changed}
            handlers[group](key)
            self._show_model_effort()

    # ---- 模型 + 思考程度入口(发送键左边) ----
    def _available_models(self) -> list:
        """当前可选模型列表 [(model_id, label)];内置固定一张,云端用已配服务商/模型。"""
        items = []
        try:
            import launcher_app.ai.model_registry as model_registry
            from launcher_app.ai.local_ai import DEFAULT_MODEL_ID
            ready = model_registry.is_downloaded(DEFAULT_MODEL_ID)
            items.append((f"builtin:{DEFAULT_MODEL_ID}",
                          f"内置本地模型{'' if ready else '（未下载）'}"))
        except Exception:
            pass
        try:
            from launcher_app.ai.model_profiles import api_models
            items.extend(api_models(self.settings))
        except Exception:
            pass
        return items

    def _current_model_id(self) -> str:
        if self._local_enabled():
            try:
                from launcher_app.ai.local_ai import DEFAULT_MODEL_ID
                return f"builtin:{DEFAULT_MODEL_ID}"
            except Exception:
                return "builtin"
        prov = self.settings.get("ai_cloud_provider") or "cloud"
        return f"cloud:{prov}:{self.settings.get('ai_cloud_model') or ''}"

    def _show_model_effort(self):
        self._refresh_model_effort()
        sections = [
            dict(key="model", label=t("模型"), current=self._current_model_id(),
                 items=[dict(key=k, label=v) for k, v in self._available_models()]),
            self._effort_section,
            dict(key="strategy", label=t("AI 策略"), current=self._current_strategy(),
                 items=[dict(key=k, label=STRATEGY_LABELS[k]) for k in STRATEGY_CYCLE]),
        ]
        self.input.form.showChoices(sections, t("配置思考档位") if self._custom_effort else "", True)

    def _refresh_model_effort(self):
        from launcher_app.ai import reasoning
        from launcher_app.ai.assistant_ui import EFFORT_LABELS
        builtin = self._local_enabled()
        if builtin:
            from launcher_app.ai.local_ai import stage_for_effort
            levels = ("none", "medium", "high")
            current = levels[stage_for_effort(self.settings.get("ai_reasoning_effort", "medium")) - 1]
            self._custom_effort = False
        else:
            settings = self._cloud_settings()
            kind, available = reasoning.capability(settings)
            levels, current = ("auto", *available), reasoning.selected(settings)
            self._custom_effort = kind == "custom"
        names = dict(EFFORT_LABELS, auto=t("默认"), on=t("开启"))
        self._effort_section = dict(key="effort", label=t("模拟悟程度") if builtin else t("思考程度"),
                                    current=current, items=[dict(key=k, label=f"{t(names[k])}（{k}）" if k in names else k)
                                                            for k in levels])

    def _save_model_option(self, field, value):
        from settings import update_settings
        from launcher_app.ai.reasoning import model_key
        key = model_key(self._cloud_settings())
        def update(target):
            target.setdefault(field, {})[key] = value
        update_settings(update)
        update(self.settings)
        update(self.main.settings)
        center = getattr(self.main, "settings_center", None)
        if center is not None:
            update(center.settings)

    def _configure_effort_levels(self):
        from launcher_app.ai.reasoning import capability, valid_level
        kind, levels = capability(self._cloud_settings())
        if kind != "custom":
            return
        self.input.form.closeChoices()
        value, ok = assistant_text_dialog(self, t("思考程度"),
            t("填写接口支持的 reasoning_effort 值，以逗号分隔。留空使用接口默认值。"), initial=", ".join(levels))
        if ok:
            levels = value.lower().replace("，", ",").split(",")
            levels = list(dict.fromkeys(token.strip() for token in levels if token.strip()))
            if all(valid_level(token) for token in levels):
                self._save_model_option("ai_custom_effort_levels", levels)
            else:
                inline_notice(self, t("思考程度"), "a–z, 0–9, _, -  (1–32)", kind="warning")
        self._show_model_effort()

    def _on_input_effort_changed(self, effort: str):
        if not self._local_enabled():
            from launcher_app.ai.reasoning import capability
            if effort in ("auto", *capability(self._cloud_settings())[1]):
                self._save_model_option("ai_model_efforts", effort)
            return
        from settings import update_settings
        if effort not in {"none", "minimal", "low", "medium", "high", "xhigh"}:
            return
        update_settings(lambda live: live.__setitem__("ai_reasoning_effort", effort))
        self.settings["ai_reasoning_effort"] = effort
        self.main.settings["ai_reasoning_effort"] = effort
        if getattr(self.main, "settings_center", None) is not None:
            self.main.settings_center.settings["ai_reasoning_effort"] = effort

    def _on_input_model_changed(self, model_id: str):
        """切换模型:builtin=内置本地,cloud:<prov>:<model>=云端。写回设置并刷新 UI。"""
        try:
            if model_id.startswith("builtin:"):
                self.settings["ai_source"] = "local"
                self.settings["ai_strategy"] = "local_first"
                self.settings["ai_local_mode"] = "builtin"
                self.settings["ai_provider"] = "local_builtin"
            elif model_id.startswith("cloud:"):
                _, prov, model = model_id.split(":", 2)
                from launcher_app.ai.model_profiles import activate_api
                activate_api(self.settings, prov, model)
            from settings import save_settings
            self.main.settings.update(self.settings)
            center = getattr(self.main, 'settings_center', None)
            if center is not None:
                center.settings.update(self.settings)
                if hasattr(center, 'model_cards'):
                    center.model_cards._settings.update(self.settings)
            save_settings(self.settings)
            self.apply_settings(self.settings)
            self._refresh_model_effort()
        except Exception:
            pass

    def _on_preference_selected(self, group: str, value):
        """偏好面板任一项被点选:立即生效并保存到设置(三处同步)。"""
        from settings import update_settings
        if group == "response_style":
            if value not in {"plain", "technical"}:
                return
            key = "ai_response_style"
        elif group == "confirmation_mode":
            if value not in {"per_action", "backup_continue"}:
                return
            key = "ai_confirmation_mode"
        elif group == "permission":
            # 提升到「工作区可写」需二次确认 + 免责声明(与旧开关一致)
            if value == "workspace_write" and \
                    self.settings.get("ai_permission", "launcher_write") != "workspace_write":
                if not self._confirm_workspace_write():
                    return
            elif value not in {"readonly", "launcher_write", "workspace_write"}:
                return
            key = "ai_permission"
        else:
            return
        update_settings(lambda live: live.__setitem__(key, value))
        self.settings[key] = value
        self.main.settings[key] = value
        if getattr(self.main, "settings_center", None) is not None:
            self.main.settings_center.settings[key] = value
        if key == "ai_permission":
            self._append_system("文件权限已切换为：" + {
                "readonly": "只读（AI 不能改文件）",
                "launcher_write": "日常可写（AMCL 与 .minecraft）",
                "workspace_write": "工作区可写",
            }[value])

    def _confirm_workspace_write(self) -> bool:
        """给 AI「工作区可写」是提升权限:弹二级确认 + 免责声明,确认后才生效。"""
        plain = self.settings.get("ai_response_style", "plain") == "plain"
        cap = "允许 AI 修改启动器程序？" if plain else "🛡️ 确认给 AI「工作区可写」权限?"
        disc = (("修游戏、装 Mod 和改游戏设置不需要这个权限。\n\n"
                 "开启后，AI 还可以修改启动器功能和插件。只有你打算让 AI 改启动器本身时才建议开启。\n\n"
                 "是否允许？") if plain else
                ("【免责声明】\n一旦开启，AI 就能在启动器程序、设置和游戏目录内创建、修改或删除文件。\n\n"
                 "可能涉及插件、源码和存档；需要稳妥时可切回只读。\n\n确定要开启吗？"))
        _, approved = assistant_text_dialog(self, cap, disc, editable=False, confirm_only=True)
        return approved

    def _refresh_confirmation_mode(self):
        self._sync_preference_popover()

    # ---- 聊天记录·归档 tab ----
    def _on_tab_changed(self, idx: int):
        self.context_pins.setVisible(idx == 0 and not self._focus_mode)
        if idx == 1:
            self._refresh_archive_list()
        elif idx == 3:
            self.skill_panel.refresh()

    def _refresh_archive_list(self):
        import launcher_app.ai.chat_archive as ca
        self._archive_records = list(ca.list_sessions())
        self.archive_form.replaceRecords([{
            "title": str(session.get("title") or ""),
            "createdAt": str(session.get("created_at") or ""),
            "count": int(session.get("count") or 0),
        } for session in self._archive_records])

    def _archive_current(self):
        """把当前对话存成一份会话。"""
        self.save_current_session(show_feedback=True)

    def save_current_session(self, *, show_feedback=False):
        """Save the live conversation with its selected instance for focus mode."""
        import launcher_app.ai.chat_archive as ca
        if not any(entry.kind in ('user', 'amcl') for entry in self._entries):
            if show_feedback:
                inline_notice(self, t('存档'), t('当前没有会话内容可存档。'))
            return False
        r = ca.save_session(self._chat_messages, self._entries,
                            instance_id=self._session_instance_id)
        if r.get("ok"):
            self._session_dirty = False
            self._refresh_archive_list()
            self.archive_changed.emit()
            if show_feedback:
                inline_notice(self, t('存档'), t('✅ 已存档:「{v0}」').format(v0=(r['title'])))
            return True
        else:
            inline_notice(self, t('存档'), t('❌ 存档失败:{v0}').format(v0=(r.get('error'))), kind="warning")
            return False

    def new_session(self):
        """Keep the previous exchange in the archive before clearing the chat."""
        if getattr(self, '_agent_running', False):
            inline_notice(self, t('新会话'), t('请先等待当前 AI 任务结束。'))
            return False
        if self._session_dirty and any(entry.kind in ('user', 'amcl') for entry in self._entries):
            if not self.save_current_session():
                return False
        self._chat_messages.clear()
        self._entries.clear()
        self._session_instance_id = ''
        self._session_dirty = False
        self._focus_show_history = False
        self._tool_expand_levels.clear()
        self._expanded_ai.clear()
        self.input.clear()
        self._render_all()
        self.tabs.setCurrentIndex(0)
        self.input.setFocus()
        self.conversation_changed.emit()
        return True

    def _restore_selected(self, index):
        if 0 <= index < len(self._archive_records):
            self.load_session_path(self._archive_records[index]["path"])

    def load_session_path(self, path):
        if getattr(self, '_agent_running', False):
            inline_notice(self, t('切换会话'), t('请先等待当前 AI 任务结束。'))
            return False
        if self._session_dirty and any(entry.kind in ('user', 'amcl') for entry in self._entries):
            if not self.save_current_session():
                return False
        import launcher_app.ai.chat_archive as ca
        s = ca.load_session(path)
        if not s.get("ok"):
            inline_notice(self, t('恢复'), t('❌ 读取失败:{v0}').format(v0=(s.get('error'))), kind="warning")
            return False
        instance_id = s.get('instance_id') or ''
        source = self.main.instance_list
        if instance_id:
            match = next((source.item(index) for index in range(source.count())
                          if (source.item(index).data(Qt.ItemDataRole.UserRole) or {}).get('id')
                          == instance_id), None)
            if match is not None:
                source.setCurrentItem(match)
            else:
                source.setCurrentRow(-1)
        else:
            source.setCurrentRow(-1)
        self._chat_messages = list(s.get("chat_messages", []))
        self._entries = coerce_entries(s.get("entries", []))
        self._session_instance_id = instance_id
        self._session_dirty = False
        self._focus_show_history = False
        self._tool_expand_levels.clear()
        self._expanded_ai.clear()
        self._render_all()
        self.tabs.setCurrentIndex(0)          # 切回聊天 tab
        self.input.setFocus()
        self._append_system(f"已从归档恢复「{s.get('title','')}」,可继续提问。")
        self.conversation_changed.emit()
        return True

    def _delete_selected(self, index):
        import launcher_app.ai.chat_archive as ca
        if not 0 <= index < len(self._archive_records):
            return
        path = self._archive_records[index]["path"]
        if ca.delete_session(path):
            inline_notice(self, t('删除'), t('已删除该归档会话。'))
            self._refresh_archive_list()
            self.archive_changed.emit()

    # ---- 消息显示(条目化,渲染委托给 chat_view) ----
    def _append_system(self, text: str):
        if getattr(self, '_focus_mode', False):
            self._focus_show_history = True
        self._entries.append(ChatEntry(kind="system", text=text))
        self._render_all()

    def _append_user(self, text: str, *, kind='user'):
        if not any(entry.kind in ('user', 'amcl') for entry in self._entries):
            current = self.main.instance_list.currentItem()
            inst = current.data(Qt.ItemDataRole.UserRole) if current is not None else None
            self._session_instance_id = (inst or {}).get('id', '')
        self._entries.append(ChatEntry(kind=kind, text=text))
        self._session_dirty = True
        self._render_all()
        self.conversation_changed.emit()

    def _append_ai(self, text: str):
        self._entries.append(ChatEntry(kind="ai", text=text))
        self._session_dirty = True
        self._render_all()

    def append_table(self, title: str, columns: list, rows: list):
        """追加一张结构化表格到对话流(工具返回结构化数据时的展示落点)。"""
        self._entries.append(ChatEntry(kind="table", title=title,
                                       columns=list(columns or []),
                                       rows=[list(r) for r in (rows or [])]))
        self._render_all()

    def _ai_summary(self, text: str, width: int = 90) -> str:
        """长 AI 回答的折叠摘要(实现见 chat_view,保留此名以兼容既有调用)。"""
        from launcher_app.ai.chat_view import ai_summary
        return ai_summary(text, width)

    def _is_long_ai(self, text: str) -> bool:
        """答案是否值得折叠(实现见 chat_view,保留此名以兼容既有调用)。"""
        from launcher_app.ai.chat_view import is_long_ai
        return is_long_ai(text)

    def _render_all(self):
        """把展示流交给渲染层重绘(条目/展开状态由本类提供,渲染逻辑在 chat_view)。
        t13 防御:仅主线程调用(worker 走 system_msg/reply/tool_called 等队列信号);
        控件销毁中(关闭窗口竞态)的迟到调用由 ChatView 内部忽略。"""
        self.history.set_entries(
            self._entries,
            tool_level=self._tool_expand_levels.get,
            expanded_ai=self._expanded_ai)
        self._update_focus_empty_state()
        self._update_ctx_ring()

    def _update_ctx_ring(self):
        """按真实对话历史估算已用上下文 tokens,更新发送按钮外圈的占用环(绿→黄→红)。
        t13 防御:仅主线程调用(worker 走 ring_update 信号);部件销毁中(关闭窗口)迟到调用直接忽略。"""
        try:
            inp = getattr(self, "input", None)
            if inp is None:
                return
            used = sum(self._est_message(m) for m in self._chat_messages)
            limit = model_context_window(self.settings)
            inp.set_usage(used, limit)
        except RuntimeError:
            pass   # C++ 对象已销毁(窗口关闭竞态)→ 忽略
        except Exception:
            pass

    def _show_tool(self, name: str, args: dict, result: str):
        """把一次工具调用记入历史。结果太长默认折叠,点 [展开] 看全文。"""
        self._tool_id += 1
        self._entries.append(ChatEntry(kind="tool", tool_id=self._tool_id,
                                       name=name, args=args or {}, result=result))
        self._render_all()

    # ---- 图片输入 ----
    def _pick_images(self):
        """📷 按钮:打开文件选择框,可多选图片"""
        if not self._vision_on():
            return   # 模型不支持多模态:按钮已隐藏,这里只是兜底
        from launcher_app.ui.file_picker import pick_files
        paths_ = pick_files(
            self.main, t('添加图片'), "",
            t('图片 (*.png *.jpg *.jpeg *.webp *.gif *.bmp);;所有文件 (*)'))
        for p in paths_:
            self._add_image_path(p)

    def _pick_recent_screenshots(self):
        """🖼 最近照片:在正文栈内列出 .minecraft 里的游戏截图,选中的添加进输入"""
        if not self._vision_on():
            return   # 模型不支持多模态:按钮已隐藏,这里只是兜底
        import paths as _paths
        self.screenshot_picker.open(_paths.GAME_DIR)
        self.tabs.setCurrentIndex(5)

    def _add_recent_screenshots(self, paths):
        self.tabs.setCurrentIndex(0)
        for path in paths:
            self._add_image_path(path)
        self.input.setFocus()

    def _close_recent_screenshots(self):
        self.tabs.setCurrentIndex(0)
        self.input.setFocus()

    def _add_image_data(self, img: QImage):
        """从剪贴板粘贴的图片:存成临时 png 再走统一添加流程"""
        if img.isNull():
            return
        fd, tmp = tempfile.mkstemp(suffix=".png", prefix="aml_img_")
        os.close(fd)
        if img.save(tmp, "PNG"):
            self._add_image_path(tmp)

    def _add_image_path(self, path: str):
        if not self._vision_on():
            self._append_system("⚠️ 当前模型不支持图片输入(设置 → AI 助手 → 多模态 可开启)")
            return
        if not path or not os.path.isfile(path):
            return
        try:
            size = os.path.getsize(path)
        except OSError:
            return
        if size > 8 * 1024 * 1024:
            self._append_system(f"⚠️ 图片超过 8MB,未添加:{os.path.basename(path)}")
            return
        ext = os.path.splitext(path)[1].lower()
        if ext not in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"):
            self._append_system(f"⚠️ 不支持的图片格式:{ext or '(无扩展名)'},支持 png/jpg/webp/gif/bmp")
            return
        self.pending_images.append({"path": path})
        self._rebuild_thumb_row()
        self._append_system(f"📷 已添加图片:{os.path.basename(path)}(发送时随问题一起发给 AI)")

    def _rebuild_thumb_row(self):
        """重建缩略图列表(每张图 42px 缩略图 + 右上角 × 删除)"""
        self.input.form.setProperty("images", [QUrl.fromLocalFile(item["path"]).toString()
                                              for item in self.pending_images])

    def _remove_image(self, idx: int):
        if 0 <= idx < len(self.pending_images):
            self.pending_images.pop(idx)
            self._rebuild_thumb_row()

    def _on_anchor(self, url: QUrl):
        """点击对话流里的链接:tool:N 展开/收起工具结果;ai:idx 展开/收起长回答;http(s) 用系统浏览器打开"""
        href = url.toString()
        if href.startswith("tool:"):
            try:
                tid = int(href.split(":", 1)[1])
            except ValueError:
                return
            level = self._tool_expand_levels.get(tid, 0)
            self._tool_expand_levels[tid] = 0 if level >= 2 else level + 1
            self._render_all()
        elif href.startswith("ai:"):
            try:
                idx = int(href.split(":", 1)[1])
            except ValueError:
                return
            if idx in self._expanded_ai:
                self._expanded_ai.discard(idx)
            else:
                self._expanded_ai.add(idx)
            self._render_all()
        elif href.startswith(("http://", "https://")):
            QDesktopServices.openUrl(url)

    # ---- 本地推理(§8.1 拍板 xLAM 模型,grammar 约束) ----
    def _local_backend(self) -> str:
        """本地后端类型:builtin(内置)/ ollama / lmstudio。"""
        return (self.settings.get("ai_local_mode", "builtin") or "builtin").strip()

    def _local_enabled(self) -> bool:
        """是否进入『本地路由』:策略用本地(local_first 或 hybrid)且本地后端是内置。
        云端优先(cloud_first)或本地后端是 ollama/lmstudio 时,不走本地 grammar 引擎
        ——ollama/lmstudio 走 OpenAI 兼容路径(chat_with_tools),由云端分支承担。
        (t14 修复:不再看可能过期的 ai_provider,避免『选了本地模型却仍走云端 401』。)"""
        if self._current_strategy() == "cloud_first":
            return False
        return self._local_backend() == "builtin"

    def _cloud_available(self) -> bool:
        """云端/兼容通道是否可用:是否配了可用的接口地址(http 开头),公网云还要求有密钥。
        (t14 修复:
          1) 不再被『当前是内置本地模型』一刀切挡住——本地优先/混合策略下复杂任务要能落到云端;
          2) 公网云(如 DeepSeek)没填密钥 → 视为不可用,给友好提示,而不是让用户撞 401。)"""
        base = (self.settings.get("ai_cloud_base_url")
                or self.settings.get("ai_base_url") or "").strip()
        if not base.startswith(("http://", "https://")):
            return False
        # 本地 OpenAI 兼容服务(127.0.0.1/localhost)无需密钥;公网云端需要密钥,否则发出去就是 401
        h = base.split("://", 1)[-1].split("/", 1)[0].lower()
        # 取主机名(去端口,IPv6 去方括号): localhost:11434 -> localhost ; [::1]:1234 -> ::1
        if h.startswith("["):
            host = h.split("]")[0][1:] if "]" in h else h
        else:
            host = h.split(":")[0]
        if host in ("localhost", "127.0.0.1", "::1") or host.startswith("127.0.0.1"):
            return True
        key = (self.settings.get("ai_cloud_api_key")
               or self.settings.get("ai_api_key") or "").strip()
        return bool(key)

    def _cloud_settings(self) -> dict:
        """云端/兼容通道实际用的那组设置:本地模式下落到云端时用 ai_cloud_*(避免用空 base_url),
        否则用当前生效的 ai_base_url 等(ollama/lmstudio 等本地兼容服务)。"""
        s = self.settings
        if (s.get("ai_cloud_base_url") or "").strip():
            return {**s,
                    "ai_provider": s.get("ai_cloud_provider", "deepseek"),
                    "ai_base_url": s.get("ai_cloud_base_url") or "",
                    "ai_api_key": s.get("ai_cloud_api_key") or "",
                    "ai_model": s.get("ai_cloud_model") or ""}
        return s

    def _cloud_unavailable_hint(self) -> str:
        """§1.3 业务语言:本地模型下没有云端通道时的友好提示(不是技术报错)。"""
        return ("这个任务超出了本地模型的基础能力(比如深度诊断/复杂分析),需要联网的云端模型。"
                "你可以:① 换一种本地模型能处理的说法(装 Mod/查配方/改设置等);"
                "② 在设置 → AI 助手里切换到云端服务(如 DeepSeek),输入密钥即可。")

    def _get_local_engine(self):
        """懒加载本地推理引擎单例(首次用到才起;窗口关闭/游戏启动时 stop)"""
        if self._local_engine is None:
            from launcher_app.ai.local_ai import GrammarToolEngine
            self._local_engine = GrammarToolEngine(model_id=LOCAL_MODEL_ID)
        return self._local_engine

    def _local_model_ready(self) -> bool:
        """模型文件是否已下载且校验通过(§2 懒加载:没下就提示+走云端)"""
        try:
            import launcher_app.ai.model_registry as model_registry
            from launcher_app.ai.local_ai import runtime_available
            return model_registry.is_downloaded(LOCAL_MODEL_ID) and runtime_available()
        except Exception:
            return False

    def _local_tool_call(self, text: str, executor, on_tool):
        """本地路径:grammar 工具调用 → 复用 executor 执行。
        返回 (reply 文本, 是否成功);失败时上层落云端(§1.4)。"""
        # 主动避让(§5):游戏运行中且「游戏内 AI」不用本地模型 → 暂停本地推理(资源让给游戏)
        blocked = self._local_infer_blocked()
        if blocked:
            return (blocked, True)   # 视为已处理,直接展示提示,不再落云端
        self.signals.local_status.emit("本地模型:推理中…")
        self._start_infer_monitor()
        self._warn_if_hot()          # 温控意识(§5):过热则劝退重任务
        try:
            engine = self._get_local_engine()
            engine.start()   # 幂等:已启动则直接返回
            # 注入真实启动器上下文(§7.3 最轻量 RAG):实例清单 + 设置,避免模型乱编实例 id
            try:
                from launcher_app.ai.local_ai import build_launcher_context
                context = build_launcher_context()
            except Exception:
                context = ""
            from launcher_app.ai.local_ai import two_stage_tool_call, reasoning_effort_from_settings
            call = two_stage_tool_call(text, context=context, engine=engine,
                                       effort=reasoning_effort_from_settings())
            name = call.get("name", "")
            args = call.get("arguments", {})
            if not name:
                return ("(本地模型未给出明确动作)", False)
            result = executor(name, args)
            text_result = str(result)
            if on_tool:
                on_tool(name, args, text_result)   # 工具卡片显示真实结果
            # 转人话:按混合路由把工具结果总结成正式回答,不再裸奔原始结果
            reply = _synthesize_tool_reply(
                text, name, text_result, self.settings,
                context=context, executor=executor, engine=engine)
            return (reply, True)
        except PermissionDenied:
            return ("权限拒绝:当前是只读权限,不能修改文件(可在 AI 设置中改为\"工作区可写\")", True)
        except Exception as e:
            return (f"(本地推理失败:{type(e).__name__}: {e})", False)
        finally:
            self._stop_infer_monitor()
            self.signals.local_idle.emit()   # 用完即卸:主线程安排闲置卸载
            self.signals.local_status.emit(self._local_status_text())

    def _local_chat(self, text: str):
        """本地简单对话(寒暄/基础介绍/功能简介):引擎 chat() 自由回答,不走工具。
        返回 (reply 文本, 是否成功);失败时上层落云端(§1.4)。"""
        blocked = self._local_infer_blocked()
        if blocked:
            return (blocked, True)   # 主动避让:游戏运行中且非本地通道 → 提示,不落云端
        self.signals.local_status.emit("本地模型:推理中…")
        self._start_infer_monitor()
        self._warn_if_hot()          # 温控意识(§5)
        try:
            engine = self._get_local_engine()
            engine.start()
            try:
                from launcher_app.ai.local_ai import build_launcher_context
                context = build_launcher_context()
            except Exception:
                context = ""
            reply = engine.chat(text, context=context)
            if not reply.strip():
                return ("(本地模型没有回答)", False)
            return (reply, True)
        except Exception as e:
            return (f"(本地对话失败:{type(e).__name__}: {e})", False)
        finally:
            self._stop_infer_monitor()
            self.signals.local_idle.emit()   # 用完即卸
            self.signals.local_status.emit(self._local_status_text())

    # ---- 本地模型下载(懒加载 §2):首次用到且未下载 → 后台下载带进度,期间走云端 ----
    def _on_dl_progress(self, title: str, status: str, done: int, total: int):
        """主线程:AI 发起的下载进度 → 写主窗口下载日志 + 更新左下角圆环(详情可点开看)。"""
        try:
            if getattr(self, "main", None) is not None and hasattr(self.main, "report_download_progress"):
                self.main.report_download_progress(title, status, done, total)
        except Exception:
            pass

    def _on_dl_done(self, title: str, ok: bool, msg: str):
        """主线程:AI 发起的下载结束 → 写主窗口下载日志 + 满环收起。"""
        try:
            if getattr(self, "main", None) is not None and hasattr(self.main, "report_download_done"):
                self.main.report_download_done(title, ok, msg)
        except Exception:
            pass

    def _download_progress_cb(self, title: str):
        """给 build_executor 的进度回调(在 worker 线程调用):包装成跨线程信号,回主线程更新。"""
        def cb(done, total):
            self.signals.dl_progress.emit(title, "", done, total)
        return cb

    def _start_local_download(self):
        """主线程:创建下载进度弹窗,后台线程下载模型(镜像优先),完成后关闭弹窗。"""
        if self._local_downloading:
            return
        if not bool(self.settings.get("ai_local_auto_download", True)):
            return
        self._local_downloading = True
        self._on_local_status("本地模型:下载中 0%…")
        from launcher_app.ui.quick_progress import ProgressWindow
        dlg = ProgressWindow(self, t('下载本地模型'), "正在下载本地模型(约500MB,镜像优先)…")
        dlg.setModality(Qt.WindowModality.NonModal)
        dlg.show()
        self._local_dlg = dlg

        def dl():
            try:
                import launcher_app.ai.model_registry as model_registry
                from launcher_app.ai import local_ai
                if not local_ai.runtime_available():
                    self.signals.local_dl_phase.emit(t("正在下载本地 AI 运行环境（固定版本 b10590）…"))
                    local_ai.ensure_runtime_installed(manual=True)
                model_registry.download(
                    LOCAL_MODEL_ID,
                    progress_callback=lambda done, total: self.signals.local_dl_progress.emit(done, total))
                self.signals.local_dl_done.emit("✅ 本地模型下载完成,之后可用内置本地模型。")
            except Exception as e:
                self.signals.local_dl_done.emit(
                    f"❌ 本地模型下载失败:{type(e).__name__}: {str(e)[:200]}(可稍后重新触发)")

        threading.Thread(target=dl, daemon=True).start()

    def _on_local_dl_phase(self, text):
        """主线程:切换下载弹窗的阶段说明(运行环境 / 模型)。"""
        if self._local_dlg is not None:
            self._local_dlg.set_status(text)
        if self._local_enabled():
            self._on_local_status(text)

    def _on_local_dl_progress(self, done, total):
        """主线程:更新下载进度弹窗 + 状态栏文字(跨线程信号已搬回主线程)。"""
        if self._local_dlg is not None:
            self._local_dlg.set_progress(done, total)
            if total:
                self._local_dlg.set_status(
                    f"下载本地模型…  {done/1024/1024:.0f} / {total/1024/1024:.0f} MB")
        # 同步到主窗口下载日志 + 左下角圆环(点圆环 → 下载详情可见)
        self._on_dl_progress("本地模型", "", done, total)
        if self._local_enabled():
            self._on_local_status(
                f"本地模型:下载中 {done/1024/1024:.0f}MB…" if total
                else "本地模型:下载中…")

    def _on_local_dl_done(self, msg):
        """主线程:下载结束,关弹窗 + 提示 + 刷新状态。"""
        self._local_downloading = False
        if self._local_dlg is not None:
            self._local_dlg.close()
            self._local_dlg.deleteLater()
            self._local_dlg = None
        self._on_dl_done("本地模型", ("完成" in msg), msg)
        self._append_system(msg)
        self.update_local_status()
        if "完成" in msg:
            settings_center = getattr(getattr(self, "main", None), "settings_center", None)
            if settings_center is not None and hasattr(settings_center, "refresh_ai_config_visibility"):
                settings_center.refresh_ai_config_visibility()

    # ---- 本地模型状态显示(未下载/下载中/预加载/已就绪/推理中) ----
    def _local_status_text(self) -> str:
        """本地模型当前状态文字(只读,不碰 UI,可在任意线程算)。"""
        try:
            import launcher_app.ai.model_registry as model_registry
            from launcher_app.ai.local_ai import runtime_available
            ready = model_registry.is_downloaded(LOCAL_MODEL_ID) and runtime_available()
        except Exception:
            ready = False
        if getattr(self, "_local_preloading", False):
            return "本地模型:预热中…"
        if self._local_downloading:
            return "本地模型:下载中…"
        if ready:
            return "本地模型:已就绪"
        return "本地模型:未下载\n(在设置 → AI 助手里点「下载模型」)"

    def _on_local_status(self, text: str):
        """主线程:更新顶部本地模型状态标签。"""
        if not hasattr(self, "top_form"):
            return
        if not self._local_enabled():
            self.top_form.setProperty("statusText", "")
            return
        self.top_form.setProperty("statusText", text)
        if "中" in text:          # 预热中/下载中/推理中 → 进行中
            color = warning_color()      # 进行中:橙
        elif "已就绪" in text:
            color = success_color()      # 就绪:绿
        else:
            color = muted_color()
        self.top_form.setProperty("statusColor", QColor(color))

    def update_local_status(self):
        """按当前 provider/下载状态刷新本地模型状态标签(主线程)。"""
        if self._local_enabled():
            self._on_local_status(self._local_status_text())
        elif hasattr(self, "top_form"):
            self.top_form.setProperty("statusText", "")

    # ---- 冷启动预加载(§8.2):本地 provider 且模型已下载时,后台预热 llama-server ----
    def maybe_preload_local(self):
        """空闲时预热本地模型,让首次本地提问不再等 server 冷启动。

        仅当:选的是内置本地模型、模型已下载、且当前未在预热/未在运行时才触发。
        游戏启动时会按 ai_in_game 决定是否 stop(见 launch_selected),两者不冲突:
        预热只在这不干扰游戏内存时进行。t13 防御:整体兜底,定时器回调异常不冒泡。"""
        try:
            if not self._local_enabled():
                return
            try:
                import launcher_app.ai.model_registry as model_registry
                from launcher_app.ai.local_ai import runtime_available
                if not model_registry.is_downloaded(LOCAL_MODEL_ID) or not runtime_available():
                    return
            except Exception:
                return
            # 主动避让(§5):游戏运行中且「游戏内 AI」非本地 → 不预热(避免跟 off/cloud 的卸载打架,抢内存)
            if self._game_running and self._game_ai_mode() != "local":
                return
            if getattr(self, "_local_preloading", False):
                return
            eng = getattr(self, "_local_engine", None)
            if eng is not None and getattr(eng, "proc", None) and eng.proc.poll() is None:
                return   # 已在运行
            self._local_preloading = True
            self._on_local_status("本地模型:预热中…")

            def warm():
                try:
                    engine = self._get_local_engine()
                    engine.start()   # 阻塞直至 /health 就绪(后台线程,不卡 UI)
                except Exception:
                    pass
                finally:
                    self._local_preloading = False
                    self.signals.local_status.emit(self._local_status_text())

            threading.Thread(target=warm, daemon=True).start()
        except Exception:
            pass   # 预热失败不影响主流程(懒加载兜底)

    # ---- 本地引擎生命周期:游戏启动/窗口关闭时卸载(省内存/无残留进程) ----
    def stop_local_engine(self):
        """卸载本地模型引擎(llama-server 进程)。off/cloud 时游戏启动会调用;窗口关闭也会调用。"""
        self._cpu_sample = {}   # 量化提示:引擎重启后重新采样
        eng = getattr(self, "_local_engine", None)
        if eng is not None:
            try:
                eng.stop()
            except Exception:
                pass
            self._local_engine = None     # 下次要用会重新懒加载

    def shutdown(self):
        """窗口关闭时调用:卸载本地模型,确保无残留进程。"""
        if getattr(self, '_agent_cancel', None) is not None:
            self._agent_cancel.set()
        self._infer_monitor_stop.set()   # 停 CPU 采样监控线程(§5)
        self.stop_local_engine()

    # ---- 性能策略(§5):量化提示 / 主动避让 / 用完即卸 / 温控意识 ----
    def _game_ai_mode(self) -> str:
        """游戏内 AI 通道:off / cloud / local(见 settings.ai_in_game)。"""
        return str(self.settings.get("ai_in_game", "off") or "off")

    def set_game_running(self, proc):
        """主动避让(§5):游戏进程启动 → 标记运行中,并把本地推理优先级降到游戏之下。"""
        self._game_running = True
        self._game_proc = proc
        self._apply_engine_priority()
        # 内存监控(§5.1 local 通道):游戏+本地模型共存,可用内存不足先提示用户(不崩游戏)
        if self._game_ai_mode() == "local":
            self._warn_if_mem_low()

    def _warn_if_mem_low(self):
        """§5.1 local 通道内存监控:可用内存低于阈值 → 提醒用户(游戏+本地模型共存可能吃紧)。"""
        try:
            free = _system_available_memory_mb()
            if free is None or free >= _MEM_LOW_MB:
                return
            self.signals.system_msg.emit(
                f"⚠️ 当前可用内存仅剩约 {free:.0f}MB,游戏内又常驻本地模型,可能影响流畅度。"
                "建议到 设置→AI 助手 把「游戏内 AI」改为关闭/云端,或加内存。")
        except Exception:
            pass

    def set_game_stopped(self):
        """主动避让(§5):游戏退出 → 恢复本地推理正常优先级,并按冷启动策略预热下次要用。"""
        self._game_running = False
        self._game_proc = None
        self._apply_engine_priority()
        # 游戏退出后,若选的是内置本地模型且已下载 → 后台预热(下次本地提问秒开;§8.2)
        try:
            if self._game_ai_mode() != "local":
                QTimer.singleShot(1500, self.maybe_preload_local)
        except Exception:
            pass

    def _apply_engine_priority(self):
        """把 llama-server 优先级调到与游戏运行状态匹配(游戏进程优先级始终高于推理)。"""
        eng = getattr(self, "_local_engine", None)
        proc = getattr(eng, "proc", None) if eng else None
        if proc is None or proc.poll() is not None:
            return
        pid = getattr(proc, "pid", None)
        if not pid:
            return
        cls = _PRIORITY_BELOW_NORMAL if self._game_running else _PRIORITY_NORMAL
        _set_process_priority_class(pid, cls)

    def _local_infer_blocked(self) -> str | None:
        """主动避让(§5):游戏运行中且「游戏内 AI」不用本地模型 → 暂停本地推理(资源让给游戏)。
        返回阻止文案;不阻止则返回 None。"""
        if not self._game_running:
            return None
        if self._game_ai_mode() == "local":
            return None   # 游戏内 AI 用本地模型 → 保持加载,仅优先级避让(_apply_engine_priority)
        return ("游戏运行中,已暂停本地推理(把资源让给游戏)。"
                "你可以稍后再试,或到 设置→AI 助手 把「游戏内 AI」设为本地模型后,"
                "游戏期间也能用本地模型。")

    # ---- 量化提示(§5):推理时显示 CPU 占用(约) ----
    def _start_infer_monitor(self):
        self._inferring = True

    def _stop_infer_monitor(self):
        self._inferring = False

    def _infer_monitor_loop(self):
        """后台守护线程:推理期间每秒采样一次 llama-server CPU%,经信号回主线程显示。
        不触碰任何 Qt 部件(t13 规则),只读状态 + 发信号;daemon,不阻塞退出。"""
        while not self._infer_monitor_stop.is_set():
            time.sleep(1.0)
            if not self._inferring:
                continue
            eng = getattr(self, "_local_engine", None)
            proc = getattr(eng, "proc", None) if eng else None
            if proc is None or proc.poll() is not None:
                continue
            pct = _process_cpu_percent(getattr(proc, "pid", 0) or 0, self._cpu_sample)
            if pct is not None:
                self.signals.local_status.emit(f"本地模型:推理中… CPU≈{pct:.0f}%")

    def _warn_if_hot(self):
        """温控意识(§5):推理前查一次 CPU 温度,过高则劝退重任务(每 5 分钟最多提醒一次)。"""
        try:
            now = time.time()
            if now - self._hot_warned_at < 300:
                return
            temp = _cpu_temperature()
            if temp is None:
                return
            if temp >= _CPU_HOT_C:
                self._hot_warned_at = now
                self.signals.system_msg.emit(
                    f"⚠️ 检测到 CPU 温度较高(约 {temp:.0f}℃),本地推理可能让笔记本过热降频。"
                    "这个任务建议改用云端(更稳),或等降温后再试。")
        except Exception:
            pass

    # ---- 用完即卸(§5):任务结束后闲置卸载模型,回到几百 KB 空闲态 ----
    def _schedule_idle_unload(self):
        """吃完即卸:本地推理结束后安排闲置卸载(主线程);ai_in_game=local 则常驻不卸。"""
        if self._game_ai_mode() == "local":
            return   # 游戏内 AI 用本地模型 → 常驻(游戏内要用),不卸
        if self._idle_timer is None:
            self._idle_timer = QTimer(self)
            self._idle_timer.setSingleShot(True)
            self._idle_timer.timeout.connect(self._idle_unload_now)
        self._idle_timer.start(60_000)   # 闲置 60 秒后卸载

    def _idle_unload_now(self):
        """闲置卸载执行:没在推理且引擎还在跑 → 停掉,回到空闲态(§5 用完即卸)。"""
        if self._inferring:
            return
        if self._game_ai_mode() == "local":
            return
        if getattr(self, "_local_engine", None) is None:
            return
        self.stop_local_engine()

    # ---- 发送(后台线程,带工具调用,过程实时显示) ----
    def set_skin_editor(self,editor):
        self._skin_editor=editor
        self.input.area.setProperty("skinEditor", editor is not None)

    def _apply_skin_drawing(self):
        if self._skin_editor is not None:
            self._append_system(self._skin_editor.apply_ai())

    def latest_reply(self):
        return next((entry.text for entry in reversed(self._entries) if entry.kind == "ai"), "")

    def ask(self, text: str):
        """Application-originated task, shown as AMCL without consuming drafts."""
        self.send(amcl_text=text)

    def send(self, *, amcl_text=None):
        is_amcl = amcl_text is not None
        if getattr(self, '_agent_running', False):
            self._append_system('任务仍在执行，请先停止，等待结束后再发送。')
            return
        # 未选择模型 → 提示去设置里选,不发(按钮虽已隐藏,这里兜底)
        if not ((self.settings.get("ai_model") or "").strip()
                or (self.settings.get("ai_local_model") or "").strip()):
            self._append_system("尚未选择 AI 模型,请先在 设置 → AI 助手 里选择一个模型。")
            return
        text = str(amcl_text).strip() if is_amcl else self.input.text().strip()
        images = [] if is_amcl else list(self.pending_images)
        if images and not self._vision_on():
            # 模型不支持多模态的兜底:忽略待发图片
            self._append_system("⚠️ 当前模型不支持图片输入,已忽略待发送的图片。")
            images = []
            self.pending_images = []
            self._rebuild_thumb_row()
        if not text and not images:
            return
        if not self._confirm_if_heavy(text):
            return   # 用户取消:保留输入,不发送
        if not is_amcl:
            self.input.clear()
        if not is_amcl and text.startswith("/"):
            # 以 / 开头的输入 = 直接给运行中的游戏发指令(如 /summon zombie),不走 AI
            from launcher_app.instances.game_command import send_command
            result = send_command(text, self.main)
            self._append_system(f"🎮 {result}")
            return
        self._append_user(text + (f"  [📷×{len(images)}]" if images else ""),
                          kind='amcl' if is_amcl else 'user')
        skin_editor = getattr(self,'_skin_editor',None) if not is_amcl else None
        if skin_editor is not None:
            text=skin_editor.chat_prompt(text)
        pin_context = '' if self._focus_mode or is_amcl else self.context_pins.message()
        if pin_context:
            self._append_system("📍 本条消息附带固定对象快照：" +
                                ", ".join(d.get("name", "参考对象") for d, _ in self.context_pins.records))
            text += pin_context
        self._append_system("⏳ 正在请求 AI...")
        # 无图片时 content 保持纯字符串(省 token、兼容老接口);有图片才用多模态 list
        # (OpenAI 兼容 data URL 格式;模型不支持视觉会报错提示)
        content = text
        if images:
            content = []
            if text:
                content.append({"type": "text", "text": text})
            for item in images:
                try:
                    with open(item["path"], "rb") as f:
                        b64 = base64.b64encode(f.read()).decode()
                except OSError as e:
                    self._append_system(f"⚠️ 读取图片失败:{os.path.basename(item['path'])} ({e})")
                    continue
                mime = mimetypes.guess_type(item["path"])[0] or "image/png"
                content.append({"type": "image_url",
                                "image_url": {"url": f"data:{mime};base64,{b64}"}})
        if not is_amcl:
            self.pending_images = []
            self._rebuild_thumb_row()
        # 真正的多轮记忆:历史消息(含工具调用)保存在 _chat_messages,
        # 每次发送 = 最新 system + 历史 + 当前问题
        message = {"role": "user", "content": content}
        if is_amcl:
            # An application task is not a new high-priority system instruction.
            message['name'] = 'AMCL'
        self._chat_messages.append(message)
        self._trim_history()
        messages = [
            {"role": "system", "content": self.main.ai_context()},
        ] + list(self._chat_messages)
        s = self.settings
        # AI 发起的下载(装 Mod/创建实例等)进度 → 左下角圆环 + 下载详情
        executor = build_executor(s, progress_cb=self._download_progress_cb("Mod / 实例"),
                                  confirm_action=self._confirm_ai_action,
                                  notice_cb=self._notify_ai_autonomy)
        tools_called = []
        is_local = self._local_enabled()

        def on_tool(name, args, result):
            tools_called.append(name)
            self.signals.tool_called.emit(name, args, result)   # 跨线程安全:信号回主线程渲染

        def worker():
            # t13 修复:worker 线程【禁止】直接调用任何 Qt 部件方法(_append_system/_update_ctx_ring
            # 等),跨线程碰 UI 是未定义行为,实测可原生崩溃(0xC0000005/0x8 空指针)。
            # 全部改走队列信号:signals.system_msg / signals.ring_update → 主线程槽执行。
            try:
                # 路由分流(§1):本地 provider 时先判规则/难度/歧义;ai_strategy 三档 + 追问降级
                if is_local and not images:
                    from launcher_app.ai.task_router import route, match_rule
                    strategy = str(self.settings.get("ai_strategy", "local_first") or "local_first")
                    # 追问降级:上一轮是规则/chat 作答 → 本轮 follow_up=True,强制转模型
                    follow_up = is_amcl or skin_editor is not None or bool(getattr(self, "_cheap_replied", False)) or bool(pin_context)
                    setattr(self, "_cheap_replied", False)
                    # cloud_first 时把云端可用性告诉 route:未配云端 → 规则/本地兜底(降级链不报错)
                    have_cloud = (self._cloud_available() if strategy == "cloud_first" else True)
                    decision = route(text, strategy=strategy, have_cloud=have_cloud,
                                     follow_up=follow_up)
                    if decision["target"] == "rule":
                        reply = match_rule(text) or "(没想好怎么答,稍后再试试)"
                        self.signals.reply.emit(reply)
                        self.signals.ring_update.emit()
                        setattr(self, "_cheap_replied", True)   # 规则答过 → 下轮追问强制转模型
                        return
                    if decision["target"] == "chat":
                        # 简单对话/寒暄/基础介绍:本地自由回答(不需要工具)
                        if self._local_model_ready():
                            reply, ok = self._local_chat(text)
                            if ok:
                                self.signals.reply.emit(reply)
                                self.signals.ring_update.emit()
                                setattr(self, "_cheap_replied", True)   # chat 答过 → 下轮追问转模型
                                return
                            # 本地 chat 失败 → 有云端则落云端,否则友好提示
                            if self._cloud_available():
                                self.signals.system_msg.emit("本地对话未成功,已转云端处理…")
                            else:
                                self.signals.reply.emit(self._cloud_unavailable_hint())
                                self.signals.ring_update.emit()
                                return
                        else:
                            self.signals.system_msg.emit("本地模型未下载,先走云端…")
                            self.signals.local_dl_start.emit()
                            if not self._cloud_available():
                                self.signals.reply.emit(
                                    "本地模型还没下载,而且当前没有可用的云端服务。"
                                    "模型正在后台下载,下载完成后就能离线用了。")
                                self.signals.ring_update.emit()
                                return
                    if decision["target"] == "local":
                        if self._local_model_ready():
                            reply, ok = self._local_tool_call(text, executor, on_tool)
                            if ok:
                                if not tools_called:
                                    self.signals.no_tool.emit()
                                self.signals.reply.emit(reply)
                                self.signals.ring_update.emit()
                                return
                            # 本地失败 → 有云端则落云端,否则友好提示(§1.3/§1.4)
                            if self._cloud_available():
                                self.signals.system_msg.emit("本地推理未成功,已转云端处理…")
                            else:
                                self.signals.reply.emit(self._cloud_unavailable_hint())
                                self.signals.ring_update.emit()
                                return
                        else:
                            # 模型未下载(§2 懒加载):提示后走云端;同时后台触发下载(带进度弹窗)
                            self.signals.system_msg.emit(
                                "本地模型未下载,先走云端(设置里可关本地模型)。"
                                "首次使用会在后台下载约 500MB…")
                            self.signals.local_dl_start.emit()
                            if not self._cloud_available():
                                # 本地模型也没下、云端也没有 → 无法继续,友好提示
                                self.signals.reply.emit(
                                    "本地模型还没下载,而且当前没有可用的云端服务。"
                                    "模型正在后台下载,下载完成后就能离线用了;"
                                    "或者到设置里配置云端服务(如 DeepSeek)。")
                                self.signals.ring_update.emit()
                                return
                    # decision==ask 或模型未就绪:落云端(ask 由云端循环触发 ask_user 交互)
                    if not self._cloud_available():
                        # 本地模式下路由判到 cloud/ask 但没有云端通道 → 友好提示,不拼空 URL
                        self.signals.reply.emit(self._cloud_unavailable_hint())
                        self.signals.ring_update.emit()
                        return
                # t15 修复:纯云端路径(is_local=False)进 chat_with_tools 前也校验云端通道——
                # ai_base_url 无效(空/无 http scheme)时不发起请求,直接友好提示
                # (is_local 分支内已有同款检查,这里补云端 provider 直通路径的漏网)。
                # t14 修复:落到云端时用 _cloud_settings()(本地模型下取 ai_cloud_* 那组),
                # 避免内置本地模型的空 base_url 拼出 "/chat/completions"。
                if not self._cloud_available():
                    self.signals.reply.emit(self._cloud_unavailable_hint())
                    self.signals.ring_update.emit()
                    return
                result = chat_with_tools(messages, self._cloud_settings(), mount_tools_for(text, self._cloud_settings()), executor,
                                         on_tool=on_tool, on_user_ask=self.on_user_ask,
                                         return_messages=True, cancel_event=self._agent_cancel)
                if isinstance(result, tuple):
                    reply, working = result
                    # 存回完整历史(去掉 system,下次重新生成)
                    self._chat_messages = [m for m in working
                                           if m.get("role") != "system"]
                else:   # 兼容旧 mock(返回字符串)
                    reply = result
                if not tools_called:
                    self.signals.no_tool.emit()
                self.signals.reply.emit(reply)
                self.signals.ring_update.emit()
            except Exception as e:
                # t15 修复:请求异常翻译成业务化中文(401/402/404/429/连接失败/超时),
                # 不再把技术栈原样冒泡给用户
                self.signals.error.emit(_friendly_cloud_error(e))

        self._agent_cancel = threading.Event()
        self._agent_running = True
        self.input.form.setProperty("running", True)
        def tracked_worker():
            try:
                worker()
            finally:
                self.signals.run_finished.emit()
        threading.Thread(target=tracked_worker, daemon=True).start()

    def _on_run_finished(self):
        self._agent_running = False
        self.input.form.setProperty("running", False)

    def _stop_agent_run(self):
        event = getattr(self, '_agent_cancel', None)
        if event is not None and not event.is_set():
            event.set()
            if getattr(self, "_pending_user_ask", None):
                self._cancel_user_ask()
            dismiss = getattr(self, '_dismiss_action_confirmation', None)
            if dismiss is not None:
                dismiss(False)
            self._append_system('已请求停止；等待当前请求或工具安全结束。')

    def _open_run_records(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        from paths import data_dir
        folder = data_dir('ai_runs')
        os.makedirs(folder, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    def _est_message(self, m: dict) -> int:
        """估算一条消息的 token 数(支持多模态 content list)"""
        content = m.get("content")
        if isinstance(content, list):
            text = " ".join(str(c.get("text", "")) for c in content
                            if isinstance(c, dict) and c.get("type") == "text")
            return estimate_tokens(text)
        return estimate_tokens(str(content or ""))

    def _confirm_if_heavy(self, new_text: str) -> bool:
        """对话已用较多上下文时,发送前弹提示(这可需要不少 token),问是否继续。
        用户取消 → 保留输入框内容,不发送。"""
        limit = model_context_window(self.settings)
        used = sum(self._est_message(m) for m in self._chat_messages)
        used += estimate_tokens(new_text)
        if used <= int(limit * 0.6):
            return True
        _, approved = assistant_text_dialog(
            self, t('继续对话?'),
            t('当前对话已用约 {v0:.1f}k tokens(占上下文 {v1}%)。\n继续这一轮会消耗不少 token,确定要继续吗?\n\n(选择"No"可保留输入内容,或开启新对话后重发)').format(v0=(used / 1000), v1=(used * 100 // limit)), editable=False, confirm_only=True)
        return approved

    def _trim_history(self):
        """上下文超限时丢弃最早的消息(保留最近的,让对话能继续)"""
        limit = model_context_window(self.settings)
        budget = int(limit * 0.7)   # 给回复留 30%
        while len(self._chat_messages) > 1:
            used = sum(self._est_message(m) for m in self._chat_messages)
            if used <= budget:
                break
            self._chat_messages.pop(0)   # 丢最早的一条(保留刚发的当前问题)
        self._update_ctx_ring()

    def _on_no_tool(self):
        self._append_system(
            "⚠️ 本轮对话模型没有调用任何工具。如果它只是说\"我将...\"而没动手,"
            "说明当前模型不支持工具调用(小模型常见),建议换更强的模型,"
            "或用 🛠 自测确认。")

    # ---- ask_user 交互:AI 不确定时显示输入框上方的选择卡片 ----
    def on_user_ask(self, question: str, options: list) -> str:
        """worker 线程调用:等待主线程卡片返回选择文本。"""
        result_box = []
        ev = threading.Event()
        self.signals.user_ask.emit(question, options, result_box, ev)
        while not ev.wait(0.2):
            if getattr(self, '_agent_cancel', threading.Event()).is_set():
                self.signals.user_ask_cancel.emit()
                return '用户已停止任务'
        picked = result_box[0] if result_box else []
        if not picked:
            return "用户取消了选择(未给答案)。请根据上下文自行处理,或向用户说明你需要的选择。"
        return "用户选择了:" + "、".join(str(p) for p in picked)

    def _confirm_ai_action(self, name: str, preview: str) -> bool:
        """worker 线程等待主线程完成“预览—确认”；同类动作可在本次会话中放行。"""
        if name not in {'restore_instance_snapshot', 'replace_mod_version', 'reset_instance'} and name in getattr(self, "_session_action_allow", set()):
            return True
        result_box = []
        ev = threading.Event()
        self.signals.system_msg.emit("需要你确认一个处理方案；请看 AI 助手里的操作卡片，也可以停止任务。")
        self.signals.action_confirm.emit(name, preview, result_box, ev)
        while not ev.wait(0.2):
            if getattr(self, '_agent_cancel', threading.Event()).is_set():
                return False
        if getattr(self, '_agent_cancel', threading.Event()).is_set():
            return False
        approved, remember = result_box[0] if result_box else (False, False)
        if approved and remember:
            self._session_action_allow = getattr(self, "_session_action_allow", set()) | {name}
        return bool(approved)

    def _notify_ai_autonomy(self, message: str):
        """Worker-safe notice shown once when backup-and-continue starts."""
        self.signals.system_msg.emit("🛟 " + message)

    def _on_action_confirm_ui(self, name, preview, result_box, ev):
        """Show the pending decision inside AI Dock without blocking the launcher."""
        if ev.is_set() or getattr(self, '_agent_cancel', threading.Event()).is_set():
            result_box.append((False, False))
            ev.set()
            return
        dismiss = getattr(self, '_dismiss_action_confirmation', None)
        if dismiss is not None:
            dismiss(False)
        plain = self.settings.get('ai_response_style', 'plain') == 'plain'
        container = self.widget()
        if not hasattr(container, "rootObject"):
            # A QQuickView hosted through QWidget.createWindowContainer leaves
            # widget() as a plain QWidget; the Quick scene lives in _container.
            container = getattr(self, "_container", None) or container
        workspace = container.rootObject()
        workspace.showConfirmation(preview, {
            "heading": t("AI 想执行这一步，请确认：") if plain else t("确认 AI 操作："),
            "remember": t("本次同类操作直接继续"), "approve": t("同意执行"),
            "decline": t("先不要"), "stop": t("停止任务"),
        })
        form = workspace.property("confirmationItem")
        self._confirm_card = form

        def finish(approved=False):
            if ev.is_set():
                return
            result_box.append((approved, approved and form.property("remember")))
            ev.set()
            self._dismiss_action_confirmation = None
            self._confirm_card = None
            workspace.closeConfirmation()

        self._dismiss_action_confirmation = finish
        form.decision.connect(finish)
        form.stop.connect(self._stop_agent_run)
        self.show()

    def _undo_last_setting(self):
        from launcher_app.ai.ai_action_log import undo_last_setting
        self._append_system("↩ " + undo_last_setting())

    def _show_action_history(self):
        """Show the local audit trail without exposing it as a raw data file."""
        from launcher_app.ai.ai_action_log import recent_text
        assistant_text_dialog(self, t("AI 操作记录"),
                              t("记录保存在本机 AMCL/ai_actions.json；设置可用“撤销设置”回退。"),
                              recent_text(), editable=False, extra_label=t("任务记录"),
                              extra_action=self._open_run_records)

    def _on_user_ask_ui(self, question, options, result_box, ev):
        """主线程:显示卡片，提交后唤醒 worker。"""
        if getattr(self, '_agent_cancel', threading.Event()).is_set():
            result_box.append([])
            ev.set()
            return
        self._cancel_user_ask()
        self._pending_user_ask = (result_box, ev)
        self.show()
        self.raise_()
        self.tabs.setCurrentIndex(0)
        self.input.show_question(question, options)

    def _finish_user_ask(self, picked: list):
        pending = self._pending_user_ask
        if pending is None:
            return
        self._pending_user_ask = None
        self.input.hide_question()
        result_box, ev = pending
        result_box.append(picked)
        ev.set()

    def _cancel_user_ask(self):
        self._finish_user_ask([])

    # ---- 自测工具调用 ----
    def self_test_tools(self):
        if getattr(self, '_agent_running', False):
            self._append_system('当前任务还在运行。先点“停止任务”，结束后再自测。')
            return
        self._append_system("🛠 正在自测:让模型调用 list_instances 工具...")
        messages = [
            {"role": "system", "content": "请调用 list_instances 工具,把结果原样告诉我。不要只描述计划。"},
            {"role": "user", "content": "测试工具调用"},
        ]
        tools_called = []

        def on_tool(name, args, result):
            tools_called.append(name)
            self.signals.tool_called.emit(name, args, result)   # 跨线程安全

        def worker():
            try:
                chat_with_tools(messages, self.settings, TOOLS[:1],
                                build_executor(self.settings), on_tool=on_tool,
                                cancel_event=self._agent_cancel,
                                stop_after_first_tool=True)
                if not self._agent_cancel.is_set():
                    self.signals.self_test.emit(bool(tools_called))
            except Exception as e:
                self.signals.error.emit(str(e))
            finally:
                self.signals.run_finished.emit()

        self._agent_cancel = threading.Event()
        self._agent_running = True
        self.input.form.setProperty("running", True)
        threading.Thread(target=worker, daemon=True).start()

    def _on_self_test(self, ok: bool):
        if ok:
            self._append_system("✅ 自测通过:模型能正常调用工具。")
        else:
            self._append_system(
                "❌ 自测失败:模型没有调用任何工具。它可能不支持工具调用——\n"
                "建议换模型:qwen2.5-14b/32b-instruct 等支持工具调用的模型,"
                "或云端 DeepSeek(工具调用很稳);在 LM Studio 里确认模型的"
                "chat template 支持 function calling。")

    def _on_reply(self, text: str):
        self._append_ai(text)

    def _on_error(self, err: str):
        self._append_system(f"请求失败:{err}")

    # ---- 技能管理(与聊天、归档共享同一个 Quick 场景) ----
    def open_skill_manager(self):
        self.skill_panel.refresh()
        self.tabs.setCurrentIndex(3)

    def _sync_skill_manager(self):
        if self.main is not None and hasattr(self.main, "sync_skill_manager"):
            self.main.sync_skill_manager()

    # ---- 设置 ----
    def apply_settings(self, settings: dict):
        """同步已保存配置及所有依赖配置的面板显示。"""
        self.settings = settings
        self._sync_preference_popover()
        self._update_ctx_ring()
        self.update_vision_ui()
        self.update_local_status()
        self.maybe_preload_local()

    def open_settings(self):
        self.input.form.closeChoices()
        self.connection_controller.load(self.settings)
        self.tabs.setCurrentIndex(4)

    def _save_connection_settings(self):
        live = dict(self.settings)
        live.update(self.connection_controller.values())
        self._autosave_settings(live)

    def _autosave_settings(self, live: dict):
        # 表单每次改动 → 立即落盘并同步三处(主窗/设置中心/dock),无需手动保存
        self.settings = live
        self.main.settings = live
        if getattr(self.main, "settings_center", None) is not None:
            self.main.settings_center.settings.update(live)
        save_settings(live)
        self.apply_settings(live)
        settings_center = getattr(self.main, "settings_center", None)
        if settings_center is not None and hasattr(settings_center, "refresh_ai_config_visibility"):
            settings_center.refresh_ai_config_visibility()


class AIChatScene(AIChatController, QObject):
    """AI chat controller bound to an AiTranscript.qml page in a shared Quick scene."""

    archive_changed = Signal()
    conversation_changed = Signal()
    topLevelChanged = Signal(bool)
    visibilityChanged = Signal(bool)

    def __init__(self, host, root, messages, settings):
        super().__init__(host)
        self.main = host
        self.settings = settings
        self.history = ChatScene(self, root, messages)
        self.input = _ChatInput(self.history, root)
        from launcher_app.ui.task_tabs import EmbeddedTaskTabs
        widget_host = host if getattr(host, "isWidgetType", lambda: False)() else None
        self.tasks = EmbeddedTaskTabs(self, widget_host=widget_host)
        self.history.tasks = self.tasks
        root.showTasksChanged.connect(self.tasks.place_widget)
        _bind_ai_chat(self, host, settings, self.history, self.input, floating_host=False)
        self._container = self.history
        self._dock_header = _SceneDockHeader(self)
        self._resize_frame = None
        self._embedded_ai = True
        self._shell = None
        self._visible = False
        self._docked_width = 360
        self._floating = False
        self._floating_window = None
        self._floating_wallpaper = None
        self._floating_host = None
        self._floating_component = None
        self._floating_docked_parent = None
        self._floating_geometry = None
        self._floating_drag_origin = None
        self._floating_drag_offset = None
        self._floating_drag_cursor = None
        self._floating_drag_touch = False
        self._window_animation = None
        self._scene_nav = None
        self._scene_controls = None
        self._scene_mode = None
        self._scene_resize_root = None
        self._scene_tasks = None
        self._setup_scene_header()

    def create_log_page(self, maximum_lines=20000):
        return self.tasks.create_log(maximum_lines)

    def rootObject(self):
        return self.history.rootObject()

    def attach_shell(self, shell):
        self._shell = shell

    def _setup_scene_header(self):
        """Use the existing AiTabs header for the shared dock and floating view."""
        root = self.rootObject()
        nav = root.findChild(QObject, "windowTabs")
        if nav is None:
            return
        labels = {
            "chat": t("聊天"), "archive": t("记录/归档"), "tasks": t("任务和状态"),
            "back": t("常规模式"),
            "mode": t("AI 模式"), "skills": t("技能与 MCP"),
            "skillsTip": t("管理 AI 技能、MCP、运行辅助和实验性工作流"),
            "pin": t("窗口置顶"), "unpin": t("取消置顶"), "attach": t("贴到主窗口外侧"),
            "close": t("隐藏 AI 助手"),
        }
        root.setProperty("windowChrome", True)
        root.setProperty("windowLabels", labels)
        nav.setProperty("labels", labels)
        nav.setProperty("dockDragEnabled", True)
        self._scene_nav = nav
        for key, index in (("aiTab", 0), ("chat", 0), ("windowArchive", 1), ("tasks", 2)):
            button = nav.findChild(QObject, key)
            if button is not None:
                button.clicked.connect(lambda i=index: self.tabs.setCurrentIndex(i))
        tasks = nav.findChild(QObject, "tasks")
        if tasks is not None:
            self._scene_tasks = tasks
        toggle_mode = getattr(self.main, "_queue_ai_mode_change", None)
        mode = nav.findChild(QObject, "mode")
        if mode is not None:
            self._scene_mode = mode
            if callable(toggle_mode):
                mode.clicked.connect(toggle_mode)
        focus_return = nav.findChild(QObject, "focusReturn")
        if focus_return is not None and callable(toggle_mode):
            focus_return.clicked.connect(toggle_mode)
        skills = nav.findChild(QObject, "skills")
        if skills is not None:
            skills.clicked.connect(self.open_skill_manager)
        controls = nav.findChild(QObject, "windowActions")
        if controls is not None:
            self._scene_controls = controls
            controls.requested.connect(self._scene_window_action)
        nav.dragStarted.connect(self._scene_drag_started)
        nav.dragMoved.connect(self._scene_drag_moved)
        nav.dragFinished.connect(self._scene_drag_finished)
        nav.dragCancelled.connect(self._scene_drag_cancelled)
        nav.attachRequested.connect(self._scene_attach_requested)
        self.tabs.currentChanged.connect(self._scene_header_current)
        self._scene_header_current(self.tabs.currentIndex())
        frame = root.findChild(QObject, "floatingResizeFrame")
        if frame is not None:
            self._scene_resize_root = frame
            frame.resizeRequested.connect(self._scene_resize_requested)
        self._update_scene_header_floating()

    def _scene_header_current(self, index):
        if self._scene_nav is not None:
            self._scene_nav.setProperty("current", int(index))

    def _update_scene_header_floating(self):
        nav = self._scene_nav
        if nav is None:
            return
        floating = bool(self._floating)
        nav.setProperty("floating", floating)
        nav.setProperty("dragTip", t("拖动手柄，将聊天窗贴到主窗口左侧或右侧") if floating else "")
        controls = self._scene_controls
        if controls is not None:
            actions = ["pin"] if floating else []
            if floating and not self._is_wayland():
                actions.append("attach")
            controls.setProperty("actions", actions + ["close"])
            if not floating:
                controls.setProperty("pinned", False)
        if self._scene_resize_root is not None:
            self._scene_resize_root.setProperty("active", floating)

    @staticmethod
    def _scene_point(value):
        convert = getattr(value, "toPoint", None)
        return convert() if callable(convert) else value

    @staticmethod
    def _drag_cursor_available():
        name = QGuiApplication.platformName().casefold()
        return not (name.startswith("offscreen") or name.startswith("minimal"))

    def _scene_drag_point(self, value):
        """Use the physical cursor for mouse drags and QML points for touch."""
        if (not getattr(self, "_floating_drag_touch", False)
                and self._drag_cursor_available()):
            cursor = QCursor.pos()
            if any(screen.geometry().contains(cursor) for screen in QGuiApplication.screens()):
                return cursor
        return self._scene_point(value)

    def _scene_drag_started(self, position):
        if getattr(self, "_focus_mode", False):
            return
        self._floating_drag_touch = bool(
            self._scene_nav is not None and self._scene_nav.property("touchDrag"))
        cursor_origin = None
        if not self._floating_drag_touch and self._drag_cursor_available():
            cursor = QCursor.pos()
            if any(screen.geometry().contains(cursor) for screen in QGuiApplication.screens()):
                cursor_origin = cursor
        self._floating_drag_origin = (
            cursor_origin if cursor_origin is not None else self._scene_point(position))
        self._floating_drag_cursor = None
        if not self.isFloating():
            self._floating_drag_offset = None
            return
        view = self._floating_window
        self._floating_drag_offset = self._floating_drag_origin - view.position()

    def _scene_drag_moved(self, position):
        point = self._scene_drag_point(position)
        if not self.isFloating():
            if self._floating_drag_origin is None:
                return
            origin = self._floating_drag_origin
            if origin == point:
                return
            self.setFloating(True)
            if not self.isFloating():
                return
            self._floating_drag_offset = origin - self._floating_window.position()
        if self._floating_drag_offset is not None and self._floating_window is not None:
            window = self._floating_window
            geometry = window.geometry()
            geometry.moveTopLeft(point - self._floating_drag_offset)
            # setPosition() bypasses the other setGeometry callers and used
            # to send pointer-derived coordinates straight to QWindowsWindow.
            window.setGeometry(self._safe_floating_geometry(geometry))

    def _scene_drag_finished(self):
        if self.isFloating():
            self._snap_floating_window()
            view = self._floating_window
            if view is not None:
                self._clamp_floating_window()
                if not view.isVisible():
                    view.show()
                view.raise_()
        self._floating_drag_origin = None
        self._floating_drag_offset = None
        self._floating_drag_cursor = None
        self._floating_drag_touch = False

    def _scene_drag_cancelled(self):
        self._floating_drag_origin = None
        self._floating_drag_offset = None
        self._floating_drag_cursor = None
        self._floating_drag_touch = False

    def _scene_attach_requested(self):
        self.setFloating(False)

    def _scene_resize_requested(self, edges):
        if not self.isFloating() or self._floating_window is None:
            return
        # The shared scene's floating window is a QQuickView (a QWindow itself).
        # QWindow has no QWidget.windowHandle(); calling it here raised
        # AttributeError whenever an edge handle was pressed.
        window = self._floating_window
        if window is not None:
            window.startSystemResize(Qt.Edge(edges))

    def _scene_window_action(self, action):
        if action == "attach":
            self.setFloating(False)
        elif action == "close":
            self.hide()
            self.setFloating(False)
        elif action == "pin" and self._scene_controls is not None and self._floating_window is not None:
            from launcher_app.ui.anchored_window import set_window_pinned
            pinned = not bool(self._scene_controls.property("pinned"))
            if set_window_pinned(self._floating_window, pinned, keep_window_visible=True):
                self._scene_controls.setProperty("pinned", pinned)

    def _snap_floating_window(self):
        view = self._floating_window
        if view is None or self._is_wayland():
            return
        owner = self.main.geometry()
        screen = self.main.screen()
        area = screen.availableGeometry() if screen is not None else owner
        width, height = view.width(), view.height()
        if abs(view.x() - owner.x() - owner.width()) <= 24:
            x = owner.x() + owner.width()
            available = area.left() + area.width() - x
            side = 'right'
        elif abs(view.x() + width - owner.x()) <= 24:
            available = owner.x() - area.left()
            side = 'left'
        else:
            return
        # 小屏上主窗口两侧常常没有完整的 360px 宽，吸附时收窄到剩余宽度，
        # 再与主窗口顶对齐、同高。小于 240px 的窄条不吸附。
        if available < 240:
            return
        width = min(width, available)
        if side == 'left':
            x = owner.x() - width
        height = min(owner.height(), area.height())
        y = max(area.top(), min(owner.y(), area.top() + area.height() - height))
        from PySide6.QtCore import QRect
        view.setGeometry(self._safe_floating_geometry(QRect(x, y, width, height)))
        view.raise_()

    def _clamp_floating_window(self):
        view = self._floating_window
        if view is None:
            return
        screen = QGuiApplication.screenAt(view.geometry().center()) or self.main.screen()
        if screen is None:
            return
        area = screen.availableGeometry()
        width = min(view.width(), area.width())
        height = min(view.height(), area.height())
        x = min(max(area.left(), view.x()), area.left() + area.width() - width)
        y = min(max(area.top(), view.y()), area.top() + area.height() - height)
        if (x, y, width, height) != (view.x(), view.y(), view.width(), view.height()):
            from PySide6.QtCore import QRect
            view.setGeometry(self._safe_floating_geometry(QRect(x, y, width, height)))

    def _ensure_floating_window(self):
        if self._floating_window is not None:
            return
        from PySide6.QtQml import QQmlComponent, QQmlEngine
        from PySide6.QtQuick import QQuickView
        app = QGuiApplication.instance()
        engine = getattr(app, "_workspace_engine", None)
        if engine is None:
            engine = app._workspace_engine = QQmlEngine(app)
        view = QQuickView(engine, None)
        flags = Qt.WindowType.Tool
        if not self._is_wayland():
            flags |= Qt.WindowType.FramelessWindowHint
        view.setFlags(flags)
        view.setTitle(t("AI 助手"))
        view.setColor(QColor(Qt.GlobalColor.transparent))
        view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
        if self.main is not None and self.main.screen() is not None:
            view.setScreen(self.main.screen())
        component = QQmlComponent(engine, view)
        url = QUrl("qrc:/amcl/ai-floating-host.qml")
        component.setData(b"import QtQuick\nItem {}", url)
        host = component.create()
        if host is None:
            raise RuntimeError("\n".join(error.toString() for error in component.errors()))
        view.setContent(url, component, host)
        view.widthChanged.connect(self._floating_view_resized)
        view.heightChanged.connect(self._floating_view_resized)
        self._floating_component = component
        self._floating_host = host
        self._floating_window = view
        view.xChanged.connect(self._floating_view_moved)
        view.yChanged.connect(self._floating_view_moved)
        if getattr(self, "_floating_wallpaper", None) is None:
            from launcher_app.ui.workspace.panel_wallpaper import WallpaperLayer
            self._floating_wallpaper = WallpaperLayer(view)

    def _floating_view_resized(self, *_args):
        if self._floating and self._floating_window is not None:
            root = self.rootObject()
            root.setWidth(self._floating_window.width())
            root.setHeight(self._floating_window.height())
        self._update_floating_window_mask()
        self._sync_wallpaper_view()

    def _floating_view_moved(self, *_args):
        self._sync_wallpaper_view()

    def _sync_wallpaper_view(self):
        """Show the same wallpaper slice behind the floating or focused chat.

        The slice follows the window's offset relative to the main window,
        clamped independently per axis so crossing an edge stops further
        sampling along that axis instead of revealing empty pixels.
        """
        layer = getattr(self, "_floating_wallpaper", None)
        root = self.rootObject()
        if root is None:
            return
        if layer is None:
            window = self._floating_window if self._floating else root.window()
            if window is None:
                return
            from launcher_app.ui.workspace.panel_wallpaper import WallpaperLayer
            layer = self._floating_wallpaper = WallpaperLayer(window)
        scaled = getattr(self.main, "_wallpaper_scaled", None)
        if scaled is None or scaled.isNull():
            layer.clear()
            return
        from PySide6.QtCore import QPoint, QPointF, QRect, QSize
        owner = self.main.geometry()
        if self._floating and self._floating_window is not None:
            view = self._floating_window
            parent = view.contentItem()
            if layer.parentItem() is not parent:
                layer.setParentItem(parent)
            rect = view.geometry()
            size = view.size()
        else:
            parent = root.parentItem()
            window = root.window()
            if parent is None or window is None:
                return
            if layer.parentItem() is not parent:
                layer.setParentItem(parent)
            top_left = window.mapToGlobal(
                root.mapToScene(QPointF(0, 0)).toPoint())
            rect = QRect(top_left, QSize(max(1, round(root.width())),
                                         max(1, round(root.height()))))
            size = rect.size()
        dx = max(0, min(rect.x() - owner.x(), max(0, owner.width() - rect.width())))
        dy = max(0, min(rect.y() - owner.y(), max(0, owner.height() - rect.height())))
        ox = int(getattr(self.main, "_wallpaper_ox", 0) or 0)
        oy = int(getattr(self.main, "_wallpaper_oy", 0) or 0)
        mask = getattr(self.main, "_wallpaper_mask", 0.6)
        layer.set_frame(scaled, QPoint(ox + dx, oy + dy), size, mask, False)

    def _update_floating_window_mask(self):
        """Round the frameless floating window like the 14px main window."""
        view = self._floating_window
        if view is None:
            return
        from PySide6.QtGui import QRegion
        width, height, radius = view.width(), view.height(), 14
        if width < 2 * radius or height < 2 * radius:
            view.setMask(QRegion())
            return
        region = QRegion(0, radius, width, height - 2 * radius)
        region |= QRegion(radius, 0, width - 2 * radius, height)
        for x in (0, width - 2 * radius):
            for y in (0, height - 2 * radius):
                region |= QRegion(x, y, 2 * radius, 2 * radius,
                                  QRegion.RegionType.Ellipse)
        view.setMask(region)

    def _stop_floating_window_animation(self):
        animation = getattr(self, "_window_animation", None)
        self._window_animation = None
        if animation is not None:
            try:
                animation.stop()
                animation.deleteLater()
            except RuntimeError:
                pass
        root = self.rootObject()
        if root is not None:
            root.setProperty("opacity", 1.0)
            root.setProperty("scale", 1.0)

    def _finish_floating_window_animation(self, group, opening):
        if getattr(self, "_window_animation", None) is not group:
            return
        self._window_animation = None
        root = self.rootObject()
        if root is not None:
            root.setProperty("opacity", 1.0)
            root.setProperty("scale", 1.0)
        try:
            group.deleteLater()
        except RuntimeError:
            pass
        if (not opening and not self._visible and self._floating
                and self._floating_window is not None):
            self._floating_window.setVisible(False)

    def animate_floating_open(self):
        """Fade/scale the floating chat in without reflowing the main page."""
        root = self.rootObject()
        view = self._floating_window
        if (not self._floating or view is None or root is None
                or not view.isVisible() or not self._visible):
            return
        from launcher_app.ui.ui_anim import is_animations_enabled
        self._stop_floating_window_animation()
        if not is_animations_enabled():
            return
        from PySide6.QtCore import QEasingCurve, QParallelAnimationGroup, QPropertyAnimation
        root.setProperty("transformOrigin", 4)  # Item.Center
        root.setProperty("opacity", 0.0)
        root.setProperty("scale", 0.955)
        group = QParallelAnimationGroup(self)
        for name, start, end, duration in (
                (b"opacity", 0.0, 1.0, 170),
                (b"scale", 0.955, 1.0, 200)):
            animation = QPropertyAnimation(root, name, group)
            animation.setDuration(duration)
            animation.setStartValue(start)
            animation.setEndValue(end)
            animation.setEasingCurve(QEasingCurve.Type.OutCubic)
            group.addAnimation(animation)
        self._window_animation = group
        group.finished.connect(
            lambda group=group: self._finish_floating_window_animation(group, True))
        group.start()

    def animate_floating_hide(self):
        """Retract the floating chat with the reverse animation."""
        root = self.rootObject()
        view = self._floating_window
        if (not self._floating or view is None or root is None
                or not self._visible or not view.isVisible()):
            self.hide()
            return
        from launcher_app.ui.ui_anim import is_animations_enabled
        if not is_animations_enabled():
            self.hide()
            return
        self._stop_floating_window_animation()
        # The logical state flips now; only the visual hides when animation ends.
        self._visible = False
        self.visibilityChanged.emit(False)
        from PySide6.QtCore import QEasingCurve, QParallelAnimationGroup, QPropertyAnimation
        root.setProperty("transformOrigin", 4)
        group = QParallelAnimationGroup(self)
        for name, start, end, duration in (
                (b"opacity", 1.0, 0.0, 150),
                (b"scale", 1.0, 0.955, 170)):
            animation = QPropertyAnimation(root, name, group)
            animation.setDuration(duration)
            animation.setStartValue(start)
            animation.setEndValue(end)
            animation.setEasingCurve(QEasingCurve.Type.InCubic)
            group.addAnimation(animation)
        self._window_animation = group
        group.finished.connect(
            lambda group=group: self._finish_floating_window_animation(group, False))
        group.start()

    def _default_floating_geometry(self):
        from PySide6.QtCore import QRect
        owner = self.main.geometry()
        owner_width = max(1, owner.width())
        owner_height = max(1, owner.height())
        # Keep the first floating geometry relative to the actual main window.
        # Screen.availableGeometry() can contain odd HDR / virtual-desktop
        # coordinates (e.g. 17k logical x on a 200% display); using that as the
        # initial position produces an out-of-range QWindowsWindow::setGeometry.
        width = max(320, int(self._docked_width or 360))
        width = min(width, owner_width - 32) if owner_width > 352 else min(width, owner_width)
        height = min(680, max(300, owner_height - 80))
        x = owner.x() + max(0, owner_width - width - 24)
        y = owner.y() + max(0, min(56, owner_height - height - 16))
        return self._safe_floating_geometry(QRect(x, y, width, height))

    def _safe_floating_geometry(self, geometry):
        """Keep a QWindow target inside the signed Windows coordinate range.

        On high-DPI screens Qt passes geometry to Windows multiplied by the
        device pixel ratio.  A QScreen/owner on a remote desktop can have
        logical coordinates whose doubled native value exceeds 32767; Windows
        then clamps the window to +32767 and logs QWindowsWindow::setGeometry.
        Clamp in logical pixels according to the actual screen ratio instead.
        """
        from PySide6.QtCore import QRect
        ratio = 1.0
        screen = self.main.screen() if self.main is not None else None
        if screen is not None:
            try:
                ratio = max(1.0, float(screen.devicePixelRatio()))
            except (AttributeError, TypeError, ValueError):
                ratio = 1.0
        limit = max(1, int(32767 / ratio) - 1)
        width = max(1, geometry.width())
        height = max(1, geometry.height())
        # The whole frame, not just its origin, has to stay inside the signed
        # 16-bit rectangle; an x at the limit still overflows by the width.
        x = min(max(-limit, geometry.x()), max(-limit, limit - width + 1))
        y = min(max(-limit, geometry.y()), max(-limit, limit - height + 1))
        return QRect(x, y, width, height)

    def _float_window(self):
        self._ensure_floating_window()
        view = self._floating_window
        root = self.rootObject()
        if self._floating_docked_parent is None:
            self._floating_docked_parent = root.parentItem()
        from PySide6.QtQml import QQmlExpression, QQmlEngine
        expression = QQmlExpression(QQmlEngine.contextForObject(root), root, "anchors.fill = undefined")
        expression.evaluate()
        root.setParentItem(view.contentItem())
        self._floating = True
        geometry = self._safe_floating_geometry(
            self._floating_geometry or self._default_floating_geometry())
        view.setGeometry(geometry)
        self._update_floating_window_mask()
        root.setProperty("windowChrome", True)
        self._scene_header_current(self.tabs.currentIndex())
        self._update_scene_header_floating()
        if self._scene_tasks is not None:
            self._scene_tasks.setProperty("visible", True)
        if self._shell is not None:
            self._shell.set_side_panel(False, self._docked_width)
        root.setWidth(view.width())
        root.setHeight(view.height())
        if self._visible:
            view.show()
        try:
            if self.main.windowHandle() is not None:
                view.setTransientParent(self.main.windowHandle())
        except (AttributeError, TypeError):
            pass
        self._sync_wallpaper_view()

    def _dock_window(self):
        root = self.rootObject()
        view = self._floating_window
        self._floating = False
        if view is not None:
            self._floating_geometry = self._safe_floating_geometry(view.geometry())
            view.hide()
        parent = self._floating_docked_parent
        if parent is not None:
            root.setParentItem(parent)
            from PySide6.QtQml import QQmlExpression, QQmlEngine
            expression = QQmlExpression(QQmlEngine.contextForObject(root), root, "anchors.fill = parent")
            expression.evaluate()
        root.setProperty("windowChrome", True)
        if self._shell is not None:
            self._shell.set_side_panel(self._visible, self._docked_width)
        if self._scene_tasks is not None:
            self._scene_tasks.setProperty("visible", True)
        self._floating_drag_origin = None
        self._floating_drag_offset = None
        self._floating_drag_cursor = None
        self._floating_drag_touch = False
        self._update_scene_header_floating()
        self._sync_wallpaper_view()

    def isVisible(self):
        return bool(self._visible)

    def isHidden(self):
        return not self._visible

    def setVisible(self, visible):
        visible = bool(visible)
        changed = visible != self._visible
        self._visible = visible
        if self._floating and self._floating_window is not None:
            self._floating_window.setVisible(visible)
        elif self._shell is not None:
            self._shell.set_side_panel(visible, self._docked_width)
        if changed:
            self.visibilityChanged.emit(visible)

    def show(self):
        self.setVisible(True)

    def hide(self):
        self.setVisible(False)

    def set_docked_width(self, width):
        self._docked_width = max(0, int(width))
        if self._shell is not None and self._visible:
            self._shell.set_side_panel(True, self._docked_width)

    def isFloating(self):
        return bool(self._floating)

    def setFloating(self, floating):
        floating = bool(floating)
        if floating == self.isFloating():
            return
        if self._shell is None:
            if floating:
                self.show()
            return
        if floating:
            self._float_window()
        else:
            self._dock_window()
        self.topLevelChanged.emit(floating)

    def width(self):
        if self._floating and self._floating_window is not None:
            return self._floating_window.width()
        return self._docked_width

    def geometry(self):
        from PySide6.QtCore import QRect
        if self._floating and self._floating_window is not None:
            return self._floating_window.geometry()
        return QRect(0, 0, self._docked_width, self.height() if hasattr(self, "height") else 0)

    def setGeometry(self, *args):
        if not self._floating or self._floating_window is None:
            return
        if len(args) == 1:
            self._floating_window.setGeometry(self._safe_floating_geometry(args[0]))
        elif len(args) == 4:
            from PySide6.QtCore import QRect
            self._floating_window.setGeometry(
                self._safe_floating_geometry(QRect(args[0], args[1], args[2], args[3])))

    def raise_(self):
        if self._floating and self._floating_window is not None:
            self._floating_window.raise_()

    def activateWindow(self):
        if self._floating and self._floating_window is not None:
            self._floating_window.requestActivate()

    def isActiveWindow(self):
        return bool(self._floating and self._floating_window is not None
                    and self._floating_window.isActive())
