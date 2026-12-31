"""Test-only legacy QWidget AIChatDock shell moved out of production code."""
from PySide6.QtCore import QObject, QTimer, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QDockWidget, QVBoxLayout, QWidget

from launcher_app.core.i18n import t
from launcher_app.ai.assistant import AIChatController, _ChatInput, _bind_ai_chat


class _DockHeader(QObject):
    """Control the in-scene tabs, window buttons and floating-panel dragging."""

    def __init__(self, dock, tabs, view):
        super().__init__(dock)
        self.dock = dock
        self.tabs = tabs
        self.view = view
        self._system_move_active = False
        self._drag_offset = None
        nav = tabs.findChild(QObject, "windowTabs")
        if nav is None:
            raise RuntimeError("AiTranscript.qml is missing windowTabs")
        self.nav = nav
        nav.setProperty("labels", {
            "chat": t("聊天"), "archive": t("记录/归档"), "tasks": t("任务和状态"), "mode": t("AI 模式"),
            "back": t("常规模式"),
            "skills": t("技能与 MCP"), "skillsTip": t("管理 AI 技能、MCP、运行辅助和实验性工作流"),
            "pin": t("窗口置顶"), "unpin": t("取消置顶"), "attach": t("贴到主窗口外侧"),
            "close": t("隐藏 AI 助手"),
        })
        (self.chat_button, self.archive_button, self.tasks_button,
         self.mode_button, self.skills_button) = (
            nav.findChild(QObject, key) for key in ("chat", "windowArchive", "tasks", "mode", "skills"))
        self.chat_button.clicked.connect(lambda: tabs.setCurrentIndex(0))
        self.archive_button.clicked.connect(lambda: tabs.setCurrentIndex(1))
        ai_tab = nav.findChild(QObject, "aiTab")
        if ai_tab is not None:
            ai_tab.clicked.connect(lambda: tabs.setCurrentIndex(0))
        self.drag_handle = nav.findChild(QObject, "dragHandle")
        nav.dragStarted.connect(self._begin_drag)
        nav.dragMoved.connect(self._move_drag)
        nav.dragFinished.connect(self._finish_drag)
        nav.dragCancelled.connect(self._reset_drag)
        nav.attachRequested.connect(self._attach_outside)
        self.controls = nav.findChild(QObject, "windowActions")
        self.controls.requested.connect(self._window_action)
        from launcher_app.ui.outside_snap import OutsideSnap
        self.snap = OutsideSnap(dock)
        tabs.currentChanged.connect(self.refresh_theme)
        self.refresh_theme()
        self.update_floating_state(dock.isFloating())

    def rootObject(self):
        return self.nav

    def height(self):
        return int(self.nav.property("height") or 0)

    def setToolTip(self, text):
        self.nav.setProperty("dragTip", text)

    def refresh_theme(self, *_args):
        self.nav.setProperty("current", self.tabs.currentIndex())

    def update_floating_state(self, floating):
        self.setToolTip(t("拖动手柄，将聊天窗贴到主窗口左侧或右侧") if floating else "")
        self.nav.setProperty("floating", floating)
        actions = ["pin"] if floating else []
        if floating and not QGuiApplication.platformName().startswith("wayland"):
            actions.append("attach")
        self.controls.setProperty("actions", actions + ["close"])
        self.controls.setVisible(not getattr(self.dock, "_focus_mode", False))

    def _window_action(self, action):
        if action == "attach":
            self._attach_outside()
        elif action == "pin":
            from launcher_app.ui.anchored_window import set_window_pinned
            root = self.controls
            pinned = not root.property("pinned")
            if set_window_pinned(self.dock, pinned, keep_window_visible=True):
                root.setProperty("pinned", pinned)
        elif action == "close":
            QTimer.singleShot(0, self.dock, self.dock.close if self.dock.isFloating() else self.dock.hide)

    def _attach_outside(self):
        if not self.snap.attach(near_only=False):
            self.dock.setToolTip(t("主窗口两侧空间不足。请缩小主窗口，或把它向一侧移动。"))

    @staticmethod
    def _use_pointer_drag():
        return QGuiApplication.platformName() in ("xcb", "windows", "cocoa")

    def _reset_drag(self):
        self._drag_offset = None
        self._system_move_active = False

    def _begin_drag(self, position=None):
        self._reset_drag()
        if not self.dock.isFloating():
            return
        if self._use_pointer_drag():
            if position is not None:
                self._drag_offset = position.toPoint() - self.dock.pos()
        else:
            window = self.dock.windowHandle()
            self._system_move_active = bool(window and window.startSystemMove())

    def _move_drag(self, position):
        if self._drag_offset is not None:
            self.snap.side = None
            self.dock.move(position.toPoint() - self._drag_offset)
            sync_wallpaper = getattr(self.dock, "_sync_wallpaper_view", None)
            if sync_wallpaper:
                sync_wallpaper()

    def _finish_drag(self):
        attach = self._drag_offset is not None
        self._reset_drag()
        if attach:
            self.snap.attach()


class AIChatDock(AIChatController, QWidget):
    """Reusable chat pane with manual splitter docking and a native floating mode."""

    archive_changed = Signal()
    conversation_changed = Signal()
    topLevelChanged = Signal(bool)
    visibilityChanged = Signal(bool)

    def __init__(self, parent, settings: dict):
        super().__init__(parent)
        self.setWindowTitle("AI 助手")
        # The floating pane is the native top-level window. Quick children render
        # with alpha, so the host must not composite them onto an opaque backing.
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAutoFillBackground(False)
        self._dock_header = None
        self._floating = False
        self._features = QDockWidget.DockWidgetFeature.NoDockWidgetFeatures
        self._allowed_areas = Qt.DockWidgetArea.AllDockWidgetAreas
        self._widget = None
        self._docked_width = 360
        self.body_layout = QVBoxLayout(self)
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(0)
        self.main = parent
        self.settings = settings

        from launcher_app.ai.chat_workspace import ChatWorkspace
        self.history = ChatWorkspace()
        self.input = _ChatInput(self.history)
        _bind_ai_chat(self, parent, settings, self.history, self.input, floating_host=True)

        container = self.history
        # The QQuickView chat scene is wrapped for the QWidget body layout.
        self.setWidget(QWidget.createWindowContainer(container))
        self._container = container
        self._dock_header = _DockHeader(self, self.tabs, self.history)
        self._dock_header.skills_button.clicked.connect(self.open_skill_manager)
        self.topLevelChanged.connect(self._on_floating_changed)
        self.setMinimumWidth(280)
        self.setObjectName("AIChatDock")
        from launcher_app.ui.floating_resize import FloatingResizeFrame
        self._resize_frame = FloatingResizeFrame(self, self.history)
