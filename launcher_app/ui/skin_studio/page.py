"""Embedded skin editor and its legacy page transition shim."""
import math
import os
import tempfile
import time
import uuid
from PySide6.QtCore import (QAbstractAnimation, QObject, QTimer, Qt, QPointF, QUrl, QPropertyAnimation,
                            QEasingCurve)
from launcher_app.ui.ui_anim import is_animations_enabled
from .studio import SkinStudio, SkinStudioScene


def _capture_window_shot(launcher):
    """Grab the current window to a temporary PNG for the reveal animation."""
    try:
        image = launcher.grabWindow()
    except (AttributeError, RuntimeError, TypeError):
        return "", ""
    if image is None or image.isNull():
        return "", ""
    path = os.path.join(tempfile.gettempdir(),
                        "amcl-skin-reveal-" + uuid.uuid4().hex + ".png")
    if not image.save(path):
        return "", ""
    return QUrl.fromLocalFile(path).toString(), path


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
        if self.origin is None:
            return
        if hasattr(self.origin, "forceActiveFocus"):
            self.origin.forceActiveFocus(Qt.OtherFocusReason)
        elif hasattr(self.origin, "setFocus"):
            self.origin.setFocus(Qt.OtherFocusReason)


class SkinPageScene(SkinStudioScene):
    """Skin editor hosted as a QML item in the shared workspace scene."""

    def __init__(self, host, root, launcher):
        super().__init__(host, root, launcher)
        self.backRequested.connect(self.leave)
        launcher.main_tabs.currentChanged.connect(self.sync_context)
        self._reveal_animation = None
        self._reveal_serial = 0
        self._reveal_shot_url = ""
        self._reveal_shot_path = ""
        self._reveal_ready_timer = QTimer(self)
        self._reveal_ready_timer.setInterval(16)
        self._reveal_ready_timer.timeout.connect(self._try_start_reveal_animation)
        self._reveal_wait_deadline = 0.0

    def sync_context(self,*_):
        w=self.launcher
        active=w.main_tabs.currentWidget() is self
        w.main_tabs.navigation.rootObject().setProperty("navigationVisible", not active)
        w.ai_dock.set_skin_editor(self if active else None)
        w.dl_indicator.raise_()

    def enter(self,button,shot="",shot_path=""):
        w=self.launcher
        self._cancel_reveal()
        self.origin=button
        self.previous=w.main_tabs.currentWidget()
        if shot:
            self._reveal_shot_path = shot_path
            self._reveal_shot_url = shot
        elif is_animations_enabled():
            shot = self._capture_reveal_shot()
        w.main_tabs.setCurrentWidget(self)
        root = self.rootObject()
        root.forceActiveFocus()
        self.tools.focusBack()
        if shot:
            self._start_reveal(True, shot, button, self._finish_reveal_open)

    def leave(self):
        w=self.launcher
        if self._reveal_animation is not None:
            return
        origin=self.origin
        if is_animations_enabled():
            shot = self._capture_reveal_shot()
            if shot:
                w.main_tabs.setCurrentWidget(self.previous)
                self._start_reveal(False, shot, origin,
                                   lambda: self._finish_reveal_leave(origin))
                return
        w.main_tabs.setCurrentWidget(self.previous)
        self._finish_reveal_leave(origin)

    def _finish_reveal_leave(self, origin):
        self._clear_reveal()
        if origin is not None and hasattr(origin, "forceActiveFocus"):
            origin.forceActiveFocus(Qt.OtherFocusReason)
        elif origin is not None and hasattr(origin, "setFocus"):
            origin.setFocus(Qt.OtherFocusReason)

    def _reveal_shell(self):
        getter = getattr(self.launcher, "rootObject", None)
        if callable(getter):
            try:
                return getter()
            except (AttributeError, RuntimeError, TypeError):
                pass
        return None

    def _clear_reveal(self):
        shell = self._reveal_shell()
        if shell is not None:
            shell.setProperty("skinRevealActive", False)
            shell.setProperty("skinRevealImage", "")
        path = getattr(self, "_reveal_shot_path", "")
        if path:
            try:
                os.remove(path)
            except OSError:
                pass
            self._reveal_shot_path = ""
        self._reveal_shot_url = ""

    def _cancel_reveal(self):
        self._reveal_serial += 1
        self._reveal_ready_timer.stop()
        if self._reveal_animation is not None:
            self._reveal_animation.stop()
            self._reveal_animation = None
        self._clear_reveal()

    def _capture_reveal_shot(self):
        url, path = _capture_window_shot(self.launcher)
        if not url:
            return ""
        self._reveal_shot_path = path
        self._reveal_shot_url = url
        return url

    def _reveal_center(self, button):
        shell = self._reveal_shell()
        if shell is None:
            return QPointF(0, 0)
        if button is not None and hasattr(button, "mapToItem"):
            try:
                return button.mapToItem(shell, QPointF(button.width() / 2,
                                                       button.height() / 2))
            except (AttributeError, RuntimeError, TypeError):
                pass
        return QPointF(shell.width() / 2, shell.height() / 2)

    def _start_reveal(self, opening, shot, button, on_finished):
        shell = self._reveal_shell()
        if shell is None or not shot:
            on_finished()
            return
        self._reveal_serial += 1
        serial = self._reveal_serial
        radius = math.hypot(shell.width(), shell.height()) + 16.0
        start_radius = 0.0 if opening else radius
        end_radius = radius if opening else 0.0
        shell.setProperty("skinRevealImage", shot)
        shell.setProperty("skinRevealCenter", self._reveal_center(button))
        shell.setProperty("skinRevealOpening", opening)
        shell.setProperty("skinRevealRadius", start_radius)
        shell.setProperty("skinRevealActive", True)
        animation = QPropertyAnimation(shell, b"skinRevealRadius", self)
        animation.setDuration(360 if opening else 280)
        animation.setStartValue(start_radius)
        animation.setEndValue(end_radius)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic if opening
                                 else QEasingCurve.Type.InCubic)
        self._reveal_animation = animation

        def finished():
            if serial != self._reveal_serial:
                return
            self._reveal_animation = None
            on_finished()

        animation.finished.connect(finished)
        # Wait until the screenshot is decoded so the reveal doesn't flash an
        # unpainted frame before starting. Cap the wait so slow IO never stalls.
        self._reveal_wait_deadline = time.monotonic() + 0.15
        self._try_start_reveal_animation()

    def _reveal_shot_ready(self):
        shell = self._reveal_shell()
        if shell is None:
            return True
        try:
            value = shell.property("skinRevealShotReady")
            return True if value is None else bool(value)
        except RuntimeError:
            return True

    def _try_start_reveal_animation(self):
        animation = self._reveal_animation
        if animation is None:
            self._reveal_ready_timer.stop()
            return
        if self._reveal_shot_ready() or time.monotonic() >= self._reveal_wait_deadline:
            self._reveal_ready_timer.stop()
            if animation.state() == QAbstractAnimation.State.Stopped:
                animation.start()
        elif not self._reveal_ready_timer.isActive():
            self._reveal_ready_timer.start()

    def _finish_reveal_open(self):
        self._clear_reveal()
