import QtQuick

Rectangle {
    required property var colors
    color: "transparent"
    border.color: colors.accent
    border.width: 2
    radius: 4
}
