import QtQuick
import QtQuick.Controls.Basic

// Compact numeric field sharing AppComboBox / AppTextField's surface.
// The value stays on the left; both steppers live together on the right.
SpinBox {
    id: control
    implicitHeight: 34
    implicitWidth: 120
    readonly property int stepperWidth: 26
    readonly property int stepperHeight: 14
    leftPadding: control.mirrored ? 10 + stepperWidth + 4 : 10
    rightPadding: control.mirrored ? 10 : 10 + stepperWidth + 4

    background: Rectangle {
        implicitHeight: 34
        implicitWidth: 120
        radius: 10
        color: Qt.alpha(control.palette.base, 0.72)
        border.width: control.activeFocus ? 1 : 0
        border.color: control.palette.highlight
        opacity: control.enabled ? 1 : 0.6
    }

    contentItem: TextInput {
        objectName: "spinValue"
        z: 2
        text: control.displayText
        clip: width < implicitWidth
        padding: 0
        font: control.font
        color: control.palette.text
        selectionColor: control.palette.highlight
        selectedTextColor: control.palette.highlightedText
        horizontalAlignment: control.mirrored ? Text.AlignRight : Text.AlignLeft
        verticalAlignment: Text.AlignVCenter
        readOnly: !control.editable
        validator: control.validator
        inputMethodHints: control.inputMethodHints
    }

    up.indicator: Rectangle {
        objectName: "spinUp"
        x: control.mirrored ? 4 : control.width - width - 4
        y: 2
        width: control.stepperWidth
        height: control.stepperHeight
        radius: 7
        enabled: control.enabled && control.value < control.to
        color: !enabled ? Qt.alpha(control.palette.button, 0.35)
               : control.up.pressed ? control.palette.mid
               : control.up.hovered ? Qt.alpha(control.palette.highlight, 0.18)
               : Qt.alpha(control.palette.button, 0.72)
        Text {
            anchors.centerIn: parent
            text: "+"
            font.pixelSize: 16
            font.bold: true
            color: parent.enabled ? control.palette.buttonText : control.palette.mid
        }
    }

    down.indicator: Rectangle {
        objectName: "spinDown"
        x: control.mirrored ? 4 : control.width - width - 4
        y: control.height - height - 2
        width: control.stepperWidth
        height: control.stepperHeight
        radius: 7
        enabled: control.enabled && control.value > control.from
        color: !enabled ? Qt.alpha(control.palette.button, 0.35)
               : control.down.pressed ? control.palette.mid
               : control.down.hovered ? Qt.alpha(control.palette.highlight, 0.18)
               : Qt.alpha(control.palette.button, 0.72)
        Text {
            anchors.centerIn: parent
            text: "\u2212"
            font.pixelSize: 16
            font.bold: true
            color: parent.enabled ? control.palette.buttonText : control.palette.mid
        }
    }
}
