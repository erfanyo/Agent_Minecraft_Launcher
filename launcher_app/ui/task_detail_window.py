"""Native Quick task details with a compatibility bridge for widget controllers."""
from PySide6.QtCore import QEvent, QObject, QPoint, QRect, Qt, QUrl, QVariantAnimation, QEasingCurve, Signal
from PySide6.QtGui import QColor
from PySide6.QtQuick import QQuickView
from PySide6.QtGui import QGuiApplication

from launcher_app.core.i18n import t
from launcher_app.ui.task_tabs import TaskPages
from launcher_app.ui.ui_anim import is_animations_enabled, track_animation
from launcher_app.ui.workspace.quick_theme import QML_DIR, register_surface, theme


class NativeTaskTabs(QObject, TaskPages):
    """Keep legacy controllers aligned with the native Quick task content area."""
    tabCloseRequested = Signal(int)

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self._bind_pages(window.rootObject().findChild(QObject, 'embeddedTasks'), window)
        window.rootObject().pageBoundsChanged.connect(self.place_widget)

    def quickWindow(self):
        return self.host

    def _add_widget(self, page):
        flags = Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
        owner = self.host.parentWidget()
        if owner is not None and getattr(owner, "isWidgetType", lambda: False)():
            page.setParent(owner, flags)
        else:
            page.setParent(None, flags)
        page.winId()
        page.windowHandle().setTransientParent(self.host)

    def _remove_widget(self, page):
        page.hide()

    def _show_page(self, page):
        if getattr(page, "isWidgetType", lambda: False)():
            self.place_widget()
        else:
            page.setVisible(True)

    def place_widget(self):
        page = self.current
        if not getattr(page, "isWidgetType", lambda: False)():
            return
        if not self.host.isVisible():
            page.hide()
            return
        bounds = self.host.rootObject().property('pageBounds').toRect()
        geometry = QRect(self.host.geometry().topLeft() + bounds.topLeft(), bounds.size())
        page.setGeometry(geometry)
        page.show()
        page.raise_()


