import QtQuick
import QtQuick.Controls.Basic

Item {
    id: root
    required property var colors
    required property string heading
    required property string closeLabel
    readonly property rect pageBounds: Qt.rect(
        taskWorkspace.x,
        taskWorkspace.y + taskWorkspace.headerHeight,
        taskWorkspace.width,
        Math.max(0, taskWorkspace.height - taskWorkspace.headerHeight))

    Rectangle {
        anchors.fill: parent
        color: root.colors.panel_bg
        border.color: root.colors.panel_border
        radius: 12
    }
    Label {
        id: header
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.leftMargin: 12
        anchors.rightMargin: 12
        height: 28
        text: root.heading
        color: root.colors.text
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
        textFormat: Text.PlainText
    }
    TaskWorkspace {
        id: taskWorkspace
        objectName: "embeddedTasks"
        anchors.top: header.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: 8
        anchors.topMargin: 2
        colors: root.colors
        closeLabel: root.closeLabel
        closable: true
    }
}
