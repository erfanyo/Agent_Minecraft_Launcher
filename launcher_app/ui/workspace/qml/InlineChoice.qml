import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: root
    property var colors
    property string prompt: ""
    property var options: []
    property string choiceObjectPrefix: "choiceOption"
    property string cancelText: ""
    property string cancelObjectName: ""
    spacing: 0
    signal chosen(string key)
    signal cancelled()

    Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: inner.implicitHeight + 16
        radius: 9
        color: root.colors.panel_bg
        border.width: 1
        border.color: root.colors.btn_border
        ColumnLayout {
            id: inner
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 8
            spacing: 6
            Text {
                Layout.fillWidth: true
                text: root.prompt
                color: root.colors.text
                wrapMode: Text.Wrap
            }
            Flow {
                objectName: "choiceOptionsFlow"
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    id: choiceRepeater
                    objectName: "choiceOptionsRepeater"
                    model: root.options
                    ActionButton {
                        required property var modelData
                        required property int index
                        objectName: root.choiceObjectPrefix + index
                        colors: root.colors
                        text: modelData.label
                        onClicked: root.chosen(modelData.key)
                    }
                }
            }
            RowLayout {
                spacing: 6
                ActionButton {
                    objectName: root.cancelObjectName
                    colors: root.colors
                    text: root.cancelText
                    onClicked: root.cancelled()
                }
            }
        }
    }
}
