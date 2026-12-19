import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Dialogs
SettingsPage {
    id: page
    required property var labels
    required property var worlds
    required property string serverName
    required property string directory
    required property string filename
    required property string environment
    required property bool canStart
    property bool canCancel: true
    property bool editable: true
    property string world
    property string message
    property bool showProgress
    property bool indeterminate
    property int progress
    property string summary
    property string disabledMods
    property string cancelText: labels.cancel
    property bool confirmPending: false
    property string confirmMessage: ""
    property var confirmChoices: []
    signal start()
    signal cancel()
    signal chooseDirectory(url path)
    signal confirmChoicePicked(string key)
    Label { Layout.fillWidth: true; text: page.labels.heading; font.bold: true }
    Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: page.labels.intro }
    Label { text: page.environment; textFormat: Text.PlainText }
    ColumnLayout {
        enabled: page.editable; Layout.fillWidth: true
        Label { text: page.labels.name }
        AppTextField { Layout.fillWidth: true; text: page.serverName; onTextEdited: page.serverName = text }
        Label { text: page.labels.world }
        AppComboBox { Layout.fillWidth: true; model: page.worlds; textRole: "label"; valueRole: "key"; onActivated: page.world = currentValue }
        Label { text: page.labels.folder }
        RowLayout {
            AppTextField { Layout.fillWidth: true; text: page.directory; onTextEdited: page.directory = text }
            ActionButton { colors: page.colors; text: page.labels.browse; onClicked: chooser.open() }
        }
        Label { text: page.labels.file }
        AppTextField { Layout.fillWidth: true; text: page.filename; onTextEdited: page.filename = text }
    }
    FolderDialog { id: chooser; onAccepted: page.chooseDirectory(selectedFolder) }
    Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: page.labels.warning }
    Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: page.message; textFormat: Text.PlainText }
    ProgressBar { visible: page.showProgress; Layout.fillWidth: true; indeterminate: page.indeterminate; from: 0; to: 1000; value: page.progress }
    Label { visible: text.length; text: page.summary; wrapMode: Text.Wrap; Layout.fillWidth: true }
    Label { visible: text.length; text: page.disabledMods; wrapMode: Text.Wrap; Layout.fillWidth: true; textFormat: Text.PlainText }
    InlineChoice {
        objectName: "conversionReadyConfirm"
        visible: page.confirmPending
        colors: page.colors
        prompt: page.confirmMessage
        options: page.confirmChoices
        choiceObjectPrefix: "conversionReadyChoice"
        cancelText: page.labels.cancel
        cancelObjectName: "conversionReadyCancel"
        onChosen: key => {
            page.confirmPending = false
            page.confirmChoicePicked(key)
        }
        onCancelled: {
            page.confirmPending = false
            page.confirmChoicePicked("cancel")
        }
    }
    RowLayout {
        ActionButton { colors: page.colors; text: page.cancelText; enabled: page.canCancel; onClicked: page.cancel() }
        ActionButton { colors: page.colors; text: page.labels.start; primary: true; enabled: page.canStart; onClicked: page.start() }
    }
}
