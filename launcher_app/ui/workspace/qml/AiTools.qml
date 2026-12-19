import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: panel
    property bool embedded: false
    ResourceBackdrop { visible: !embedded; surface: panel; colors: panel.colors; tint: panel.colors.chat_toolbar }
    required property var colors
    required property var actions
    property string statusText: ""
    property color statusColor: colors.muted
    property string targetText: ""
    property bool focusMode: false
    signal action(string key)
    Label {
        visible: panel.focusMode && !!text
        text: panel.targetText
        Layout.fillWidth: true; color: panel.colors.muted; wrapMode: Text.Wrap
    }
    RowLayout {
        Layout.fillWidth: true
        visible: !!panel.statusText || panel.actions.length > 0
        Label { visible: !!panel.statusText; text: panel.statusText; Layout.fillWidth: true; color: panel.statusColor; wrapMode: Text.Wrap }
        Repeater {
            model: panel.actions
            ActionButton {
                required property var modelData
                colors: panel.colors
                visible: !modelData.focusOnly || panel.focusMode
                text: modelData.text
                ToolTip.text: modelData.tip
                ToolTip.visible: hovered
                onClicked: panel.action(modelData.key)
            }
        }
    }
}
