"""Window pin helpers for legacy owned tool windows."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QWindow


def set_window_pinned(window, checked, *, keep_window_visible=False):
    # QQuickView is itself a QWindow; only QWidget wrappers have windowHandle().
    handle = window if isinstance(window, QWindow) else window.windowHandle()
    if keep_window_visible and handle is not None:
        # Let Qt update both its cached flags and the native Z order. Calling
        # SetWindowPos directly leaves Qt unaware after native reparenting.
        handle.setFlag(Qt.WindowStaysOnTopHint, checked)
    else:
        geometry = window.geometry()
        window.setWindowFlag(Qt.WindowStaysOnTopHint, checked)
        window.setGeometry(geometry)
        window.show()
        window.raise_()
    return True
