"""Native-window resize routing for the QML floating chat chrome."""
from PySide6.QtCore import QObject, Qt


class FloatingResizeFrame(QObject):
    """Connect the chat scene's edge handles to the native window manager.

    The handles live in ``ChatBackdrop.qml`` beside the transcript. Keeping a
    second QQuickWidget here used to require a native mask and an extra Quick
    window during every dock/float transition.
    """

    def __init__(self, dock, view):
        super().__init__(dock)
        self.dock = dock
        self.view = view
        self.root = view.rootObject().findChild(QObject, "floatingResizeFrame")
        if self.root is None:
            raise RuntimeError("ChatBackdrop.qml is missing floatingResizeFrame")
        self.root.resizeRequested.connect(self._resize)

    def sync(self):
        self.root.setProperty("active", bool(self.dock.isFloating()))

    def _resize(self, value):
        if not self.dock.isFloating():
            return
        edges = Qt.Edge(value)
        snap = getattr(getattr(self.dock, "_dock_header", None), "snap", None)
        vertical = snap and edges & (Qt.TopEdge | Qt.BottomEdge)
        if vertical:
            previous = snap.match_height
            snap.match_height = False
        window = self.dock.windowHandle()
        if not (window and window.startSystemResize(edges)) and vertical:
            snap.match_height = previous
