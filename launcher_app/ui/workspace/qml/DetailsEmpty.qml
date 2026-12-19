import QtQuick

Text {
    required property var colors
    property string message
    text: message
    color: colors.muted
    wrapMode: Text.Wrap
    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter
    Accessible.role: Accessible.StaticText
    Accessible.name: message
}
