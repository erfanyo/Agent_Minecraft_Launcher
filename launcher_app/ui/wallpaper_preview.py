"""Latest-value wallpaper preview for the visible personalization page."""
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QPixmap

from launcher_app.ui.wallpaper_assets import blur_input, cache_preview, gaussian_frame, load_wallpaper


class WallpaperPreview(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="wallpaper")
        self.destroyed.connect(lambda *_, pool=self.pool: pool.shutdown(wait=False, cancel_futures=True))
        self.timer = QTimer(self, interval=16)
        self.timer.timeout.connect(self.advance)
        self.original = None
        self.job = None
        self.generation = 0
        self.displayed = None
        self.wanted = None

    def committed_frame(self, settings):
        self.original = load_wallpaper(dict(settings, ui_wallpaper_blur=0))
        return load_wallpaper(settings)

    def _settings_surface(self):
        return (getattr(self.window, "settings_surface", None)
                or getattr(self.window, "settings_page", None))

    def reset(self, radius):
        self.generation += 1
        self.wanted = None
        self.displayed = radius
        self.timer.stop()

    def preview(self, mask, radius):
        page = self._settings_surface()
        if not self.window._settings_open or not page.enabled:
            return
        page.set_mask_strength(mask / 100)
        self.wanted = radius
        if radius == 0:
            self.generation += 1
            self.timer.stop()
            if self.displayed != 0:
                source = load_wallpaper(dict(self.window.settings, ui_wallpaper_blur=0))
                page.set_wallpaper(source, page.mask_strength)
                self.displayed = 0
            return
        if self.displayed != radius and not self.timer.isActive():
            self.timer.start()

    def advance(self):
        if self.wanted is None or not self.window._settings_open:
            self.timer.stop()
            return
        page = self._settings_surface()
        if self.job is not None:
            future, generation, key, radius = self.job
            if not future.done():
                return
            self.job = None
            if self.generation == generation:
                pixmap = QPixmap.fromImage(future.result())
                cache_preview(key, radius, pixmap)
                page.set_wallpaper(pixmap, page.mask_strength)
                self.displayed = radius
        if self.wanted == self.displayed:
            self.timer.stop()
            return
        source = load_wallpaper(dict(self.window.settings, ui_wallpaper_blur=0))
        if source is None:
            self.timer.stop()
            return
        future = self.pool.submit(gaussian_frame, *blur_input(source, self.wanted))
        self.job = future, self.generation, source.cacheKey(), self.wanted
