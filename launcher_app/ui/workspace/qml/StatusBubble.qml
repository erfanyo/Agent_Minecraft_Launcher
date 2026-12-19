import QtQuick

Rectangle {
    id: bubble
    required property var colors
    property color outline: colors.accent
    property string marker
    property string message
    readonly property real naturalWidth: caption.implicitWidth + 44
    readonly property real naturalHeight: Math.max(30, caption.contentHeight + 12)
    color: colors.bg1
    radius: 9
    border.color: outline
    Text {
        x: 9; width: 17
        anchors.verticalCenter: parent.verticalCenter
        text: bubble.marker
        color: bubble.outline
        font.bold: true
    }
    Text {
        id: caption
        x: 31; width: Math.max(1, parent.width - 41)
        anchors.verticalCenter: parent.verticalCenter
        color: bubble.colors.text
        text: bubble.message
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
        maximumLineCount: 3
        elide: Text.ElideRight
    }
}
