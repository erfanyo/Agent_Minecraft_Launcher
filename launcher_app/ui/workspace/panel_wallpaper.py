"""Paint the aligned wallpaper beneath translucent Qt Quick panels on Windows."""
from PySide6.QtCore import QEvent, QPoint, QRectF
from PySide6.QtGui import QBrush, QImage
from PySide6.QtQuick import QQuickPaintedItem

from launcher_app.ui.ui_background import mask_color


class WallpaperLayer(QQuickPaintedItem):
    """Draw a shared wallpaper frame below a Quick page's controls."""
    def __init__(self, view):
        window = view.quickWindow() if hasattr(view, "quickWindow") else view
        super().__init__(window.contentItem())
        self.image = QImage()
        self.sample = QRectF()
        self.tint = mask_color()
        self.signature = None
        self.tiled = False
        self.setZ(-1)

    def clear(self):
        self.signature = None
        self.image = QImage()
        self.setVisible(False)

    def set_frame(self, pixmap, pos, size, mask, tiled=False):
        tint = mask_color()
        tint.setAlphaF(mask)
        key = (pixmap.cacheKey(), pos, size, tint.rgba(), tiled)
        if key == self.signature:
            return
        if not self.signature or self.signature[0] != key[0]:
            self.image = pixmap.toImage()
        self.tiled = tiled
        self.signature = key
        self.tint = tint
        self.sample = QRectF(pos.x(), pos.y(), size.width(), size.height())
        self.setSize(size.toSizeF())
        self.setVisible(True)
        self.update()

    def paint(self, painter):
        if not self.image.isNull():
            if self.tiled:
                painter.setBrushOrigin(-self.sample.topLeft())
                painter.fillRect(self.boundingRect(), QBrush(self.image))
            else:
                painter.drawImage(self.boundingRect(), self.image, self.sample)
            painter.fillRect(self.boundingRect(), self.tint)


class PanelWallpaper(WallpaperLayer):
    def __init__(self, view):
        super().__init__(view)
        self.view = view
        self.background = None
        self._preview = None
        view.installEventFilter(self)

    def sync(self):
        if self._preview is not None:
            pixmap, mask, offset = self._preview
            self.set_frame(pixmap, offset, self.view.size(), mask, False)
            return
        background = self.view.parentWidget()
        while background is not None and not hasattr(background, "wallpaper_frame"):
            background = background.parentWidget()
        if background is not self.background:
            if self.background is not None:
                self.background.removeEventFilter(self)
                if hasattr(self.background, "frameChanged"):
                    self.background.frameChanged.disconnect(self.sync)
            self.background = background
            if background is not None:
                background.installEventFilter(self)
                if hasattr(background, "frameChanged"):
                    background.frameChanged.connect(self.sync)
        frame = background.wallpaper_frame() if background and getattr(background, "enabled", True) else None
        if frame is None:
            self.clear()
            return
        pixmap, offset = frame
        pos = self.view.mapTo(background, QPoint()) + offset
        self.set_frame(pixmap, pos, self.view.size(), background.mask_strength, background.tiles_wallpaper)

    def set_preview(self, pixmap, mask, offset=None):
        offset = QPoint(0, 0) if offset is None else offset
        self._preview = (pixmap, float(mask), offset)
        self.set_frame(pixmap, offset, self.view.size(), float(mask), False)

    def clear_preview(self):
        self._preview = None
        self.clear()

    def eventFilter(self, obj, event):
        if obj is self.view and event.type() in (QEvent.Show, QEvent.Move, QEvent.Resize, QEvent.ParentChange):
            self.sync()
        elif obj is self.background and event.type() == QEvent.Paint and self.view.isVisible() and not hasattr(obj, "frameChanged"):
            self.sync()
        return False
