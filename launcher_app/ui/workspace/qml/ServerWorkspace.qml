import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

SplitView {
    id: page
    ResourceBackdrop { surface: page; colors: page.colors }
    required property var colors
    required property var labels
    orientation: Qt.Vertical
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    handle: Rectangle {
        implicitHeight: 7
        color: "transparent"
        Rectangle {
            anchors.centerIn: parent; width: 48; height: 3; radius: 1.5
            color: parent.SplitHandle.hovered ? page.colors.accent : page.colors.btn_border
        }
    }
    ServerList {
        objectName: "serverList"; colors: page.colors; labels: page.labels
        SplitView.preferredHeight: page.height * 0.4; SplitView.minimumHeight: 60
    }
    ColumnLayout {
        SplitView.fillHeight: true; SplitView.minimumHeight: 135
        ServerTask { objectName: "serverTask"; Layout.fillWidth: true; colors: page.colors; status: page.labels.ready }
        ServerLog { objectName: "serverLog"; Layout.fillWidth: true; Layout.fillHeight: true; colors: page.colors; labels: page.labels }
        ServerCommand { objectName: "serverCommand"; Layout.fillWidth: true; colors: page.colors; hint: page.labels.command; sendLabel: page.labels.send }
    }
}
