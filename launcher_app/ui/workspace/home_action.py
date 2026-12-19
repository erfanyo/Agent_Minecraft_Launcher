"""Qt Quick actions shared by the client and server home pages."""
from PySide6.QtCore import QEvent, QPoint, Signal





def __getattr__(name):
    if name != 'HomeAction':
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class HomeAction(QuickSurface):
        clicked = Signal()
        more_requested = Signal(QPoint)
        commandChosen = Signal(str)

        def __init__(self, label, *, primary=False, more_label=""):
            super().__init__("HomeAction.qml", {
                "text": label, "primary": primary, "moreLabel": more_label,
            })
            self.setFixedHeight(56 if primary else 44)
            self.rootObject().clicked.connect(self.clicked)
            self.rootObject().moreRequested.connect(
                lambda x, y: self.more_requested.emit(self.mapToGlobal(QPoint(round(x), round(y)))))
            self.rootObject().commandChosen.connect(self.commandChosen)
            self.setAccessibleName(label)

        def setText(self, label):
            self.rootObject().setProperty("text", label)
            self.setAccessibleName(label)

        def text(self):
            return self.rootObject().property("text")

        def set_menu(self, entries, *, open_on_click=True, arrow="▾"):
            """Supply plain command data; no QMenu or QWidget action is created."""
            rows = [dict(entry) for entry in (entries or [])]
            root = self.rootObject()
            root.setProperty("menuEntries", rows)
            root.setProperty("menuOnClick", bool(rows) and open_on_click)
            root.setProperty("moreText", arrow)
            root.setProperty("showMore", bool(rows))

        def menu_entries(self):
            return list(self.rootObject().property("menuEntries") or [])

        def choose(self, key):
            return self.rootObject().choose(key)

        def click(self):
            if self.isEnabled():
                self.rootObject().click()

        def changeEvent(self, event):
            super().changeEvent(event)
            if event.type() == QEvent.EnabledChange and self.rootObject():
                self.rootObject().setEnabled(self.isEnabled())
    globals()['HomeAction'] = HomeAction
    return HomeAction
