"""Check shared-canvas behavior across settings, focus and dock layouts."""
import pytest
from PySide6.QtCore import QSize
from PySide6.QtGui import QPixmap, QColor
from launcher_app.ui.wallpaper_presenter import present_wallpaper

pytestmark = pytest.mark.ui


class _Surface:
    """Small presenter surface double; the legacy QWidget background is gone."""

    def __init__(self, width=200, height=100):
        self._size = QSize(width, height)
        self.enabled = False
        self._shared = None
        self._mask = 0.0
        self._source = None
        self.mask_strength = 0.0

    def resize(self, width, height):
        self._size = QSize(width, height)

    def size(self):
        return QSize(self._size)

    def height(self):
        return self._size.height()

    def set_wallpaper(self, source, mask=0.0):
        self._source = source
        self._mask = mask
        self.mask_strength = mask
        self.enabled = True

    def set_shared_view(self, pixmap, x, y, mask, wrap=False):
        self._shared = pixmap
        self._mask = mask
        self.mask_strength = mask
        self.enabled = pixmap is not None

    def clear(self):
        self.enabled = False
        self._shared = None
        self._source = None
        self._mask = 0.0
        self.mask_strength = 0.0


def source():
    pixmap = QPixmap(200, 100)
    pixmap.fill(QColor('red'))
    return pixmap


def test_normal_canvas_covers_dock_and_preserves_source():
    view = _Surface(200, 100)
    original = source()
    canvas = present_wallpaper(original, .4, background=view, dock_width=100)
    assert canvas.pixmap.width() >= 300
    assert canvas.pixmap.height() >= 100
    assert view._shared is canvas.pixmap
    assert original.size().width() == 200


def test_settings_updates_independently_of_hidden_main_canvas():
    background, settings = _Surface(), _Surface()
    old = present_wallpaper(source(), .3, background=background)
    result = present_wallpaper(source(), .5, background=background, settings_surface=settings)
    assert result is None
    assert background._shared is old.pixmap
    assert settings.enabled
    assert settings._mask == .5


def test_focus_canvas_uses_window_width_not_sidebar_width():
    sidebar = _Surface(80, 200)
    canvas = present_wallpaper(source(), .2, focus_surface=sidebar, focus_width=700, dock_width=500)
    assert canvas.pixmap.width() >= 700
    assert sidebar._shared is canvas.pixmap
    # Dock width is ignored in focus mode: no extra 500-pixel canvas.
    assert canvas.pixmap.width() < 1200


def test_disabling_wallpaper_clears_online_and_focus():
    sidebar, online = _Surface(), _Surface()
    present_wallpaper(source(), .2, focus_surface=sidebar, focus_width=300, online=online)
    canvas = present_wallpaper(None, .2, focus_surface=sidebar, online=online)
    assert canvas.pixmap is None
    assert not sidebar.enabled
    assert not online.enabled


def test_switching_off_in_settings_discards_hidden_game_canvas():
    game, settings = _Surface(), _Surface()
    present_wallpaper(source(), .4, background=game)
    present_wallpaper(source(), .4, background=game, settings_surface=settings)
    canvas = present_wallpaper(None, .4, background=game, settings_surface=settings)
    assert canvas.pixmap is None
    assert not game.enabled and not settings.enabled
    assert game._shared is None


def test_shared_workspace_blur_preview_keeps_cover_scale(qtbot):
    from PySide6.QtCore import QPoint
    from pytestqt.qtbot import _add_widget
    from launcher_app.ui.wallpaper_assets import load_wallpaper, prepare_shared_wallpaper
    from launcher_app.ui.wallpaper_preview import WallpaperPreview
    from launcher_app.ui.workspace.workspace_shell import WorkspaceShell

    shell = WorkspaceShell()
    _add_widget(qtbot._request.node, shell)
    shell.resize(400, 300)
    shell.show()
    qtbot.wait(50)
    shell._settings_open = True
    shell.settings = {"ui_wallpaper_source": "preset", "ui_wallpaper_preset": "grass",
                      "ui_wallpaper_blur": 0}
    shell.settings_surface = shell
    original = load_wallpaper(dict(shell.settings, ui_wallpaper_blur=0))
    _, ox, oy = prepare_shared_wallpaper(original, shell.size())
    shell.set_wallpaper(original, 0.4)
    before = shell._wallpaper_layer.sample
    assert before.topLeft().toPoint() == QPoint(ox, oy)

    live = WallpaperPreview(shell)
    live.reset(0)
    live.preview(40, 24)
    qtbot.waitUntil(lambda: live.displayed == 24)
    after = shell._wallpaper_layer.sample
    assert after.topLeft().toPoint() == QPoint(ox, oy)
    assert after.size() == before.size()
