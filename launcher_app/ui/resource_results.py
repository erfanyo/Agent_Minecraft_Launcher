"""Virtualized resource search results and their in-memory thumbnail model."""
from PySide6.QtCore import QByteArray, QBuffer, QIODevice, QObject, Qt, Signal
from PySide6.QtGui import QStandardItem, QStandardItemModel

COVER = int(Qt.ItemDataRole.UserRole) + 1
PLATFORM = COVER + 1


def set_cover(item, icon):
    if icon.isNull():
        item.setData('', COVER)
        return
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    icon.pixmap(48, 48).save(buffer, 'PNG')
    item.setData('data:image/png;base64,' + bytes(data.toBase64()).decode('ascii'), COVER)


class ResourceResultsModel(QObject):
    """Model + selection API shared by the standalone wrapper and shared QML page."""

    currentItemChanged = Signal(object, object)
    offsetChanged = Signal()
    maxOffsetChanged = Signal()
    contextRequested = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = QStandardItemModel()
        self.rows.setItemRoleNames({0: b'caption', COVER: b'cover', PLATFORM: b'platform'})
        self.form = None
        self._selected = -1

    def bind_form(self, form):
        """Connect a ResourceResults.qml ListView root to this model."""
        self.form = form
        form.chosen.connect(self.setCurrentRow)
        form.contextRequested.connect(self.contextRequested.emit)
        form.offsetChanged.connect(self.offsetChanged.emit)
        form.maxOffsetChanged.connect(self.maxOffsetChanged.emit)

    def append(self, caption, hit=None, icon=None):
        item = QStandardItem(caption)
        item.setData(hit, Qt.ItemDataRole.UserRole)
        platform = ('CurseForge' if hit.get('source') == 'curseforge' else 'Modrinth') if hit else ''
        item.setData(platform, PLATFORM)
        item.setData('', COVER)
        if icon is not None:
            set_cover(item, icon)
        self.rows.appendRow(item)

    def count(self):
        return self.rows.rowCount()

    def item(self, index):
        return self.rows.item(index) if index >= 0 else None

    def currentRow(self):
        return self._selected

    def currentItem(self):
        return self.item(self._selected)

    def setCurrentRow(self, index):
        if index == self._selected or not (0 <= index < self.count()):
            return
        item = self.item(index)
        if not item.data(Qt.ItemDataRole.UserRole):
            return
        previous = self.currentItem()
        self._selected = index
        if self.form is not None:
            self.form.setProperty('currentIndex', index)
        self.currentItemChanged.emit(item, previous)

    def clear(self):
        selected = self.currentItem()
        self._selected = -1
        if self.form is not None:
            self.form.setProperty('currentIndex', -1)
        if selected is not None:
            self.currentItemChanged.emit(None, selected)
        self.rows.removeRows(0, self.count())

    def itemAt(self, pos):
        if self.form is None:
            return None
        return self.item(self.form.rowAt(pos.x(), pos.y()))




def __getattr__(name):
    # Legacy QQuickWidget result list; production ResourceResultsModel renders in QML.
    if name != "ResourceResults":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class ResourceResults(QuickSurface):
        currentItemChanged = Signal(object, object)

        def __init__(self):
            self._model = ResourceResultsModel()
            super().__init__('ResourceResults.qml', dict(entries=self._model.rows))
            self._model.setParent(self)
            self.rows = self._model.rows
            self.rows.setParent(self)
            self.form = self.rootObject()
            self._model.bind_form(self.form)
            self._model.currentItemChanged.connect(self.currentItemChanged.emit)

        @property
        def _selected(self):
            return self._model._selected

        @_selected.setter
        def _selected(self, value):
            self._model._selected = value

        def append(self, caption, hit=None, icon=None):
            self._model.append(caption, hit, icon)

        def count(self):
            return self._model.count()

        def item(self, index):
            return self._model.item(index)

        def currentRow(self):
            return self._model.currentRow()

        def currentItem(self):
            return self._model.currentItem()

        def setCurrentRow(self, index):
            self._model.setCurrentRow(index)

        def clear(self):
            self._model.clear()

        def itemAt(self, pos):
            return self._model.itemAt(pos)
    globals()["ResourceResults"] = ResourceResults
    return ResourceResults
