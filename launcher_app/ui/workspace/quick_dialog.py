"""Transient desktop dialogs with a Qt Quick scene and native window controls."""
from PySide6.QtCore import QEventLoop, Qt, QUrl, Signal
from PySide6.QtQuick import QQuickView

from .quick_theme import QML_DIR, register_surface, theme


class QuickDialog(QQuickView):
    accepted = Signal()
    rejected = Signal()

    def __init__(self, parent, component, title, size, properties):
        super().__init__()
        self._result = 0
        self._done = False
        self.setTitle(title)
        self.setFlags(Qt.WindowType.Dialog | Qt.WindowType.WindowTitleHint | Qt.WindowType.WindowCloseButtonHint)
        if parent is not None:
            owner = parent.window() if callable(getattr(parent, "window", None)) else parent
            owner.winId()
            handle = (owner.windowHandle()
                      if callable(getattr(owner, "windowHandle", None)) else owner)
            self.setTransientParent(handle)
            self.setModality(Qt.WindowModality.WindowModal)
        else:
            self.setModality(Qt.WindowModality.ApplicationModal)
        self.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
        self.setInitialProperties(dict(properties, colors=theme()))
        self.setSource(QUrl.fromLocalFile(str(QML_DIR / component)))
        if self.status() == QQuickView.Status.Error:
            raise RuntimeError("\n".join(error.toString() for error in self.errors()))
        self.resize(*size)
        self.content = self.rootObject()
        self.content.dismiss.connect(self.reject)
        register_surface(self)

    def result(self):
        return self._result

    def done(self, result):
        if self._done:
            return
        self._done = True
        self._result = int(result)
        self.hide()
        (self.accepted if self._result else self.rejected).emit()

    def accept(self):
        self.done(1)

    def reject(self):
        self.done(0)

    def close(self):
        self.done(0)
        return True

    def show(self):
        self._done = False
        self._result = 0
        super().show()

    def exec(self):
        self._done = False
        self._result = 0
        loop = QEventLoop(self)
        def finish(visible):
            if not visible:
                loop.quit()
        self.visibleChanged.connect(finish)
        try:
            self.show()
            self.requestActivate()
            if self.isVisible():
                loop.exec()
        finally:
            self.visibleChanged.disconnect(finish)
            loop.deleteLater()
        return self._result
