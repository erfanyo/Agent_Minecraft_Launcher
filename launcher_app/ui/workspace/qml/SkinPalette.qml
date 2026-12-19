import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: palette
    required property var colors
    property color selectedColor: "#527e91"
    property real selectedHue: 0.54
    signal picked(color value)

    Rectangle {
        id: field
        Layout.fillWidth: true
        Layout.fillHeight: true
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "white" }
            GradientStop { position: 1; color: Qt.hsva(palette.selectedHue, 1, 1, 1) }
        }
        Rectangle {
            anchors.fill: parent
            gradient: Gradient {
                GradientStop { position: 0; color: "transparent" }
                GradientStop { position: 1; color: "black" }
            }
        }
        Rectangle {
            width: 9; height: 9; radius: 5
            x: palette.selectedColor.hsvSaturation * (field.width - 1) - 4
            y: (1 - palette.selectedColor.hsvValue) * (field.height - 1) - 4
            color: "transparent"; border.color: "white"; border.width: 2
        }
        MouseArea {
            anchors.fill: parent
            function sample(x, y) {
                palette.picked(Qt.hsva(palette.selectedHue,
                    Math.max(0, Math.min(1, x / Math.max(1, width - 1))),
                    1 - Math.max(0, Math.min(1, y / Math.max(1, height - 1))), 1))
            }
            onPressed: mouse => sample(mouse.x, mouse.y)
            onPositionChanged: mouse => { if (pressed) sample(mouse.x, mouse.y) }
        }
    }
    Slider {
        id: hue
        Layout.fillWidth: true
        value: palette.selectedHue
        to: 359 / 360
        Accessible.name: qsTr("色相")
        onMoved: {
            palette.selectedHue = value
            palette.picked(Qt.hsva(value, palette.selectedColor.hsvSaturation, palette.selectedColor.hsvValue, 1))
        }
        background: Rectangle {
            x: hue.leftPadding; y: (hue.height - height) / 2
            width: hue.availableWidth; height: 8; radius: 4
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "red" }
                GradientStop { position: 0.17; color: "yellow" }
                GradientStop { position: 0.33; color: "lime" }
                GradientStop { position: 0.5; color: "cyan" }
                GradientStop { position: 0.67; color: "blue" }
                GradientStop { position: 0.83; color: "magenta" }
                GradientStop { position: 1; color: "red" }
            }
        }
    }
    AppTextField {
        Layout.fillWidth: true
        objectName: "hexInput"
        text: palette.selectedColor.toString()
        maximumLength: 7
        Accessible.name: qsTr("颜色代码")
        onEditingFinished: {
            if (/^#[0-9a-f]{6}$/i.test(text)) palette.picked(text)
            text = Qt.binding(function() { return palette.selectedColor.toString() })
        }
    }
}
