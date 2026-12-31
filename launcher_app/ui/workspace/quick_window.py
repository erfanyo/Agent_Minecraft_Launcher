"""Top-level Qt Quick window host for the shared launcher scene.

The main workspace is loaded directly into a QQuickView instead of a QWidget
backed QQuickWidget.  Workspace controllers still use a handful of QWidget
style helpers (window(), rect(), setWindowTitle() ...), so the host exposes a
small compatibility surface for those callers.
"""
from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRect, QSize, Qt, QUrl
from PySide6.QtGui import QGuiApplication, QFontMetrics
from PySide6.QtGui import QRegion
from PySide6.QtQml import QQmlEngine
from PySide6.QtQuick import QQuickView
from PySide6.QtWidgets import QWidget, QSizePolicy

from .quick_theme import QML_DIR, register_surface, theme


class _WindowDragFilter(QObject):
    """Relay QWindow drag/drop events without overriding QQuickView.event().

    Overriding the virtual event() on QQuickView in PySide6 can leave window
    show() blocked on Windows.  An installed event filter does the same drag
    dispatch while leaving QQuickWindow's own event implementation untouched.
    """

    _HANDLERS = {
        QEvent.Type.DragEnter: "dragEnterEvent",
        QEvent.Type.DragMove: "dragMoveEvent",
        QEvent.Type.DragLeave: "dragLeaveEvent",
        QEvent.Type.Drop: "dropEvent",
    }

    def eventFilter(self, watched, event):
        handler = self._HANDLERS.get(event.type())
        if handler is not None and watched is self.parent():
            method = getattr(watched, handler, None)
            if callable(method):
                method(event)
                if event.isAccepted():
                    return True
        return False


class QuickWindowSurface(QQuickView):
    def __init__(self, component, properties=None, parent=None):
        app = QGuiApplication.instance()
        engine = getattr(app, "_workspace_engine", None)
        if engine is None:
            engine = app._workspace_engine = QQmlEngine(app)
        super().__init__(engine, None)
        self.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
        self.setColor(Qt.GlobalColor.transparent)
        self.setInitialProperties({"colors": theme(), **(properties or {})})
        self.setSource(QUrl.fromLocalFile(str(QML_DIR / component)))
        if self.status() == QQuickView.Status.Error:
            raise RuntimeError("\n".join(error.toString() for error in self.errors()))
        self._drag_filter = _WindowDragFilter(self)
        self.installEventFilter(self._drag_filter)
        if component == "WorkspaceShell.qml":
            from .panel_wallpaper import PanelWallpaper
            self._wallpaper_layer = PanelWallpaper(self)
        register_surface(self)

    # QQuickWidget-compatible helpers used by the shared workspace controllers.
    def quickWindow(self):
        return self

    def window(self):
        return self

    def windowHandle(self):
        return self

    def parentWidget(self):
        return None

    def rect(self):
        return QRect(0, 0, self.width(), self.height())

    def isMaximized(self):
        return bool(self.windowState() & Qt.WindowState.WindowMaximized)

    def isMinimized(self):
        return bool(self.windowState() & Qt.WindowState.WindowMinimized)

    def isFullScreen(self):
        return bool(self.windowState() & Qt.WindowState.WindowFullScreen)

    def isEnabled(self):
        return True

    def setWindowTitle(self, title):
        self.setTitle(title)

    def windowTitle(self):
        return self.title()

    def setWindowFlags(self, flags):
        self.setFlags(flags)

    def setWindowFlag(self, flag, on=True):
        flags = self.flags()
        if on:
            flags |= flag
        else:
            flags &= ~flag
        self.setFlags(flags)

    def setAttribute(self, attribute, on=True):
        # QQuickView transparency is controlled by setColor(Qt.transparent).
        return None

    def setWindowIcon(self, icon):
        self.setIcon(icon)

    def setMinimumSize(self, *args):
        if len(args) == 2:
            super().setMinimumSize(QSize(args[0], args[1]))
        else:
            super().setMinimumSize(args[0])

    def clearMask(self):
        self.setMask(QRegion())

    def activateWindow(self):
        self.requestActivate()

    def raise_(self):
        getattr(self, "raise")()

    def setWindowOpacity(self, opacity):
        self.setOpacity(opacity)

    def setAcceptDrops(self, accept=False):
        self._accept_drops = bool(accept)

    def show_inline_notice(self, message, kind="information"):
        root = self.rootObject()
        if root is not None and hasattr(root, "showNotice"):
            root.showNotice(str(message), str(kind))
            return True
        return False


