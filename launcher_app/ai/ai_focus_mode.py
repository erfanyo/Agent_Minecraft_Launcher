"""Account, instance and archived conversation navigation for the AI workspace."""
from PySide6.QtCore import QObject, QPoint, QSize, Qt, Signal

from launcher_app.core.i18n import t
from launcher_app.ui.workspace.panel_wallpaper import WallpaperLayer
from launcher_app.ui.version_home import AccountSurfaceController


def _sidebar_properties():
    return {
        "accountLabels": AccountSurfaceController.account_labels(),
        "sessionLabels": {"heading": t("实例与会话"), "create": t("＋ 新会话"), "save": t("保存当前会话")},
    }


class AIFocusSidebarController:
    def _live_wallpaper(self, *, create=True):
        from shiboken6 import isValid
        layer = getattr(self, "wallpaper", None)
        if layer is not None and isValid(layer):
            return layer
        if not create or self.quickWindow() is None:
            return None
        self.wallpaper = WallpaperLayer(self._view_host)
        return self.wallpaper

    def set_shared_view(self, pixmap, x, y, mask):
        if pixmap is None or pixmap.isNull():
            self.clear()
            return
        layer = self._live_wallpaper()
        if layer is None:
            return
        pos = QPoint(max(0, min(x, pixmap.width() - self.width())),
                     max(0, min(y, pixmap.height() - self.height())))
        layer.set_frame(pixmap, pos, self.size(), mask)

    def clear(self):
        layer = self._live_wallpaper(create=False)
        if layer is not None:
            layer.clear()

    def set_launch_state(self, state: str):
        self._launch_state = state
        inst = self.launcher.home_panel.current_instance()
        labels = {"idle": "启动游戏", "starting": "启动中…",
                  "success": "✓ 启动成功", "failed": "启动失败 · 重试"}
        view = self.sessions
        view.setProperty("launchText", t(labels.get(state, labels["idle"])))
        view.setProperty("currentKey", (inst or {}).get("id", ""))
        view.setProperty("canLaunch", state in ("idle", "failed") and inst is not None)

    def refresh_from_home(self):
        self.refresh()
        self.refresh_sessions()

    def refresh_sessions(self):
        import launcher_app.ai.chat_archive as chat_archive
        groups = {}
        rows = []
        source = self.launcher.instance_list
        for index in range(source.count()):
            item = source.item(index)
            data = item.data(Qt.ItemDataRole.UserRole) or {}
            instance_id = data.get("id")
            if instance_id:
                # The sidebar is a name list; omit the home list's
                # "display  (loader ← version)" annotation.
                groups[instance_id] = [{"kind": "instance", "key": instance_id,
                                        "title": data.get("name") or item.text(), "nested": False}]
        dock = getattr(self.launcher, "ai_dock", None)
        if dock is not None:
            first = next((entry.text for entry in dock._entries if entry.kind in ("user", "amcl")), "")
            if first:
                key = getattr(dock, "_session_instance_id", "")
                groups.get(key, rows).append({"kind": "current", "key": "",
                                              "title": first[:32], "nested": key in groups})
        for session in chat_archive.list_sessions():
            key = session.get("instance_id")
            groups.get(key, rows).append({"kind": "session", "key": session["path"],
                                          "title": session["title"], "nested": key in groups})
        self._rows = [row for group in groups.values() for row in group] + rows
        display = [dict(row, key=row["key"] if row["kind"] == "instance" else "")
                   for row in self._rows]
        self.sessions.setProperty("sessions", display)
        self.set_launch_state(self._launch_state)

    def _activate_item(self, index):
        if not 0 <= index < len(self._rows):
            return
        row = self._rows[index]
        if row["kind"] == "session":
            self.launcher.ai_dock.load_session_path(row["key"])
        elif row["kind"] == "instance":
            self._select_instance(row["key"])

    def _instance_context_menu(self, index, x, y):
        if 0 <= index < len(self._rows) and self._rows[index]["kind"] == "instance":
            self._select_instance(self._rows[index]["key"])
            inst = self.launcher.home_panel.current_instance()
            if inst:
                self._menu_instance = inst
                entries = self.launcher._instance_menu_entries(inst)
                self.sessions.openInstanceMenu(entries, x, y)

    def _on_instance_command(self, key):
        inst = getattr(self, "_menu_instance", None)
        if inst is not None:
            self.launcher._on_instance_menu_command(inst, key)

    def _save_session(self):
        if self.launcher.ai_dock.save_current_session(show_feedback=True):
            self.refresh_sessions()

    def _new_session(self):
        if self.launcher.ai_dock.new_session():
            self.launcher.instance_list.setCurrentRow(-1)
            self.refresh_sessions()

    def _select_instance(self, instance_id):
        source = self.launcher.instance_list
        for index in range(source.count()):
            original = source.item(index)
            if (original.data(Qt.ItemDataRole.UserRole) or {}).get('id') == instance_id:
                source.setCurrentItem(original)
                self.set_launch_state(self._launch_state)
                return


def _bind_ai_sidebar(controller, root, launcher, view_host, host=None):
    controller.host = host if host is not None else view_host
    controller.launcher = launcher
    controller._root = root
    controller._view_host = view_host
    controller.bind_account(root.findChild(QObject, "sidebarAccount"))
    controller.wallpaper = (None if getattr(controller, "_embedded_wallpaper", False)
                            else WallpaperLayer(view_host))
    controller.changed.connect(launcher._on_login_changed)
    controller.sessions = root.findChild(QObject, "sidebarSessions")
    view = controller.sessions
    view.create.connect(controller._new_session)
    view.save.connect(controller._save_session)
    view.activate.connect(controller._activate_item)
    view.showMenu.connect(controller._instance_context_menu)
    view.instanceCommand.connect(controller._on_instance_command)
    view.launch.connect(
        lambda: launcher.launch_selected_instance(launcher.home_panel.current_instance()))
    launcher.instance_list.currentItemChanged.connect(
        lambda *_: controller.set_launch_state(controller._launch_state))
    controller._launch_state = "idle"
    controller.refresh_sessions()


class AIFocusSidebarScene(AIFocusSidebarController, AccountSurfaceController, QObject):
    changed = Signal()
    open_settings_requested = Signal()
    _avatar_ready = Signal(str, bytes)
    _embedded_wallpaper = True

    def __init__(self, host, root, view_host, launcher):
        super().__init__(host)
        _bind_ai_sidebar(self, root, launcher, view_host, host)

    def rootObject(self):
        return self._root

    def quickWindow(self):
        return self._view_host.quickWindow()

    def _live_wallpaper(self, *, create=True):
        return None

    def width(self):
        return int(self._root.property("width") or self._view_host.width())

    def height(self):
        return int(self._root.property("height") or self._view_host.height())

    def size(self):
        return QSize(self.width(), self.height())


def __getattr__(name):
    if name != "AIFocusSidebar":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.version_home import AccountSurface

    class AIFocusSidebar(AIFocusSidebarController, AccountSurface):
        def __init__(self, launcher):
            super().__init__("AiSidebar.qml", _sidebar_properties(), launcher)
            _bind_ai_sidebar(self, self.rootObject(), launcher, self, self)
            self.setMinimumWidth(220)
            self.setMaximumWidth(300)
    globals()["AIFocusSidebar"] = AIFocusSidebar
    return AIFocusSidebar
