import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: root
    required property var colors
    required property string heading
    ColumnLayout {
        anchors.fill: parent
        spacing: 2
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 26
            color: root.colors.panel_bg
            border.color: root.colors.panel_border
            radius: 8
            Label {
                anchors.fill: parent
                anchors.leftMargin: 10
                anchors.rightMargin: 10
                text: root.heading
                color: root.colors.text
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideRight
                textFormat: Text.PlainText
            }
        }
        Confirmation {
            objectName: "confirmationForm"
            Layout.fillWidth: true
            Layout.fillHeight: true
            colors: root.colors
        }
    }
}
