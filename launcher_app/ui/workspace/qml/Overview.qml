import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

Rectangle {
    id: card
    required property var colors
    required property string heading
    required property string body
    required property var actions
    property string maintenanceTitle
    property var maintenance: []
    signal maintain(string action)
    signal chosen(int index)
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    radius: 14; color: colors.panel_bg
    ScrollView {
        id: viewport
        anchors.fill: parent; anchors.margins: 16
        contentWidth: availableWidth
        clip: true
        ColumnLayout {
            width: viewport.availableWidth
            spacing: 12
            Text {
                Layout.fillWidth: true; text: card.heading; color: card.colors.text
                font.pixelSize: 22; font.weight: Font.DemiBold
                wrapMode: Text.WrapAnywhere; textFormat: Text.PlainText
            }
            Text {
                Layout.fillWidth: true; text: card.body; color: card.colors.text
                font.pixelSize: 14; lineHeight: 1.2
                wrapMode: Text.Wrap; textFormat: Text.PlainText
            }
            Flow {
                Layout.fillWidth: true; Layout.preferredHeight: implicitHeight
                spacing: 6
                Repeater {
                    model: card.actions
                    ActionButton {
                        required property int index
                        required property string modelData
                        text: modelData; primary: index === 0; colors: card.colors
                        onClicked: card.chosen(index)
                    }
                }
            }
            Text {
                visible: card.maintenance.length > 0
                Layout.fillWidth: true; text: card.maintenanceTitle; color: card.colors.text
                font.pixelSize: 17; font.bold: true
            }
            Flow {
                visible: card.maintenance.length > 0
                Layout.fillWidth: true; Layout.preferredHeight: implicitHeight; spacing: 6
                Repeater {
                    model: card.maintenance
                    ActionButton {
                        required property var modelData
                        colors: card.colors; text: modelData.label
                        ToolTip.visible: hovered; ToolTip.text: modelData.description
                        onClicked: card.maintain(modelData.key)
                    }
                }
            }
        }
    }
}
