"""Non-widget instance catalogue with the selection API used by launcher plugins."""
from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt, Signal


class InstanceItem:
    """Small data item compatible with the QListWidgetItem methods AMCL uses."""

    def __init__(self, text=""):
        self._text = str(text)
        self._icon = None
        self._values = {}

    def text(self):
        return self._text

    def data(self, role):
        if role is None or role == Qt.ItemDataRole.UserRole:
            return self._values.get(Qt.ItemDataRole.UserRole)
        if role == Qt.ItemDataRole.DisplayRole:
            return self._text
        if role == Qt.ItemDataRole.DecorationRole:
            return self._icon
        return self._values.get(role)

    def setData(self, role, value):
        if role == Qt.ItemDataRole.DisplayRole:
            self._text = str(value)
        else:
            self._values[role] = value

    def icon(self):
        return self._icon

    def setIcon(self, icon):
        self._icon = icon


class InstanceCatalog(QAbstractListModel):
    """List model plus AMCL's legacy selection signals, without a hidden widget."""

    currentItemChanged = Signal(object, object)
    currentRowChanged = Signal(int)
    itemActivated = Signal(object)
    itemDoubleClicked = Signal(object)
    customContextMenuRequested = Signal(object)
    folders_dropped = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items = []
        self._current_row = -1
        self._selection_blocked = False

    def model(self):
        return self

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._items)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._items):
            return None
        item = self._items[index.row()]
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            return item.text()
        if role == Qt.ItemDataRole.DecorationRole:
            return item.icon()
        return item.data(role)

    def flags(self, index):
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable

    def count(self):
        return len(self._items)

    def item(self, row):
        return self._items[row] if 0 <= row < len(self._items) else None

    def currentItem(self):
        return self.item(self._current_row)

    def currentRow(self):
        return self._current_row

    def addItem(self, item):
        if isinstance(item, str):
            item = InstanceItem(item)
        row = len(self._items)
        self.beginInsertRows(QModelIndex(), row, row)
        self._items.append(item)
        self.endInsertRows()
        return item

    def clear(self):
        previous = self.currentItem()
        self.beginResetModel()
        self._items.clear()
        self._current_row = -1
        self.endResetModel()
        self._emit_selection(previous)

    def blockSignals(self, blocked):
        """Block only item-view compatibility signals, never model notifications."""
        previous = self._selection_blocked
        self._selection_blocked = bool(blocked)
        return previous

    def setCurrentRow(self, row):
        previous = self.currentItem()
        self._current_row = row if 0 <= row < len(self._items) else -1
        self._emit_selection(previous)

    def setCurrentItem(self, item):
        try:
            row = self._items.index(item) if item is not None else -1
        except ValueError:
            row = -1
        self.setCurrentRow(row)

    def _emit_selection(self, previous):
        current = self.currentItem()
        if self._selection_blocked:
            return
        self.currentRowChanged.emit(self._current_row)
        if previous is not current:
            self.currentItemChanged.emit(current, previous)

    def itemAt(self, _position):
        """The hidden widget had no useful hit target; Quick handles hit testing."""
        return None
