import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

SettingsPage {
    id: page
    required property var labels
    required property bool notifications
    property bool restored
    signal action(string name)
    signal edited()
    signal editFinished()
    component Heading: Label {
        Layout.fillWidth: true
        font.pixelSize: 18; font.bold: true
        wrapMode: Text.Wrap; textFormat: Text.PlainText
    }
    component Help: Label {
        Layout.fillWidth: true
        wrapMode: Text.Wrap; textFormat: Text.PlainText
        color: page.colors.muted
    }
    component Command: ActionButton {
        required property string command
        colors: page.colors
        onClicked: page.action(command)
    }

    Heading { text: labels.maintenance }
    Help { text: labels.intro }
    SettingsPage.PreferenceSwitch {
        colors: page.colors
        text: labels.notifications; checked: page.notifications
        onToggled: { page.notifications = checked; page.edited() }
    }
    Help { text: labels.notificationHint }
    Flow {
        Layout.fillWidth: true; Layout.preferredHeight: implicitHeight; spacing: 6
        Command { text: labels.update; command: "update" }
        Command { text: labels.changelog; command: "changelog" }
        Command { text: labels.guide; command: "guide" }
    }
    Command {
        text: page.restored ? labels.restored : labels.reset
        command: "reset"
        ToolTip.visible: hovered
        ToolTip.text: labels.resetHint
    }
    Heading { text: labels.cache }
    Help { text: labels.cacheHint }
    Flow {
        Layout.fillWidth: true; Layout.preferredHeight: implicitHeight; spacing: 6
        Command { text: labels.icons; command: "icons" }
        Command { text: labels.desc; command: "desc" }
    }
}
