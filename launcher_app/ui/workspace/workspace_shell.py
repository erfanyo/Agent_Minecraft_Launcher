"""One shared Quick workspace scene for pages migrating off the QWidget tab stack."""
import sys

from PySide6.QtCore import QPoint, Qt, QUrl, Signal
from PySide6.QtGui import QCursor, QGuiApplication

from .quick_window import QuickWindowSurface
from .quick_theme import QML_DIR, theme


class WorkspaceShell(QuickWindowSurface):
    """Host QML pages in one Quick surface; pages are real scene items, not child widgets."""

    page_changed = Signal(str)
    route_chosen = Signal(int)
    plugin_notice_decided = Signal(bool)
    _RESIZE_EDGES = {
        "tl": Qt.Edge.TopEdge | Qt.Edge.LeftEdge,
        "tr": Qt.Edge.TopEdge | Qt.Edge.RightEdge,
        "bl": Qt.Edge.BottomEdge | Qt.Edge.LeftEdge,
        "br": Qt.Edge.BottomEdge | Qt.Edge.RightEdge,
        "t": Qt.Edge.TopEdge,
        "b": Qt.Edge.BottomEdge,
        "l": Qt.Edge.LeftEdge,
        "r": Qt.Edge.RightEdge,
    }

    def __init__(self, parent=None):
        super().__init__("WorkspaceShell.qml", {"activeIndex": -1}, parent)
        self.surface = self
        self._root = self.rootObject()
        self.pages = {}
        self.side_pages = {}
        self.title_bar = None
        self.title_item = None
        self._current_name = ""
        self._preview_wallpaper = None
        self._preview_mask = 0.55
        self._preview_offset = QPoint(0, 0)
        self._root.pluginNoticeEnable.connect(
            lambda: self.plugin_notice_decided.emit(False))
        self._root.pluginNoticeLater.connect(
            lambda: self.plugin_notice_decided.emit(True))
        self._root.resizeStartRequested.connect(self.resizeStart)
        self._root.resizeMoveRequested.connect(self.resizeMove)
        self._root.resizeEndRequested.connect(self.resizeEnd)

    def create_page(self, component: str, properties: dict | None = None, *,
                    name: str | None = None, fill: bool = True):
        url = QUrl.fromLocalFile(str(QML_DIR / component)).toString()
        item = self._root.createPage(url, {"colors": theme(), **(properties or {})}, fill)
        if item is None:
            raise RuntimeError(f"工作区页创建失败: {component}")
        if name:
            self.pages[name] = item
        return item

    def create_inline_page(self, source: str, *, name: str = "plugin",
                           properties: dict | None = None):
        """Create a QML page from plugin source inside the shared scene."""
        item = self._root.createInlinePage(source, name, properties or {})
        if item is None:
            raise RuntimeError(f"插件内联页创建失败: {name}")
        if name:
            self.pages[name] = item
        return item

    def show_page(self, item):
        self._root.showPage(item)
        for name, candidate in self.pages.items():
            if candidate is item:
                self._current_name = name
                self.page_changed.emit(name)
                break

    def page(self, name: str):
        return self.pages.get(name)

    def current_page_name(self) -> str:
        return self._current_name

    def show_page_by_name(self, name: str):
        item = self.pages.get(name)
        if item is None:
            return False
        self.show_page(item)
        return True

    def set_navigation(self, entries: list, active: int = -1):
        if self.title_item is not None:
            self.title_item.setProperty("entries", entries)
            self.title_item.setProperty("active", active)

    def set_active_route(self, active: int):
        if self.title_item is not None:
            self.title_item.setProperty("active", active)

    def attach_title(self, title: str = "AMCL", window=None):
        """Load the shared title/navigation bar above the page area."""
        from launcher_app.ui.frameless_titlebar import TitleBarScene, _title_bar_properties
        props = {**_title_bar_properties(title), "colors": theme()}
        item = self._root.attachTitle(props)
        if item is None:
            raise RuntimeError("工作区标题栏加载失败")
        self.title_item = item
        self.title_bar = TitleBarScene(self, item, window if window is not None else self)
        item.chosen.connect(self.route_chosen.emit)
        return item

    @property
    def enabled(self):
        return self._preview_wallpaper is not None

    @property
    def mask_strength(self):
        return self._preview_mask

    def set_mask_strength(self, mask):
        self._preview_mask = float(mask)
        if self._preview_wallpaper is not None:
            self._wallpaper_layer.set_preview(
                self._preview_wallpaper, self._preview_mask, self._preview_offset)

    def set_wallpaper(self, pixmap, mask=0.55):
        if pixmap is None or pixmap.isNull():
            self.clear()
            return
        from launcher_app.ui.wallpaper_assets import prepare_shared_wallpaper
        scaled, ox, oy = prepare_shared_wallpaper(pixmap, self.size())
        if scaled is None:
            self.clear()
            return
        self._preview_wallpaper = scaled
        self._preview_mask = float(mask)
        self._preview_offset = QPoint(ox, oy)
        self._wallpaper_layer.set_preview(
            scaled, self._preview_mask, self._preview_offset)

    def set_shared_view(self, pixmap, x=0, y=0, mask=0.55):
        if pixmap is None or pixmap.isNull():
            self.clear()
            return
        self._preview_wallpaper = pixmap
        self._preview_mask = float(mask)
        self._preview_offset = QPoint(int(x), int(y))
        self._wallpaper_layer.set_preview(
            pixmap, self._preview_mask, self._preview_offset)

    def clear(self):
        self._preview_wallpaper = None
        self._preview_offset = QPoint(0, 0)
        layer = getattr(self, "_wallpaper_layer", None)
        if layer is not None:
            layer.clear_preview()
            layer.sync()

    def create_side_page(self, component: str, properties: dict | None = None, *,
                         name: str | None = None):
        url = QUrl.fromLocalFile(str(QML_DIR / component)).toString()
        item = self._root.createSidePage(url, {"colors": theme(), **(properties or {})})
        if item is None:
            raise RuntimeError(f"侧栏页创建失败: {component}")
        if name:
            self.side_pages[name] = item
        return item

    def set_side_panel(self, visible: bool, width: int | None = None):
        self._root.setSidePanel(visible, width)

    def set_drop_overlay_text(self, text: str):
        self._root.setProperty("dropOverlayText", str(text or ""))

    def show_drop_overlay(self, text: str | None = None):
        if text is not None:
            self.set_drop_overlay_text(text)
        self._root.showDropOverlay(self._root.property("dropOverlayText"))

    def hide_drop_overlay(self):
        self._root.hideDropOverlay()

    def show_plugin_notice(self, text: str, enable_label: str, later_label: str):
        self._root.showPluginNotice(str(text), str(enable_label), str(later_label))

    def hide_plugin_notice(self):
        self._root.hidePluginNotice()

    # ---- frameless resize handles (QML layer) ----
    def set_resize_enabled(self, enabled: bool):
        self._root.setProperty("resizeEnabled", bool(enabled))

    def resizeStart(self, name: str):
        if self.isMaximized() or self.isFullScreen():
            return
        edge = self._RESIZE_EDGES.get(str(name))
        if edge is None:
            return
        handle = self.windowHandle()
        if handle is not None and handle.startSystemResize(edge):
            return
        if sys.platform.startswith("linux"):
            status = getattr(self, "statusBar", None)
            if callable(status):
                status().showMessage(
                    f"当前窗口系统（{QGuiApplication.platformName()}）未接管边缘缩放。",
                    5000)
            return
        self._resize_origin = QCursor.pos()
        self._resize_geo = self.geometry()
        self._resize_edge = edge

    def resizeMove(self):
        origin = getattr(self, "_resize_origin", None)
        if origin is None or getattr(self, "_resize_guard", False):
            return
        delta = QCursor.pos() - origin
        geo = self._resize_geo
        edge = self._resize_edge
        min_w = self.minimumWidth()
        min_h = self.minimumHeight()
        x, y, w, h = geo.x(), geo.y(), geo.width(), geo.height()
        if edge & Qt.Edge.RightEdge:
            w = max(min_w, geo.width() + delta.x())
        if edge & Qt.Edge.BottomEdge:
            h = max(min_h, geo.height() + delta.y())
        if edge & Qt.Edge.LeftEdge:
            w = max(min_w, geo.width() - delta.x())
            x = geo.x() + (geo.width() - w)
        if edge & Qt.Edge.TopEdge:
            h = max(min_h, geo.height() - delta.y())
            y = geo.y() + (geo.height() - h)
        self._resize_guard = True
        self.setGeometry(x, y, w, h)
        self._resize_guard = False

    def resizeEnd(self):
        self._resize_origin = None
        self._resize_geo = None
        self._resize_edge = None
