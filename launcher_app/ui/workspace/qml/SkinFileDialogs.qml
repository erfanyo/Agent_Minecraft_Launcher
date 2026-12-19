import QtQuick
import QtQuick.Dialogs

Item {
    id: dialogs
    required property var labels
    required property url defaultExport
    signal referencesChosen(list<url> paths)
    signal saveChosen(url path, bool upload)
    signal uploadDecision(bool confirmed)

    function pickReferences() { references.open() }
    function saveSkin(upload) {
        save.upload = upload
        save.selectedFile = defaultExport
        save.open()
    }
    function confirmUpload(message) {
        confirmation.text = message
        confirmation.open()
    }
    FileDialog {
        id: references
        title: dialogs.labels.references
        fileMode: FileDialog.OpenFiles
        nameFilters: ["Images (*.png *.jpg *.jpeg *.webp)"]
        onAccepted: dialogs.referencesChosen(selectedFiles)
    }
    FileDialog {
        id: save
        objectName: "saveDialog"
        property bool upload: false
        title: dialogs.labels.exportPng
        fileMode: FileDialog.SaveFile
        defaultSuffix: "png"
        nameFilters: ["PNG (*.png)"]
        onAccepted: dialogs.saveChosen(selectedFile, upload)
    }
    MessageDialog {
        id: confirmation
        objectName: "uploadDialog"
        title: dialogs.labels.upload
        buttons: MessageDialog.Ok | MessageDialog.Cancel
        onAccepted: dialogs.uploadDecision(true)
        onRejected: dialogs.uploadDecision(false)
    }
}
