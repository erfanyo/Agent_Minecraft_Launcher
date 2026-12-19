"""Instance-scoped screenshot gallery; image decoding is handled asynchronously by Qt Quick."""
from pathlib import Path

from PySide6.QtCore import QObject, QUrl

from launcher_app.core.i18n import t
from os_platform.openpath import open_path
from settings import load_settings


def screenshot_gallery_properties() -> dict:
    """Initial properties for Screenshots.qml (shared scene and wrapper)."""
    return {"labels": {
        "refresh": t("刷新"),
        "folder": t("打开截图目录"),
        "empty": t("这里还没有游戏截图"),
        "shared": t("共享截图目录"),
        "failed": t("无法读取截图"),
    }}


class ScreenshotGalleryController(QObject):
    """Embedded screenshot-gallery controller for an existing Screenshots.qml root."""

    def __init__(self, instance_dir, game_dir, always_isolated, scene, host, parent=None):
        super().__init__(parent if parent is not None else scene)
        self.root = scene
        self.host = host
        self.instance_dir = Path(instance_dir)
        self.game_dir = Path(game_dir)
        self.always_isolated = always_isolated
        self.folder = None
        self.root.refreshRequested.connect(self.reload)
        self.root.folderRequested.connect(self.open_folder)
        self.root.visibleChanged.connect(self._on_visible_changed)
        self.reload()

    def rootObject(self):
        return self.root

    def isVisible(self):
        return bool((self.host is None or self.host.isVisible())
                    and self.root.property("visible"))

    def _on_visible_changed(self):
        if self.root.property("visible") and (self.host is None or self.host.isVisible()):
            self.reload()

    def reload(self):
        isolated = self.always_isolated or load_settings().get("version_isolation", True)
        self.folder = (self.instance_dir if isolated else self.game_dir) / "screenshots"
        root = self.root
        root.setProperty("shared", not isolated)
        rows = []
        failed = False
        try:
            for path in self.folder.iterdir():
                if path.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
                    continue
                try:
                    if path.is_file():
                        rows.append((path.stat().st_mtime_ns, path))
                except OSError:
                    continue
        except FileNotFoundError:
            pass
        except OSError:
            failed = True
        rows.sort(reverse=True)
        images = [{"name": path.name, "url": QUrl.fromLocalFile(str(path.absolute())).toString()}
                  for _, path in rows]
        current = root.property("currentUrl")
        index = next((i for i, row in enumerate(images) if row["url"] == current), 0)
        root.setProperty("images", images)
        root.setProperty("index", index)
        root.setProperty("failed", failed)
        root.setProperty("hasFolder", self.folder.is_dir())

    def open_folder(self):
        if self.folder and self.folder.is_dir():
            open_path(str(self.folder))




def __getattr__(name):
    if name != 'ScreenshotGallery':
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class ScreenshotGallery(QuickSurface):
        """Standalone QuickSurface wrapper; keeps the legacy widget page API."""

        def __init__(self, instance_dir, game_dir, always_isolated=False):
            super().__init__("Screenshots.qml", screenshot_gallery_properties())
            self._controller = ScreenshotGalleryController(
                instance_dir, game_dir, always_isolated, self.rootObject(), self, parent=self)

        @property
        def root(self):
            return self._controller.root

        @property
        def instance_dir(self):
            return self._controller.instance_dir

        @instance_dir.setter
        def instance_dir(self, value):
            self._controller.instance_dir = Path(value)

        @property
        def game_dir(self):
            return self._controller.game_dir

        @game_dir.setter
        def game_dir(self, value):
            self._controller.game_dir = Path(value)

        @property
        def always_isolated(self):
            return self._controller.always_isolated

        @always_isolated.setter
        def always_isolated(self, value):
            self._controller.always_isolated = value

        @property
        def folder(self):
            return self._controller.folder

        @folder.setter
        def folder(self, value):
            self._controller.folder = Path(value) if value is not None else None

        def showEvent(self, event):
            super().showEvent(event)
            self.reload()

        def reload(self):
            return self._controller.reload()

        def open_folder(self):
            return self._controller.open_folder()
    globals()['ScreenshotGallery'] = ScreenshotGallery
    return ScreenshotGallery
