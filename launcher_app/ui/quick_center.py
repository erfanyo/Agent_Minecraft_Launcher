"""Shared Python models for single-scene Quick centers (settings, server details).

A center's QML root owns the sidebar ``Navigation`` and page items. This module
keeps the old ``shell.menu`` / ``shell.stack`` surface so callers and tests can
switch sections by index or label while pages are created inside one scene.
"""
from PySide6.QtCore import QObject, Signal


class PageHandle:
    """Adapter for a page created inside a shared Quick scene."""

    def __init__(self, root, host=None):
        self._root = root
        self._host = host

    def rootObject(self):
        return self._root

    def setProperty(self, name, value):
        return self._root.setProperty(name, value)

    def property(self, name):
        return self._root.property(name)

    def isVisible(self):
        return bool(self._root.property("visible"))

    def window(self):
        return self._host.window() if self._host is not None else self._root.window()

    def parentWidget(self):
        return self._host

    def deleteLater(self):
        """Compatibility for callers that used to clean up a standalone QuickSurface."""
        return self._root.deleteLater()


class HintProxy:
    """Update a QML footer/status hint where the old QLabel setText used to go."""

    def __init__(self, root, prop="hint"):
        self._root = root
        self._prop = prop
        self._text = ""

    def setText(self, text):
        self._text = str(text)
        self._root.setProperty(self._prop, self._text)

    def text(self):
        return self._text


class ScenePage:
    """Descriptor for a page that creates its QML root inside a shared scene.

    ``bind(scene, host)`` runs after the root exists and may return a controller
    whose lifetime follows the page root.
    """

    def __init__(self, component, properties, bind=None):
        self.component = component
        self.properties = properties
        self.bind = bind

    def create(self, create_page, host):
        page = create_page(self.component, self.properties)
        controller = self.bind(page.rootObject(), host) if self.bind else None
        return page, controller


class QuickCenterMenu(QObject):
    """Headless counterpart of the sidebar Navigation component."""

    itemClicked = Signal(int)
    groupToggled = Signal(str, bool)

    def __init__(self, root, surface):
        super().__init__(surface)
        self._root = root
        self._surface = surface
        self._entries = []
        self._current = -1
        self._groups = {}
        self._membership = {}
        self._group_routes = {}

    def _sync(self):
        visible = [row for row in self._entries if self.item_visible(row["route"])]
        self._root.setProperty("entries", visible)
        self._root.setProperty("active", self._current)

    def item_visible(self, index):
        group = self.group_of(index)
        return group is None or self.is_group_open(group)

    def add_item(self, label, icon=None, icon_size=18):
        index = len(self._entries)
        source = ""
        if isinstance(icon, str) and any(ord(ch) > 0xffff for ch in icon):
            label = icon + " " + label
        elif icon:
            try:
                from PySide6.QtCore import QBuffer, QIODevice
                from PySide6.QtGui import QIcon
                from launcher_app.ui.theme_icon import theme_icon
                image = icon if isinstance(icon, QIcon) else theme_icon(icon, icon_size)
                if not image.isNull():
                    buf = QBuffer()
                    buf.open(QIODevice.OpenModeFlag.WriteOnly)
                    image.pixmap(icon_size * 2).save(buf, "PNG")
                    source = "data:image/png;base64," + bytes(buf.data().toBase64()).decode("ascii")
            except Exception:
                source = ""
        self._entries.append({"route": index, "label": label, "iconUrl": source})
        self._sync()
        return index

    def add_group(self, group_id, label, *, open_state=False, icon=None, icon_size=18):
        index = self.add_item(self._group_text(label, open_state), icon, icon_size)
        self._groups[group_id] = {"index": index, "label": label,
                                  "open": open_state, "members": []}
        self._group_routes[index] = group_id
        return index

    @staticmethod
    def _group_text(label, opened):
        return ("▼ " if opened else "▶ ") + label

    def set_entry_hint(self, index, hint):
        self._entries[index]["hint"] = hint
        self._sync()

    def add_group_item(self, group_id, label, icon=None, icon_size=18):
        group = self._groups[group_id]
        index = self.add_item(label, icon, icon_size)
        group["members"].append(index)
        self._membership[index] = group_id
        self._sync()
        return index

    def toggle_group(self, group_id, opened=None):
        group = self._groups[group_id]
        state = not group["open"] if opened is None else bool(opened)
        opening = state and not group["open"]
        group["open"] = state
        self._entries[group["index"]]["label"] = self._group_text(group["label"], state)
        self._sync()
        if opening:
            self._root.setProperty("openingRoutes", group["members"])
            if self._surface.isVisible():
                self._root.enterGroup()
        self.groupToggled.emit(group_id, state)

    def group_of(self, index):
        return self._membership.get(index)

    def group_header_of(self, index):
        return self._group_routes.get(index)

    def group_members(self, group_id):
        return list(self._groups.get(group_id, {}).get("members", []))

    def is_group_open(self, group_id):
        return bool(self._groups.get(group_id, {}).get("open"))

    def select(self, index):
        if self._current == index or not 0 <= index < self.count():
            return
        self._current = index
        self._root.setProperty("active", index)
        self.itemClicked.emit(index)

    def current(self):
        return self._current

    def entries(self):
        return [dict(row) for row in self._entries]

    def items(self):
        return [row["label"] for row in self._entries]

    def count(self):
        return len(self._entries)

    def rootObject(self):
        for name in ("resourceMenu", "settingsMenu", "onlineMenu", "instanceMenu", "serverMenu"):
            item = self._root.findChild(QObject, name)
            if item is not None:
                return item
        return self._root


