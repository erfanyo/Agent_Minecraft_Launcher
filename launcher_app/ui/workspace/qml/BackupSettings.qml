import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

SettingsPage {
    id: page
    required property bool remind
    required property bool automatic
    required property var labels
    signal edited()

    Label {
        Layout.fillWidth: true
        text: page.labels.title
        font.pixelSize: 20
        font.bold: true
        wrapMode: Text.Wrap
    }
    SettingsPage.PreferenceSwitch {
        colors: page.colors
        objectName: "backupRemind"
        text: page.labels.remind
        checked: page.remind
        onToggled: { page.remind = checked; page.edited() }
    }
    Label {
        Layout.fillWidth: true
        text: page.labels.remindHint
        wrapMode: Text.Wrap
        color: page.colors.muted
    }
    SettingsPage.PreferenceSwitch {
        colors: page.colors
        objectName: "backupAutomatic"
        text: page.labels.automatic
        checked: page.automatic
        onToggled: { page.automatic = checked; page.edited() }
    }
    Label {
        Layout.fillWidth: true
        text: page.labels.automaticHint
        wrapMode: Text.Wrap
        color: page.colors.muted
    }
    Label { Layout.fillWidth: true; text: page.labels.location; wrapMode: Text.Wrap }
}
