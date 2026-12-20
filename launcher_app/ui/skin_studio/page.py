"""Embedded skin editor and its legacy page transition shim."""
import math
from PySide6.QtCore import (QObject, QTimer, Qt, QPointF, QPropertyAnimation,
                            QEasingCurve)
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
        self._reveal_backdrop = None
        self._reveal_previous_root = None

    def sync_context(self,*_):
        w=self.launcher
        active=w.main_tabs.currentWidget() is self
        w.main_tabs.navigation.rootObject().setProperty("navigationVisible", not active)
        w.ai_dock.set_skin_editor(self if active else None)
        w.dl_indicator.raise_()

    def enter(self,button):
        w=self.launcher
        self._cancel_reveal()
        self.origin=button
        workspace = getattr(w, "workspace_shell", w)
        previous_root = None
        if hasattr(workspace, "current_page_name") and hasattr(workspace, "page"):
            name = workspace.current_page_name()
            previous_root = workspace.page(name) if name else None
        self._reveal_previous_root = previous_root
        self.previous=w.main_tabs.currentWidget()
        w.main_tabs.setCurrentWidget(self)
        root = self.rootObject()
        root.forceActiveFocus()
        self.tools.focusBack()
        if is_animations_enabled() and root.width() > 0 and root.height() > 0:
            self._prepare_reveal_backdrop()
            self._start_reveal(True, button, self._finish_reveal_open)

    def leave(self):
        w=self.launcher
        if self._reveal_animation is not None:
            return
        if is_animations_enabled() and self.rootObject().property("visible"):
            self._prepare_reveal_backdrop()
            self._start_reveal(False, self.origin, self._finish_reveal_leave)
            return
        self._finish_reveal_leave()

    def _finish_reveal_leave(self):
        w=self.launcher
        w.main_tabs.setCurrentWidget(self.previous)
        origin=self.origin
        _page_area, shell = self._reveal_nodes()
        if shell is not None:
            shell.setProperty("skinRevealActive", False)
        self._reveal_backdrop = None
        if origin is not None and hasattr(origin, "forceActiveFocus"):
            origin.forceActiveFocus(Qt.OtherFocusReason)
        elif origin is not None and hasattr(origin, "setFocus"):
            origin.setFocus(Qt.OtherFocusReason)

    def _page_root(self, page):
        if page is None:
            return None
        getter = getattr(page, "rootObject", None)
        if callable(getter):
            try:
                return getter()
            except (AttributeError, RuntimeError, TypeError):
                return None
        return page if hasattr(page, "setProperty") else None

    def _prepare_reveal_backdrop(self):
        self._reveal_backdrop = None
        previous_root = getattr(self, "_reveal_previous_root", None)
        if previous_root is None:
            previous_root = self._page_root(getattr(self, "previous", None))
        if previous_root is not None and previous_root is not self.rootObject():
            previous_root.setProperty("visible", True)
            self._reveal_backdrop = previous_root

    def _reveal_nodes(self):
        page_area = self.rootObject().parentItem()
        shell = page_area.parentItem() if page_area is not None else None
        return page_area, shell

    def _cancel_reveal(self):
        self._reveal_serial += 1
        if self._reveal_animation is not None:
            self._reveal_animation.stop()
            self._reveal_animation = None
        if self._reveal_backdrop is not None:
            self._reveal_backdrop.setProperty("visible", False)
            self._reveal_backdrop = None
        _page_area, shell = self._reveal_nodes()
        if shell is not None:
            shell.setProperty("skinRevealActive", False)

    def _reveal_center(self, button):
        page_area, _shell = self._reveal_nodes()
        if page_area is None:
            page_area = self.rootObject()
        try:
            if button is not None and hasattr(button, "mapToItem"):
                return button.mapToItem(page_area, QPointF(button.width() / 2, button.height() / 2))
        except (AttributeError, RuntimeError, TypeError):
            pass
        return QPointF(page_area.width() / 2, page_area.height() / 2)

    def _start_reveal(self, opening, button, on_finished):
        page_area, shell = self._reveal_nodes()
        if page_area is None or shell is None:
            on_finished()
            return
        self._reveal_serial += 1
        serial = self._reveal_serial
        radius = math.hypot(page_area.width(), page_area.height()) + 16.0
        start_radius = 0.0 if opening else radius
        end_radius = radius if opening else 0.0
        shell.setProperty("skinRevealItem", self.rootObject())
        shell.setProperty("skinRevealCenter", self._reveal_center(button))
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
        animation.start()

    def _finish_reveal_open(self):
        _page_area, shell = self._reveal_nodes()
        if shell is not None:
            shell.setProperty("skinRevealActive", False)
        if self._reveal_backdrop is not None:
            self._reveal_backdrop.setProperty("visible", False)
            self._reveal_backdrop = None
