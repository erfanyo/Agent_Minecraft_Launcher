import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Dialogs
SettingsPage {
    id: page
    required property var labels
    required property bool readOnly
    required property var filters
    property var entries: []
    property var selected: []
    property string summary
    property bool confirmDeleteVisible: false
    property string confirmDeleteText: ""
    signal receive(var urls)
    signal erase()
    signal eraseRequested()
    signal openFolder()
    signal refresh()
    Label { text: labels.title; font.bold: true }
    Label { text: page.summary }
    ListView {
        Layout.fillWidth: true; Layout.preferredHeight: Math.max(130,page.height-235); clip: true
        model: page.entries
        ScrollBar.vertical: ScrollBar {}
        delegate: ActionButton {
            required property var modelData
            width: ListView.view.width; alignStart: true; colors: page.colors; text: modelData.label
            selected: page.selected.includes(modelData.path)
            onClicked: page.selected = selected ? page.selected.filter(v=>v!==modelData.path) : page.selected.concat([modelData.path])
            ToolTip.visible: hovered; ToolTip.text: modelData.tip
        }
        Label { anchors.centerIn: parent; visible: !page.entries.length; text: page.labels.empty; wrapMode: Text.Wrap }
        DropArea { anchors.fill: parent; enabled: !page.readOnly; onDropped: drop => { if(drop.hasUrls) page.receive(drop.urls.map(u=>u.toString())) } }
    }
    Flow {
        Layout.fillWidth: true; Layout.preferredHeight: implicitHeight; spacing: 4
        ActionButton { colors: page.colors; visible: !page.readOnly; text: labels.files; onClicked: files.open() }
        ActionButton { colors: page.colors; visible: !page.readOnly; text: labels.folder; onClicked: folder.open() }
        ActionButton { colors: page.colors; text: labels.open; onClicked: page.openFolder() }
        ActionButton { colors: page.colors; text: labels.refresh; onClicked: page.refresh() }
        ActionButton { colors: page.colors; visible: !page.readOnly; enabled: !!page.selected.length; text: labels.erase; onClicked: page.eraseRequested() }
    }
    InlineConfirm {
        objectName: "packConfirmDelete"
        visible: page.confirmDeleteVisible
        colors: page.colors
        prompt: page.confirmDeleteText
        confirmText: page.labels.confirmDelete
        cancelText: page.labels.cancelDelete
        confirmObjectName: "packConfirmDeleteYes"
        cancelObjectName: "packConfirmDeleteCancel"
        onConfirmed: {
            page.confirmDeleteVisible = false
            page.erase()
        }
        onCancelled: page.confirmDeleteVisible = false
    }
    FileDialog { id: files; fileMode: FileDialog.OpenFiles; nameFilters: page.filters; onAccepted: page.receive(selectedFiles.map(u=>u.toString())) }
    FolderDialog { id: folder; onAccepted: page.receive([selectedFolder.toString()]) }
    Label { Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText; text: labels.hint }
}
