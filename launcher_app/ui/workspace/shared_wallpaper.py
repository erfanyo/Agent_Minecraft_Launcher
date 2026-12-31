from PySide6.QtCore import QPoint, Signal

from .panel_wallpaper import WallpaperLayer




def __getattr__(name):
    if name != 'SharedWallpaperSurface':
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_window import QuickWindow

    class SharedWallpaperSurface(QuickWindow):
        """A Quick surface that also supplies its wallpaper frame to nested panels."""
        frameChanged = Signal()

        def __init__(self, component, properties, parent=None):
            super().__init__(component, properties, parent)
            self.wallpaper = WallpaperLayer(self)
            self._pixmap = None
            self._origin = QPoint()
            self.mask_strength = 0
            self.tiles_wallpaper = False

        def wallpaper_frame(self):
            if self._pixmap is None:
                return None
            origin = QPoint(self._origin)
            if not self.tiles_wallpaper:
                origin.setX(max(0, min(origin.x(), self._pixmap.width() - self.width())))
                origin.setY(max(0, min(origin.y(), self._pixmap.height() - self.height())))
            return self._pixmap, origin

        def _live_wallpaper(self, *, create=True):
            """Return a layer owned by the current Quick window, rebuilding after reparenting."""
            from shiboken6 import isValid
            layer = getattr(self, "wallpaper", None)
            if layer is not None and isValid(layer):
                return layer
            if not create or self.quickWindow() is None:
                return None
            # The quick window can be re-parented while a dock changes top-level
            # state. The old contentItem (and its wallpaper child) may then already
            # be gone, so rebuild the layer instead of dereferencing it.
            self.wallpaper = WallpaperLayer(self)
            return self.wallpaper

        def clear(self):
            if self._pixmap is not None:
                self._pixmap = None
                layer = self._live_wallpaper(create=False)
                if layer is not None:
                    layer.clear()
                self.frameChanged.emit()

        def set_shared_view(self, pixmap, x, y, mask, *, wrap=False):
            if pixmap is None or pixmap.isNull():
                self.clear()
                return
            self._pixmap = pixmap
            self._origin = QPoint(x, y)
            self.tiles_wallpaper = wrap
            self.mask_strength = mask
            self._refresh_frame()

        def _refresh_frame(self):
            frame = self.wallpaper_frame()
            layer = self._live_wallpaper()
            if frame and layer is not None:
                previous = layer.signature
                layer.set_frame(*frame, self.size(), self.mask_strength, self.tiles_wallpaper)
                if layer.signature != previous:
                    self.frameChanged.emit()

        def resizeEvent(self, event):
            super().resizeEvent(event)
            if getattr(self, "_pixmap", None) is not None:
                self._refresh_frame()
    globals()['SharedWallpaperSurface'] = SharedWallpaperSurface
    return SharedWallpaperSurface
