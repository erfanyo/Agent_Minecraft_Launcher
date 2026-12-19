"""Settings-center names for the shared Quick center models.

The implementation lives in :mod:`launcher_app.ui.quick_center` so server
details and future centers can reuse the same menu/stack/lazy-page behavior.
Existing imports from ``settings_shell`` keep working.
"""
from launcher_app.ui.quick_center import (
    HintProxy,
    PageHandle,
    QuickCenterMenu,
    QuickCenterShell,
    QuickCenterStack,
)

SettingsMenu = QuickCenterMenu
SettingsStack = QuickCenterStack
SettingsShell = QuickCenterShell

__all__ = ["HintProxy", "PageHandle", "SettingsMenu",
           "SettingsShell", "SettingsStack"]
