import QtQuick

Item {
    id: pin
    required property var colors

    AiPinGlyph {
        objectName: "pinCanvas"
        anchors.fill: parent
        strokeColor: pin.colors.accent
    }
}
