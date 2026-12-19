import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

ColumnLayout {
    id: editor
    required property var colors
    required property var labels
    property string jvmArguments
    property bool instance
    property bool inherited
    property bool expanded
    signal edited()
    SettingsPage.PreferenceSwitch {
        colors: editor.colors; objectName: "jvmAdvanced"
        text: editor.labels.advanced; checked: editor.expanded
        onToggled: editor.expanded = checked
    }
    ColumnLayout {
        Layout.fillWidth: true
        visible: editor.expanded
        opacity: visible ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: editor.colors.motion ? 130 : 0 } }
        SettingsPage.PreferenceSwitch {
            colors: editor.colors; objectName: "jvmInherit"
            visible: editor.instance; text: editor.labels.inherit
            checked: editor.inherited
            onToggled: { editor.inherited = checked; editor.edited() }
        }
        ScrollView {
            Layout.fillWidth: true; Layout.preferredHeight: 90
            contentWidth: availableWidth
            clip: true
            TextArea {
                objectName: "jvmArguments"
                enabled: !editor.instance || !editor.inherited
                text: editor.jvmArguments; color: editor.colors.text
                placeholderTextColor: editor.colors.muted
                placeholderText: editor.labels.placeholder
                selectByMouse: true; wrapMode: TextEdit.Wrap
                onTextChanged: if (activeFocus && editor.jvmArguments !== text) { editor.jvmArguments = text; editor.edited() }
                background: Rectangle { radius: 8; color: editor.colors.bg1; border.color: editor.colors.btn_border }
            }
        }
        Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: editor.labels.hint; color: editor.colors.muted }
    }
}
