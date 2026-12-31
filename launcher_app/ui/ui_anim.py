# -*- coding: utf-8 -*-
"""Qt Quick animation helpers.

The old QWidget fade/feedback animations were retired with the legacy widget
shell; Qt Quick pages use their own QML animations.  This module keeps the
shared animation-on/off preference and the list of running animations.
"""
import weakref

from launcher_app.ui.ui_tokens import is_animations_enabled, set_motion_preference

_ACTIVE = weakref.WeakSet()


def track_animation(animation):
    _ACTIVE.add(animation)


def set_animations_enabled(enabled: bool) -> None:
    """全局动画开关(设置 ui_animations_enabled;关闭后动画立即跳到终态)。"""
    set_motion_preference(enabled)
    try:
        from launcher_app.ui.workspace.quick_theme import refresh_surfaces
        refresh_surfaces()
    except Exception:
        pass
    if not enabled:
        for animation in list(_ACTIVE):
            try:
                animation.setCurrentTime(animation.duration())
            except RuntimeError:
                pass


def reveal(widget):
    """Qt Quick pages animate in QML; the legacy QWidget fade is retired."""
    return None


def reveal_content(host):
    return None


def set_expanded(widget, opened):
    widget.setVisible(opened)
