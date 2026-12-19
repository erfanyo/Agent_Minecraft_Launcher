"""Collect the Qt Quick Basic stack used by AMCL's desktop workspace."""
from pathlib import Path

from PyInstaller.utils.hooks.qt import add_qt6_dependencies, pyside6_library_info

hiddenimports, binaries, datas = add_qt6_dependencies(__file__)
qml_root = Path(pyside6_library_info.qt_rel_dir) / "qml"
modules = {
    "QML", "QtQml", "QtQml/Models", "QtQml/WorkerScript",
    "QtQuick", "QtQuick/Layouts", "QtQuick/Effects", "QtQuick/Shapes", "QtQuick/Templates",
    "QtQuick/Controls", "QtQuick/Controls/impl", "QtQuick/Controls/Basic",
    "QtQuick/Controls/Basic/impl", "QtQuick/Dialogs", "QtQuick/Dialogs/quickimpl",
    "QtQuick/Dialogs/quickimpl/qml", "Qt/labs/folderlistmodel",
}
qml_binaries, qml_data = pyside6_library_info.collect_qtqml_files()
for target, entries in ((binaries, qml_binaries), (datas, qml_data)):
    for source, destination in entries:
        module = Path(destination).relative_to(qml_root).as_posix()
        if module in modules:
            target.append((source, destination))
