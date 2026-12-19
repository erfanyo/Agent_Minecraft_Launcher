"""Shared-scene page host for the single-QML MainWindow shell."""
from PySide6.QtCore import QObject, Signal

from launcher_app.core.i18n import t
from launcher_app.ui.workspace.workspace_shell import WorkspaceShell

AI, ONLINE, SETTINGS = -2, -3, -4


class ShellPageHost(QObject):
    """WorkspaceTabs-compatible host when MainWindow itself is the shared shell."""

    currentChanged = Signal(int)

    def __init__(self, shell: WorkspaceShell):
        super().__init__(shell)
        self.shell = shell
        self._entries = []
        self._labels = {}
        self._current = -1
        self._max_width = 16777215

    def add_scene_page(self, page, name: str, label: str, *, nav: bool = True):
        self._entries.append(("scene", page, name))
        if nav:
            self._labels[page] = label
        if self._current < 0:
            self.setCurrentIndex(0)
        return len(self._entries) - 1

    def add_inline_page(self, item, name: str, label: str, *, nav: bool = True):
        self._entries.append(("inline", item, name))
        if nav:
            self._labels[item] = label
        if self._current < 0:
            self.setCurrentIndex(0)
        return len(self._entries) - 1

    def addTab(self, page, label):
        raise TypeError("2.0 主标签只接受 QML 页面: 请用 add_scene_page/add_inline_page")

    def addWidget(self, page):
        raise TypeError("2.0 主标签只接受 QML 页面: 请用 add_scene_page/add_inline_page")

    def count(self):
        return len(self._entries)

    def indexOf(self, page):
        for index, (_, entry, _name) in enumerate(self._entries):
            if entry is page:
                return index
        return -1

    def widget(self, index):
        if 0 <= index < len(self._entries):
            return self._entries[index][1]
        return None

    def currentIndex(self):
        return self._current

    def currentWidget(self):
        return self.widget(self._current)

    def setCurrentIndex(self, index):
        if not 0 <= index < len(self._entries) or index == self._current:
            return
        self._current = index
        kind, page, name = self._entries[index]
        if kind == "scene":
            self.shell.show_page_by_name(name)
        elif kind == "inline":
            self.shell.show_page(page)
        else:
            return
        self.currentChanged.emit(index)

    def setCurrentWidget(self, page):
        index = self.indexOf(page)
        if index >= 0:
            self.setCurrentIndex(index)

    def is_workspace_page(self, page):
        return page in self._labels

    def tabText(self, index):
        return self._labels.get(self.widget(index), "")

    def setTabText(self, index, text):
        page = self.widget(index)
        if page is not None:
            self._labels[page] = text
            self.sync_navigation()

    def setMaximumWidth(self, width):
        self._max_width = width

    def maximumWidth(self):
        return self._max_width

    def attach_navigation(self, title_bar, window):
        self._window = window
        self.navigation = title_bar
        self.navigation.rootObject().chosen.connect(self.navigate)
        window.online_center.connectionChanged.connect(self.sync_navigation)
        self.currentChanged.connect(self.sync_navigation)
        self.sync_navigation()

    def navigate(self, route):
        window = self._window
        if route == ONLINE:
            route = self.indexOf(window.online_center)
        if route == SETTINGS:
            window.open_settings()
            return
        if window._settings_open:
            window._close_settings()
        if route == AI:
            if not window._ai_focus_mode:
                window._toggle_ai_focus_mode()
        elif 0 <= route < self.count():
            if window._ai_focus_mode:
                window._toggle_ai_focus_mode()
            if self.widget(route) in window.detail_pages:
                window._sync_details_tab()
                return
            self.setCurrentIndex(route)

    def sync_navigation(self, *_):
        if not hasattr(self, "navigation"):
            return
        window = self._window
        entries = [{"route": i, "label": self.tabText(i)} for i in range(self.count())
                   if self.widget(i) in self._labels and self.widget(i) not in window.detail_pages]
        for entry in entries:
            if self.widget(entry["route"]) is window.online_center:
                entry["connected"] = window.online_center.connected
        entries.append({"route": SETTINGS, "label": t("设置")})
        root = self.navigation.rootObject()
        if getattr(self, "_entries_cache", None) != entries:
            root.setProperty("entries", entries)
            self._entries_cache = entries
        active = SETTINGS if window._settings_open else AI if window._ai_focus_mode else self.currentIndex()
        if active >= 0 and self.widget(active) in window.detail_pages:
            active = window._my_inst_tab_idx
        root.setProperty("active", active)
