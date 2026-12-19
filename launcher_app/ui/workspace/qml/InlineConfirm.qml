import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: root
    property var colors
    property string prompt: ""
    property string confirmText: ""
    property string cancelText: ""
    property string confirmObjectName: ""
    property string cancelObjectName: ""
    property bool primary: false
    property string optionText: ""
    property bool optionChecked: false
    property bool singleAction: false
    spacing: 0
    signal confirmed(bool optionChecked)
    signal cancelled()
    function resetOption() {
        optionChecked = false
        optionCheck.checked = false
    }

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
                Layout.fillWidth: true
                spacing: 6
                ActionButton {
                    objectName: root.confirmObjectName
                    colors: root.colors
                    primary: root.primary
                    text: root.confirmText
                    onClicked: root.confirmed(optionCheck.checked)
                }
                ActionButton {
                    objectName: root.cancelObjectName
                    colors: root.colors
                    text: root.cancelText
                    visible: !root.singleAction
                    onClicked: root.cancelled()
                }
                CheckBox {
                    id: optionCheck
                    objectName: "optionCheck"
                    Layout.fillWidth: true
                    visible: root.optionText.length > 0
                    text: root.optionText
                    checked: root.optionChecked
                    palette.text: root.colors.text
                    onToggled: root.optionChecked = checked
                    indicator: Rectangle {
                        implicitWidth: 14
                        implicitHeight: 14
                        x: optionCheck.mirrored ? optionCheck.width - width - optionCheck.rightPadding
                                                : optionCheck.leftPadding
                        y: optionCheck.topPadding + (optionCheck.availableHeight - height) / 2
                        radius: 3
                        color: optionCheck.down ? optionCheck.palette.light : optionCheck.palette.base
                        border.width: optionCheck.visualFocus ? 2 : 1
                        border.color: optionCheck.visualFocus ? optionCheck.palette.highlight
                                                                  : optionCheck.palette.mid
                        Text {
                            anchors.centerIn: parent
                            visible: optionCheck.checked
                            text: "✓"
                            color: optionCheck.palette.text
                            font.pixelSize: 10
                        }
                    }
                }
            }
        }
    }
}
