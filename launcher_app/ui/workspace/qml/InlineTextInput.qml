import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: root
    property var colors
    property string prompt: ""
    property string value: ""
    property string placeholder: ""
    property string confirmText: ""
    property string cancelText: ""
    property string confirmObjectName: ""
    property string cancelObjectName: ""
    spacing: 0
    signal confirmed(string value)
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
            RowLayout {
                spacing: 6
                AppTextField {
                    id: input
                    Layout.fillWidth: true
                    text: root.value
                    placeholderText: root.placeholder
                    selectByMouse: true
                    onTextEdited: root.value = text
                    onAccepted: root.confirmed(input.text.trim())
                }
                ActionButton {
                    objectName: root.confirmObjectName
                    colors: root.colors
                    text: root.confirmText
                    onClicked: root.confirmed(input.text.trim())
                }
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
