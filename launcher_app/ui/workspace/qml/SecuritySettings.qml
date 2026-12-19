import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

SettingsPage {
    id: page
    required property var labels
    required property bool defenderScan
    property bool scanRunning
    property string scanStatus
    required property string statusText
    required property bool allowed
    required property string token
    property bool busy
    signal scanRequested()
    signal setupRequested()
    signal edited()
    signal editFinished()

    component Heading: Label {
        Layout.fillWidth: true
        font.pixelSize: 18; font.bold: true
        wrapMode: Text.Wrap; textFormat: Text.PlainText
    }
    component Hint: Label {
        Layout.fillWidth: true
        wrapMode: Text.Wrap; textFormat: Text.PlainText
        color: page.colors.muted
    }

    Heading { text: page.labels.archiveSafety }
    SettingsPage.PreferenceSwitch {
        objectName: "defenderScan"; colors: page.colors
        checked: page.defenderScan; text: page.labels.defenderScan
        onToggled: { page.defenderScan = checked; page.edited() }
    }
    Hint { text: page.labels.defenderHint }
    ActionButton {
        objectName: "scanArchive"; colors: page.colors; alignStart: true; Layout.fillWidth: true
        text: page.labels.scanArchive; enabled: !page.scanRunning
        onClicked: page.scanRequested()
    }
    Hint { objectName: "scanStatus"; visible: !!text; text: page.scanStatus }

    Heading { text: page.labels.browserAssistant }
    Label {
        Layout.fillWidth: true
        wrapMode: Text.Wrap; textFormat: Text.PlainText
        text: page.labels.info
    }
    Label {
        Layout.fillWidth: true
        wrapMode: Text.Wrap; textFormat: Text.PlainText
        text: page.statusText; color: page.colors.muted
    }
    ActionButton {
        colors: page.colors; enabled: !page.busy
        text: page.busy ? page.labels.preparing : page.labels.setup
        onClicked: page.setupRequested()
    }
    SettingsPage.PreferenceSwitch {
        colors: page.colors; text: page.labels.allow; checked: page.allowed
        onToggled: { page.allowed = checked; page.edited() }
    }
    AppTextField {
        Layout.fillWidth: true
        echoMode: TextInput.Password
        selectByMouse: true
        text: page.token
        placeholderText: page.labels.token
        Accessible.name: page.labels.token
        onTextEdited: { page.token = text; page.edited() }
        onEditingFinished: page.editFinished()
    }
}