class FloatingTaskWindow(QQuickView):
    """Nonmodal Quick tool window; hiding never cancels work."""
    hidden = Signal()

    def __init__(self, title, parent=None):
        super().__init__()
        self._owner = parent
        self._drag = None
        self._placed = False
        self._collapsing = False
        self._expanded_geometry = None
        self.setFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.setTitle(title)
        if parent is not None:
            owner = parent.window()
            owner.winId()
            self.setTransientParent(owner.windowHandle())
        surface_format = self.format()
        surface_format.setAlphaBufferSize(8)
        self.setFormat(surface_format)
        self.setColor(QColor(Qt.GlobalColor.transparent))
        self.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
        self.setInitialProperties({'colors': theme(), 'heading': title, 'closeLabel': t('关闭')})
        self.setSource(QUrl.fromLocalFile(str(QML_DIR / 'TaskDetailWindow.qml')))
        if self.status() == QQuickView.Status.Error:
            raise RuntimeError('\n'.join(error.toString() for error in self.errors()))
        self.content = self.rootObject()
        self.tabs = NativeTaskTabs(self)
        self.xChanged.connect(lambda _: self.tabs.place_widget())
        self.yChanged.connect(lambda _: self.tabs.place_widget())
        self.header = self
        self._animation = QVariantAnimation(self)
        track_animation(self._animation)
        self._animation.setDuration(180)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._animation.valueChanged.connect(self._animate_frame)
        self._animation.finished.connect(self._animation_finished)
        register_surface(self)

    def setText(self, text):
        self.content.setProperty('heading', str(text))

    def parentWidget(self):
        return self._owner

    def pos(self):
        return self.position()

    def move(self, *args):
        self.setPosition(*args)

    def windowOpacity(self):
        return self.opacity()

    def setWindowOpacity(self, opacity):
        self.setOpacity(opacity)

    def event(self, event):
        if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            if event.position().y() <= 28:
                self._animation.stop()
                self._placed = True
                if self.startSystemMove():
                    return True
                self._drag = event.globalPosition().toPoint() - self.pos()
                return True
        if event.type() == QEvent.Type.MouseMove and self._drag is not None:
            self.move(event.globalPosition().toPoint() - self._drag)
            self._clamp()
            return True
        if event.type() == QEvent.Type.MouseButtonRelease:
            self._drag = None
        result = super().event(event)
        if event.type() in (QEvent.Type.Move, QEvent.Type.Resize, QEvent.Type.Show):
            self.tabs.place_widget()
        return result

    def _clamp(self):
        screen = QGuiApplication.screenAt(self.frameGeometry().center()) or QGuiApplication.primaryScreen()
        if screen:
            area = screen.availableGeometry()
            self.setMaximumSize(area.size())
            self.resize(min(self.width(), area.width()), min(self.height(), area.height()))
            self.move(max(area.left(), min(self.x(), area.right() - self.width() + 1)),
                      max(area.top(), min(self.y(), area.bottom() - self.height() + 1)))

    def present(self, ball):
        owner = ball.window()
        if not owner.isVisible() or owner.isMinimized():
            return
        if self._collapsing:
            self._animation.stop()
            self._collapsing = False
            self.setGeometry(self._expanded_geometry)
        self.setWindowOpacity(1.0)
        origin = ball.mapToGlobal(QPoint(0, 0))
        area = QRect(owner.mapToGlobal(QPoint(0, 0)), owner.size()).adjusted(8, 8, -8, -8)
        screen = owner.screen()
        if screen:
            area = area.intersected(screen.availableGeometry())
        sphere = QRect(origin, ball.size())
        gap = 8
        regions = [
            ('above', QRect(area.left(), area.top(), area.width(), max(0, sphere.top() - gap - area.top()))),
            ('below', QRect(area.left(), sphere.bottom() + gap + 1, area.width(), max(0, area.bottom() - sphere.bottom() - gap))),
            ('left', QRect(area.left(), area.top(), max(0, sphere.left() - gap - area.left()), area.height())),
            ('right', QRect(sphere.right() + gap + 1, area.top(), max(0, area.right() - sphere.right() - gap), area.height())),
        ]
        regions = [(side, region.intersected(area)) for side, region in regions]
        preferred = self._expanded_geometry.size() if self._expanded_geometry else self.size()
        side, region = max(regions, key=lambda item:
            min(preferred.width(), item[1].width()) * min(preferred.height(), item[1].height()))
        self.setMaximumSize(region.size())
        self.resize(min(preferred.width(), region.width()), min(preferred.height(), region.height()))
        width, height = self.width(), self.height()
        x = max(region.left(), min(sphere.center().x() - width // 2, region.right() - width + 1))
        y = max(region.top(), min(sphere.center().y() - height // 2, region.bottom() - height + 1))
        if side == 'above':
            y = region.bottom() - height + 1
        elif side == 'below':
            y = region.top()
        elif side == 'left':
            x = region.right() - width + 1
        else:
            x = region.left()
        previous = self.geometry()
        if not (self._placed and getattr(self, '_last_ball_origin', None) == origin
                and area.contains(previous) and not previous.intersects(sphere)):
            self.move(x, y)
        self._last_ball_origin = origin
        target = self.geometry()
        self._expanded_geometry = target
        self.show()
        self.raise_()
        self.tabs.place_widget()
        if is_animations_enabled():
            start = ball.geometry()
            start.moveTopLeft(origin)
            self._animation.setStartValue(start)
            self._animation.setEndValue(target)
            self._animation.start()

    def collapse(self, ball):
        if self._collapsing or not self.isVisible():
            return
        if getattr(self.tabs.current, "isWidgetType", lambda: False)():
            self.tabs.current.hide()
        if not is_animations_enabled():
            self.hide()
            return
        if self._animation.state() != QVariantAnimation.State.Running:
            self._expanded_geometry = self.geometry()
        self._animation.stop()
        self._collapsing = True
        target = ball.geometry()
        target.moveTopLeft(ball.mapToGlobal(QPoint(0, 0)))
        self._animation.setStartValue(self.geometry())
        self._animation.setEndValue(target)
        self._animation.start()

    def _animate_frame(self, geometry):
        self.setGeometry(geometry)
        if self._collapsing:
            elapsed = self._animation.currentTime() / max(1, self._animation.duration())
            self.setWindowOpacity(1.0 if elapsed <= 0.5 else max(0.0, 2.0 * (1.0 - elapsed)))
        else:
            self.tabs.place_widget()

    def _animation_finished(self):
        if self._collapsing:
            self._collapsing = False
            self.hide()
            self.setGeometry(self._expanded_geometry)

    def closeEvent(self, event):
        self.hide()
        event.ignore()

    def hideEvent(self, event):
        was_animating = self._animation.state() == QVariantAnimation.State.Running
        self._animation.stop()
        self._drag = None
        restore_geometry = self._collapsing or was_animating
        self._collapsing = False
        if restore_geometry and self._expanded_geometry is not None:
            self.setGeometry(self._expanded_geometry)
        self.setWindowOpacity(1.0)
        super().hideEvent(event)
        self.tabs.place_widget()
        self.hidden.emit()
