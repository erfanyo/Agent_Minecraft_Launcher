import QtQuick
import QtQuick.Layouts

Rectangle {
    id: row
    required property var colors
    required property string name
    required property string accessibleName
    required property bool enabledPlugin
    signal toggle(bool enabled)
    color: colors.panel_bg; radius: 10
    SettingsPage.PreferenceSwitch {
        colors: row.colors; anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10
        text: row.name; Accessible.name: row.accessibleName
        checked: row.enabledPlugin; onToggled: row.toggle(checked)
    }
}
