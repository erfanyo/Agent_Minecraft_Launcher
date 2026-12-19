import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

Rectangle {
    id: page
    required property var colors
    required property string heading
    required property string summary
    property var files: []
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    color: colors.panel_bg
    radius: 14
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        Text {
            Layout.fillWidth: true
            text: page.heading
            textFormat: Text.PlainText
            color: page.colors.text
            font.pixelSize: 22
            font.weight: Font.DemiBold
        }
        ScrollView {
            id: scroll
            Layout.fillWidth: true
            Layout.fillHeight: !page.files.length
            contentWidth: availableWidth
            clip: true
            TextArea {
                readOnly: true
                selectByMouse: true
                wrapMode: TextEdit.Wrap
                textFormat: TextEdit.PlainText
                color: page.colors.text
                text: page.summary
                background: null
            }
        }
        ListView {
            visible: page.files.length > 0
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            model: page.files
            ScrollBar.vertical: ScrollBar {}
            delegate: Text {
                required property var modelData
                width: ListView.view.width - 16
                padding: 4
                color: page.colors.text
                textFormat: Text.PlainText
                wrapMode: Text.WrapAnywhere
                leftPadding: 18
                text: modelData.caption
                Rectangle {
                    anchors.left: parent.left
                    anchors.verticalCenter: parent.verticalCenter
                    width: 8; height: 8; radius: 4
                    color: modelData.disabled ? page.colors.danger : page.colors.success
                }
            }
        }
    }
}