class QuickWindow(QuickWindowSurface):
    """Standalone non-modal Qt Quick window.

    Full-QML replacement for the legacy QQuickWidget-based ``QuickSurface``
    standalone host: a real ``QQuickView`` top-level window that keeps the
    handful of QWidget-style helpers existing controllers call (windowTitle,
    modality, move, delete-on-close ...).  No QWidget backing is involved.
    """

    def __init__(self, component, properties=None, parent=None):
        self._widget_parent = parent if isinstance(parent, QWidget) else None
        self._tooltip = ""
        self._enabled = True
        super().__init__(component, properties, parent)
        self._delete_on_close = False

    def setAttribute(self, attribute, on=True):
        if attribute == Qt.WidgetAttribute.WA_DeleteOnClose:
            self._delete_on_close = bool(on)
        return None

    def testAttribute(self, attribute):
        # QQuickView has no QWidget attribute system; WA_AlwaysStackOnTop-style
        # widget attributes simply never apply to a real Qt Quick window.
        return False

    def setWindowModality(self, modality):
        self.setModality(modality)

    def move(self, *args):
        if len(args) == 2:
            self.setPosition(QPoint(args[0], args[1]))
        else:
            self.setPosition(args[0])

    def close(self):
        closed = super().close()
        if self._delete_on_close:
            self.deleteLater()
        return closed

    # ---- QWidget-style compatibility facade for legacy wrappers/controllers ----
    def setFocusPolicy(self, policy):
        pass

    def setToolTip(self, text):
        self._tooltip = str(text)

    def toolTip(self):
        return self._tooltip

    def setAccessibleName(self, name):
        self._accessible_name = str(name)

    def accessibleName(self):
        return getattr(self, "_accessible_name", "")

    def setMinimumWidth(self, w):
        self.setMinimumSize(QSize(w, self.minimumSize().height()))

    def setMinimumHeight(self, h):
        self.setMinimumSize(QSize(self.minimumSize().width(), h))

    def setMaximumWidth(self, w):
        self.setMaximumSize(QSize(w, self.maximumSize().height()))

    def setMaximumHeight(self, h):
        self.setMaximumSize(QSize(self.maximumSize().width(), h))

    def setFixedSize(self, w, h=None):
        if h is None:
            w, h = w.width(), w.height()
        self.setMinimumSize(QSize(w, h))
        self.setMaximumSize(QSize(w, h))
        self.resize(w, h)

    def setFixedWidth(self, w):
        self.setMinimumWidth(w)
        self.setMaximumWidth(w)
        self.resize(w, self.height())

    def setFixedHeight(self, h):
        self.setMinimumHeight(h)
        self.setMaximumHeight(h)
        self.resize(self.width(), h)

    def setContentsMargins(self, *args):
        pass

    def setEnabled(self, on):
        self._enabled = bool(on)

    def isEnabled(self):
        return self._enabled

    def setFocus(self, *args):
        root = self.rootObject()
        if root is not None and hasattr(root, "forceActiveFocus"):
            root.forceActiveFocus()
        else:
            self.requestActivate()

    def sizePolicy(self):
        return QSizePolicy()

    def setSizePolicy(self, *args):
        pass

    def updateGeometry(self):
        pass

    def sizeHint(self):
        return QSize(self.width(), self.height())

    def grab(self, *args):
        return self.grabWindow()

    def grabFramebuffer(self):
        return self.grabWindow()

    def fontMetrics(self):
        return QFontMetrics(QGuiApplication.font())

    def parentWidget(self):
        return self._widget_parent

    def isAncestorOf(self, obj):
        return False

    def mapToGlobal(self, point):
        root = self.rootObject()
        if root is not None and hasattr(root, "mapToGlobal"):
            return root.mapToGlobal(QPointF(point)).toPoint()
        return QPoint(point) + self.position()

    def mapFromGlobal(self, point):
        root = self.rootObject()
        if root is not None and hasattr(root, "mapFromGlobal"):
            return root.mapFromGlobal(QPointF(point)).toPoint()
        return QPoint(point) - self.position()

    def mapTo(self, obj, point):
        g = self.mapToGlobal(point)
        return obj.mapFromGlobal(g) if hasattr(obj, "mapFromGlobal") else g

    def mapFrom(self, obj, point):
        g = obj.mapToGlobal(point) if hasattr(obj, "mapToGlobal") else point
        return self.mapFromGlobal(g)
