"""Qt Quick view of the same selection and catalogue exposed to launcher plugins."""
from pathlib import Path
from PySide6.QtCore import QBuffer, QIODevice, QIdentityProxyModel, QPoint, Qt, Signal

from launcher_app.core.i18n import t

_USER = int(Qt.ItemDataRole.UserRole)


class InstanceRows(QIdentityProxyModel):
    def __init__(self, source, parent):
        super().__init__(parent)
        self._images = {}
        self.setSourceModel(source)
        self.modelReset.connect(self._images.clear)
        self.rowsRemoved.connect(self._images.clear)

    def roleNames(self):
        return {_USER + 1: b"name", _USER + 2: b"facts", _USER + 3: b"imageUrl"}

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if role == _USER + 3:
            icon = super().data(index, Qt.ItemDataRole.DecorationRole)
            if not icon or icon.isNull():
                return ""
            key = icon.cacheKey()
            if key not in self._images:
                buf = QBuffer()
                buf.open(QIODevice.OpenModeFlag.WriteOnly)
                icon.pixmap(64).save(buf, "PNG")
                self._images[key] = "data:image/png;base64," + bytes(buf.data().toBase64()).decode("ascii")
            return self._images[key]
        item = super().data(index, _USER) or {}
        if role == _USER + 1:
            return item.get("name") or item.get("id") or ""
        if role == _USER + 2:
            loader = "Horizon" if item.get("edition") == "horizon" else item.get("loader") or t("原版")
            return "  ·  ".join(str(v) for v in (item.get("base"), loader) if v)
        return super().data(index, role)


class InstanceLibraryController:
    def sync_selection(self, *_):
        self.rootObject().setProperty("selection", self.source.currentRow())

    def _drop_folders(self, urls):
        values = urls.toVariant() if hasattr(urls, "toVariant") else list(urls)
        paths = [url.toLocalFile() for url in values if url.isLocalFile()]
        if (not values or len(paths) != len(values)
                or not all(Path(path).is_dir() for path in paths)):
            return
        folders = list(dict.fromkeys(paths))
        signal = getattr(self.source, "folders_dropped", None)
        if signal is not None:
            signal.emit(folders)

    def _activate(self, row):
        item = self.source.item(row)
        if item is not None:
            self.source.setCurrentItem(item)
            self.source.itemActivated.emit(item)

    def _menu(self, row, x, y):
        item = self.source.item(row)
        if item is not None:
            self.menu_requested.emit(item.data(Qt.ItemDataRole.UserRole), self.mapToGlobal(QPoint(round(x), round(y))))

    def open_menu(self, inst, entries, global_pos):
        """Open at a pointer position while keeping the instance identity in Python."""
        self._menu_instance = inst
        local = self.mapFromGlobal(global_pos)
        self.rootObject().openInstanceMenu(entries, local.x(), local.y())

    def _menu_command(self, key):
        if self._menu_instance is not None:
            self.command_requested.emit(self._menu_instance, key)

    def item_at_global(self, point):
        local = self.mapFromGlobal(point)
        return self.source.item(self.rootObject().rowAt(local.x(), local.y()))




def __getattr__(name):
    # Legacy QQuickWidget library wrapper; production uses shared QML scenes.
    if name != "InstanceLibrary":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class InstanceLibrary(InstanceLibraryController, QuickSurface):
        menu_requested = Signal(object, QPoint)
        command_requested = Signal(object, str)

        def __init__(self, source, parent):
            super().__init__("InstanceLibrary.qml", {"emptyText": t("VERSION_HOME_NO_INSTANCE_SELECTED")}, parent)
            self.source = source
            self.rows = InstanceRows(source.model(), self)
            root = self.rootObject()
            root.setProperty("catalog", self.rows)
            root.selectRow.connect(source.setCurrentRow)
            root.activateRow.connect(self._activate)
            root.menuAt.connect(self._menu)
            root.instanceCommand.connect(self._menu_command)
            root.foldersDropped.connect(self._drop_folders)
            source.currentRowChanged.connect(self.sync_selection)
            self._menu_instance = None
    globals()["InstanceLibrary"] = InstanceLibrary
    return InstanceLibrary
