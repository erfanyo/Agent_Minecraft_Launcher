import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

SettingsPage {
    id: page
    required property var labels
    required property bool hasFtb
    property var backups: []
    property var saves: []
    property var selectedBackups: []
    property string selectedSave
    property string message
    property bool confirmVisible: false
    property string confirmText: ""
    signal makeBackup()
    signal openBackups()
    signal removeBackups()
    signal removeBackupsRequested()
    signal refresh()
    signal applyInterval(int minutes)
    signal openSave()
    signal removeSave()
    signal removeSaveRequested()
    signal confirmPending()
    component Heading: Label { Layout.fillWidth: true; font.pixelSize: 18; font.bold: true }
    component Entries: ListView {
        Layout.fillWidth: true; Layout.preferredHeight: Math.max(40, Math.min(6, count) * 40)
        clip: true; boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {}
    }
    Heading { text: labels.backups }
    Entries {
        id: history; model: page.backups
        delegate: ActionButton {
            required property var modelData
            required property int index
            width: history.width; height: 38; colors: page.colors; alignStart: true
            arrowView: history; arrowIndex: index; text: modelData.label
            selected: page.selectedBackups.includes(modelData.key)
            onClicked: page.selectedBackups = selected ? page.selectedBackups.filter(s => s !== modelData.key) : page.selectedBackups.concat([modelData.key])
        }
    }
    Flow {
        Layout.fillWidth: true; Layout.preferredHeight: implicitHeight; spacing: 6
        ActionButton { colors: page.colors; text: labels.backup; primary: true; onClicked: page.makeBackup() }
        ActionButton { colors: page.colors; text: labels.folder; onClicked: page.openBackups() }
        ActionButton { colors: page.colors; text: labels.remove; enabled: page.selectedBackups.length > 0; onClicked: page.removeBackupsRequested() }
        ActionButton { colors: page.colors; text: labels.refresh; onClicked: page.refresh() }
    }
    Heading { visible: page.hasFtb; text: labels.ftb }
    Flow {
        visible: page.hasFtb; Layout.fillWidth: true; Layout.preferredHeight: implicitHeight; spacing: 6
        Label { text: labels.interval; color: page.colors.text }
        AppSpinBox { id: interval; from: 1; to: 1440; value: 30; editable: true; Accessible.name: labels.interval }
        ActionButton { colors: page.colors; text: labels.apply; onClicked: page.applyInterval(interval.value) }
    }
    Heading { text: labels.saves }
    Entries {
        id: worlds; model: page.saves
        delegate: ActionButton {
            required property string modelData
            required property int index
            width: worlds.width; height: 38; colors: page.colors; alignStart: true
            arrowView: worlds; arrowIndex: index; text: modelData; selected: page.selectedSave === modelData
            onClicked: page.selectedSave = modelData
        }
    }
    Flow {
        Layout.fillWidth: true; Layout.preferredHeight: implicitHeight; spacing: 6
        ActionButton { colors: page.colors; text: labels.openSave; enabled: !!page.selectedSave; onClicked: page.openSave() }
        ActionButton { colors: page.colors; text: labels.deleteSave; enabled: !!page.selectedSave; onClicked: page.removeSaveRequested() }
    }
    InlineConfirm {
        objectName: "backupConfirm"
        visible: page.confirmVisible
        colors: page.colors
        prompt: page.confirmText
        confirmText: page.labels.confirmDelete
        cancelText: page.labels.cancelDelete
        confirmObjectName: "backupConfirmDelete"
        cancelObjectName: "backupConfirmCancel"
        onConfirmed: {
            page.confirmVisible = false
            page.confirmPending()
        }
        onCancelled: page.confirmVisible = false
    }
    Label { Layout.fillWidth: true; text: page.message; wrapMode: Text.Wrap; textFormat: Text.PlainText; visible: text.length > 0 }
}
