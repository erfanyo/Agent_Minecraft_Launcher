import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

SettingsPage {
    id: page
    required property var labels
    required property string statusText
    required property bool allowed
    required property string token
    property bool busy
    signal setupRequested()
    signal edited()
    signal editFinished()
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
