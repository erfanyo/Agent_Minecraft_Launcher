import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

SettingsPage {
    id: page
    required property var labels
    required property var providers
    required property var providerTypes
    required property string gpu
    required property string builtinStatus
    required property bool autoDownload
    property bool downloading
    property bool builtinOpen
    signal changeGpu(string value)
    signal download()
    signal addProvider(string identity)
    signal removeProvider(string identity)
    signal expandedProvider(string identity, bool opened)
    signal editProvider(string identity, string field, string value)
    signal editRow(string identity, int index, string field, var value)
    signal rowsAction(string identity, string action, int index)
    signal replaceRows(string identity, var rows)
    signal fetchStatus(string identity, bool busy, string message)
    signal providerStatus(string identity, bool available, string message)

    RowLayout {
        Layout.fillWidth: true
        Label { Layout.fillWidth: true; text: page.labels.builtin; font.bold: true; font.pixelSize: 17 }
        ActionButton { colors: page.colors; text: page.builtinOpen ? page.labels.fold : page.labels.edit; onClicked: page.builtinOpen = !page.builtinOpen }
    }
    ColumnLayout {
        visible: page.builtinOpen; Layout.fillWidth: true
        Label { Layout.fillWidth: true; text: page.builtinStatus; wrapMode: Text.Wrap }
        Label { text: page.labels.backend }
        KeyPicker {
            model: page.labels.gpus; selectedKey: page.gpu
            onActivated: { page.gpu = currentValue; page.changeGpu(currentValue) }
        }
        SettingsPage.PreferenceSwitch {
            objectName: "localAutoDownload"
            colors: page.colors
            checked: page.autoDownload
            text: page.labels.autoDownload
            onToggled: page.autoDownload = checked
        }
        Label {
            Layout.fillWidth: true
            text: page.labels.autoDownloadHint
            wrapMode: Text.Wrap
            color: page.colors.muted
        }
        ActionButton { colors: page.colors; text: page.labels.download; enabled: !page.downloading; onClicked: page.download() }
        Label { Layout.fillWidth: true; text: page.labels.builtinHelp; wrapMode: Text.Wrap; color: page.colors.muted }
    }
    Repeater {
        model: page.providers
        ModelProvider {
            required property var modelData
            Layout.fillWidth: true
            dataRow: modelData; host: page
        }
    }
    RowLayout {
        Layout.fillWidth: true
        AppComboBox {
            id: picker
            objectName: "modelProviderPicker"
            Layout.fillWidth: true
            model: page.providerTypes
            textRole: "label"
            valueRole: "key"
            onActivated: page.addProvider(currentValue)
        }
        ActionButton {
            objectName: "addModelButton"
            colors: page.colors
            text: page.labels.add
            onClicked: picker.popup.open()
        }
    }
    Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: labels.help; color: page.colors.muted }
}
