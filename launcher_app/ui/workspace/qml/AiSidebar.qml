import QtQuick
import QtQuick.Layouts

Item {
    id: sidebar
    required property var colors
    required property var accountLabels
    required property var sessionLabels
    ResourceBackdrop { surface: sidebar; colors: sidebar.colors; tint: "transparent" }
    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 12
        anchors.rightMargin: 12
        anchors.topMargin: 16
        anchors.bottomMargin: 14
        spacing: 12
        AccountCard {
            objectName: "sidebarAccount"
            Layout.fillWidth: true
            Layout.preferredHeight: 182
            embedded: true
            colors: sidebar.colors
            labels: sidebar.accountLabels
        }
        Sessions {
            objectName: "sidebarSessions"
            Layout.fillWidth: true
            Layout.fillHeight: true
            colors: sidebar.colors
            labels: sidebar.sessionLabels
        }
    }
    Rectangle {
        anchors.right: parent.right
        height: parent.height
        width: 1
        color: sidebar.colors.panel_border
    }
}
