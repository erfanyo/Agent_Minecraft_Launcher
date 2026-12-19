"""Shared file/folder picker entry points.

The shared launcher is a QQuickView, so dialogs are Qt Quick Dialogs hosted by a
tiny transparent QQuickView.  The same host also works for the remaining
QWidget wrappers (their top-level QWidget exposes a QWindow).
"""
import os
import re

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication, QWindow

def _split_filters(filters):
    if not filters:
        return []
    if isinstance(filters, str):
        return [part.strip() for part in re.split(r";;|\n", filters) if part.strip()]
    return [str(part) for part in filters if str(part).strip()]


def _owner_window(parent):
    if parent is not None:
        candidate = (parent.window()
                     if callable(getattr(parent, "window", None)) else parent)
        if isinstance(candidate, QWindow):
            return candidate
        handle = (candidate.windowHandle()
                  if callable(getattr(candidate, "windowHandle", None)) else None)
        if isinstance(handle, QWindow):
            return handle
    window = QGuiApplication.focusWindow()
    return window if isinstance(window, QWindow) else None


def _local_path(value):
    if hasattr(value, "toLocalFile"):
        return os.path.normpath(value.toLocalFile()) if value.toLocalFile() else ""
    if hasattr(value, "toVariant"):
        value = value.toVariant()
        if hasattr(value, "toLocalFile"):
            return os.path.normpath(value.toLocalFile()) if value.toLocalFile() else ""
    if isinstance(value, str) and value.startswith("file:"):
        value = QUrl(value).toLocalFile()
    path = str(value or "")
    return os.path.normpath(path) if path else ""


def _pick(parent, title, folder, filters, *, multiple=False, folder_mode=False,
          save_mode=False, suffix=""):
    window = _owner_window(parent)
    if window is None:
        return [] if multiple or folder_mode else ""

    from launcher_app.ui.workspace.quick_dialog import QuickDialog
    dialog = QuickDialog(window, "FilePicker.qml", title, (1, 1), {
        "dialogTitle": title,
        "startFolder": QUrl.fromLocalFile(folder) if folder else QUrl(),
        "filters": _split_filters(filters),
        "folderMode": bool(folder_mode),
        "multiple": bool(multiple),
        "saveMode": bool(save_mode),
        "suffix": suffix or "",
    })
    dialog.setOpacity(0.0)
    picked = []

    def on_picked(values):
        if hasattr(values, "toVariant"):
            values = values.toVariant()
        if not isinstance(values, (list, tuple)):
            values = [values]
        picked[:] = [path for path in (_local_path(value) for value in values) if path]
        dialog.accept()

    dialog.content.picked.connect(on_picked)
    try:
        dialog.exec()
    finally:
        dialog.deleteLater()
    if multiple or folder_mode:
        return picked if multiple else (picked[0] if picked else "")
    return picked[0] if picked else ""


def pick_file(parent, title, folder="", filters=""):
    """Return one local path, or '' when cancelled."""
    return _pick(parent, title, folder, filters)


def pick_files(parent, title, folder="", filters=""):
    return _pick(parent, title, folder, filters, multiple=True)


def pick_folder(parent, title, folder=""):
    return _pick(parent, title, folder, "", folder_mode=True)


def pick_save_file(parent, title, folder="", filters="", suffix=""):
    return _pick(parent, title, folder, filters, save_mode=True, suffix=suffix)
