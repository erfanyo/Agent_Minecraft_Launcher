"""Embedded skin editor and its legacy page transition shim."""
from PySide6.QtCore import QObject, QTimer, Qt
from launcher_app.ui.ui_anim import is_animations_enabled
from .studio import SkinStudio, SkinStudioScene


class CircleReveal(QObject):
    """Legacy SkinPage transition without a QQuickWidget overlay.

    The shared SkinPageScene switches pages directly.  The old QWidget SkinPage
    keeps its enter()/leave() API; its animation is now a short timer state.
    """

    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self._visible = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._finish)

    def isVisible(self):
        return self._visible

    def _finish(self):
        self._visible = False

    def play(self, opening, button, switch):
        self._timer.stop()
        self._visible = False
        switch()
        window = self.owner.window() if hasattr(self.owner, "window") else self.owner
        if is_animations_enabled() and window is not None and window.isVisible():
            self._visible = True
            self._timer.start(220)


class SkinPage(SkinStudio):
    def __init__(self,launcher):
        super().__init__(launcher)
        self.transition=CircleReveal(launcher)
        self.backRequested.connect(self.leave)
        launcher.main_tabs.currentChanged.connect(self.sync_context)

    def sync_context(self,*_):
        w=self.launcher
        active=w.main_tabs.currentWidget() is self
        w.main_tabs.navigation.rootObject().setProperty("navigationVisible", not active)
        w.ai_dock.set_skin_editor(self if active else None)
        w.dl_indicator.raise_()

    def enter(self,button):
        w=self.launcher
        self.origin=button
        self.previous=w.main_tabs.currentWidget()
        self.transition.play(True,button,lambda:w.main_tabs.setCurrentWidget(self))
        self.setFocus(Qt.OtherFocusReason)
        self.tools.focusBack()

    def leave(self):
        w=self.launcher
        self.transition.play(False,self.origin,lambda:w.main_tabs.setCurrentWidget(self.previous))
        self.origin.setFocus(Qt.OtherFocusReason)


class SkinPageScene(SkinStudioScene):
    """Skin editor hosted as a QML item in the shared workspace scene."""

    def __init__(self, host, root, launcher):
        super().__init__(host, root, launcher)
        self.backRequested.connect(self.leave)
        launcher.main_tabs.currentChanged.connect(self.sync_context)

    def sync_context(self,*_):
        w=self.launcher
        active=w.main_tabs.currentWidget() is self
        w.main_tabs.navigation.rootObject().setProperty("navigationVisible", not active)
        w.ai_dock.set_skin_editor(self if active else None)
        w.dl_indicator.raise_()

    def enter(self,button):
        w=self.launcher
        self.origin=button
        self.previous=w.main_tabs.currentWidget()
        w.main_tabs.setCurrentWidget(self)
        self.rootObject().forceActiveFocus()
        self.tools.focusBack()

    def leave(self):
        w=self.launcher
        w.main_tabs.setCurrentWidget(self.previous)
        origin=self.origin
        if hasattr(origin,"setFocus"):
            origin.setFocus(Qt.OtherFocusReason)
        else:
            origin.forceActiveFocus()
