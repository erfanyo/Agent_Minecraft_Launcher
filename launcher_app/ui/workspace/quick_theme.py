"""Shared palette and live personalization for embedded and native Quick scenes."""
from pathlib import Path
from weakref import WeakSet
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication
from launcher_app.ui.ui_style import qt_color
from launcher_app.ui.ui_tokens import current_token, is_wallpaper_active, get_custom_colors, is_animations_enabled

QML_DIR = Path(__file__).resolve().parent / "qml"
_surfaces = WeakSet()
_PANEL_OPACITY = {"subtle": 0.70, "standard": 0.88}
_PANEL_RAISED_DENSITY = 0.55


def theme():
    panel = qt_color(current_token("panel_bg"))
    def denser(amount):
        color = QColor(panel)
        color.setAlphaF(color.alphaF() + (1 - color.alphaF()) * amount)
        return color.name(QColor.NameFormat.HexArgb)
    def scaled(amount):
        color = QColor(panel)
        color.setAlphaF(color.alphaF() * amount)
        return color
    # Three shared surface levels: standard content (resources and chat),
    # subtle toolbars, and raised cards/popups. Do not multiply chat panels again.
    wallpaper_panel = (scaled(_PANEL_OPACITY["standard"])
                       if is_wallpaper_active() and "panel_bg" not in get_custom_colors()
                       else QColor(panel))
    subtle_panel = scaled(_PANEL_OPACITY["subtle"])
    return {key: qt_color(current_token(key)).name(QColor.NameFormat.HexArgb) for key in
            ("text", "muted", "bg1", "accent", "accent_bg", "btn_border", "panel_bg", "panel_border",
             "btn_bg", "btn_bg_pressed", "accent_bright", "accent_bg_hover", "accent_bg_pressed",
             "success", "danger", "btn_disabled_text", "btn_disabled_bg")} | {
                "chat_panel": wallpaper_panel.name(QColor.NameFormat.HexArgb),
                "chat_toolbar": subtle_panel.name(QColor.NameFormat.HexArgb),
                "chat_user": qt_color(current_token("sel_bg")).name(QColor.NameFormat.HexArgb),
                "content_panel": denser(_PANEL_RAISED_DENSITY),
                "wallpaper_panel": wallpaper_panel.name(QColor.NameFormat.HexArgb),
                "motion": is_animations_enabled(),
                "rtl": QGuiApplication.layoutDirection() == Qt.LayoutDirection.RightToLeft,
            }


def refresh_surfaces():
    colors = theme()
    for surface in tuple(_surfaces):
        try:
            root = surface.rootObject()
        except RuntimeError:
            # The underlying C++ surface is already gone; drop it from the set.
            _surfaces.discard(surface)
            continue
        if root is not None:
            root.setProperty("colors", colors)


def register_surface(surface):
    _surfaces.add(surface)
    surface.destroyed.connect(lambda *_: _surfaces.discard(surface))
