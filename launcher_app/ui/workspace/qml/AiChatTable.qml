import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: table
    required property var colors
    property string title: ""
    property var columns: []
    property var rows: []
    property var cells: []
    property int columnCount: 0
    spacing: 4

    Text {
        visible: table.title.length > 0
        Layout.fillWidth: true
        Layout.preferredHeight: visible ? implicitHeight : 0
        text: table.title
        textFormat: Text.PlainText
        font.bold: true
        color: table.colors.muted
        wrapMode: Text.Wrap
    }

    GridLayout {
        visible: table.cells.length > 0
        Layout.fillWidth: true
        columns: Math.max(1, table.columnCount)
        rowSpacing: 1
        columnSpacing: 1

        Repeater {
            model: table.cells
            delegate: Rectangle {
                required property var modelData
                Layout.fillWidth: true
                Layout.preferredHeight: cellText.implicitHeight + 8
                color: modelData.header || modelData.alternate ? table.colors.btn_bg : "transparent"
                border.width: 1
                border.color: table.colors.btn_border
                Text {
                    id: cellText
                    anchors { left: parent.left; right: parent.right; top: parent.top; margins: 4 }
                    text: modelData.text
                    textFormat: Text.PlainText
                    wrapMode: Text.Wrap
                    font.bold: modelData.header
                    color: table.colors.text
                }
            }
        }
    }
}