class QuickCenterStack(QObject):
    """QStackedWidget-shaped facade for existing callers and tests."""

    def __init__(self, shell):
        super().__init__(shell)
        self._shell = shell

    def count(self):
        return len(self._shell._items)

    def indexOf(self, page):
        try:
            return self._shell._items.index(page)
        except ValueError:
            return -1

    def widget(self, index):
        if 0 <= index < len(self._shell._items):
            return self._shell._items[index]
        return None

    def currentIndex(self):
        return self._shell.current_index()

    def currentWidget(self):
        return self.widget(self.currentIndex())


class QuickCenterShell(QObject):
    """Section registry + lazy page creation for one shared Quick scene."""

    def __init__(self, root, surface, *, host):
        super().__init__(host)
        self.root = root
        self.surface = surface
        self.host = host
        self._items = []
        self._lazy = {}
        self._current = -1
        self.menu = QuickCenterMenu(root, surface)
        self.stack = QuickCenterStack(self)
        self.menu.itemClicked.connect(self._show)
        root.chosen.connect(self._on_chosen)

    def detach(self):
        """Release signal connections before rebuilding the center in place."""
        try:
            self.root.chosen.disconnect(self._on_chosen)
        except (RuntimeError, TypeError):
            pass
        try:
            self.menu.itemClicked.disconnect(self._show)
        except (RuntimeError, TypeError):
            pass

    def add_section(self, label, build_fn, *, lazy=False, icon=None):
        idx = self.menu.add_item(label, icon)
        self._register(idx, build_fn, lazy)
        return idx

    def add_section_group(self, group_id, label, *, open_state=False):
        idx = self.menu.add_group(group_id, label, open_state=open_state)
        self._items.append(None)
        return idx

    def add_grouped_section(self, group_id, label, build_fn, *, lazy=False, icon=None):
        idx = self.menu.add_group_item(group_id, label, icon)
        self._register(idx, build_fn, lazy)
        return idx

    def _register(self, idx, build_fn, lazy):
        while len(self._items) < idx:
            self._items.append(None)
        if lazy:
            self._items.append(None)
            self._lazy[idx] = build_fn
        else:
            self._items.append(build_fn())

    def _on_chosen(self, route):
        group_id = self.menu.group_header_of(route)
        if group_id is not None:
            self.menu.toggle_group(group_id)
            return
        self.menu.select(route)

    def _ensure_built(self, row):
        builder = self._lazy.pop(row, None)
        if builder is not None:
            self._items[row] = builder()

    def _item_for(self, handle):
        if handle is None:
            return None
        root_method = getattr(handle, "rootObject", None)
        return root_method() if callable(root_method) else None

    def _show(self, row):
        if not 0 <= row < len(self._items):
            return
        self._ensure_built(row)
        group = self.menu.group_of(row)
        if group is not None and not self.menu.is_group_open(group):
            self.menu.toggle_group(group, True)
        previous = self._current
        self._current = row
        handle = self._items[row]
        item = self._item_for(handle)
        self.root.showPage(item)
        if item is None and handle is not None and hasattr(handle, "open"):
            handle.open()
        if previous != row:
            self.root.reveal()
        on_show = getattr(self, "on_show", None)
        if on_show is not None:
            on_show(row, handle)

    def switch_to(self, idx):
        if 0 <= idx < self.menu.count():
            self.menu.select(idx)

    def switch_by_label(self, label):
        for i, it in enumerate(self.menu.items()):
            if it == label or label in it:
                self.switch_to(i)
                return True
        return False

    def current_index(self):
        return self._current
