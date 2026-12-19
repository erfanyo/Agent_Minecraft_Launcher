import QtQuick
import QtQuick.Dialogs

// Tiny QML bridge so Python actions can use the platform Qt Quick file dialogs
// without constructing a QFileDialog (a Qt Widgets dialog).
Item {
    id: picker
    property var colors
    property string dialogTitle: ""
    property string startFolder: ""
    property var filters: []
    property bool folderMode: false
    property bool multiple: false
    property bool saveMode: false
    property string suffix: ""
    signal picked(var urls)
    signal dismiss()

    FileDialog {
        id: fileDialog
        objectName: "fileDialog"
        visible: false
        title: picker.dialogTitle
        currentFolder: picker.startFolder
        nameFilters: picker.filters
        defaultSuffix: picker.suffix
        fileMode: picker.saveMode ? FileDialog.SaveFile
                  : picker.multiple ? FileDialog.OpenFiles : FileDialog.OpenFile
        onAccepted: picker.picked(picker.multiple ? selectedFiles : [selectedFile])
        onRejected: picker.dismiss()
    }
    FolderDialog {
        id: folderDialog
        objectName: "folderDialog"
        visible: false
        title: picker.dialogTitle
        currentFolder: picker.startFolder
        onAccepted: picker.picked([selectedFolder])
        onRejected: picker.dismiss()
    }
    Component.onCompleted: {
        const dialog = picker.folderMode ? folderDialog : fileDialog
        Qt.callLater(function() { dialog.open() })
    }
}
