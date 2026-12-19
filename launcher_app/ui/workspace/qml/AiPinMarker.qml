import QtQuick

Item {
    id: marker
    required property var colors
    signal clicked()

    Rectangle {
        anchors.fill: parent
        radius: 4
        color: mouse.containsMouse ? marker.colors.chat_toolbar : "transparent"
    }
    AiPinGlyph {
        anchors.fill: parent
        anchors.margins: 1
        strokeColor: marker.colors.accent
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: marker.clicked()
    }
}
