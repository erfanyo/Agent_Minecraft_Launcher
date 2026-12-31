import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

ColumnLayout {
    id: meter
    required property var colors
    required property var stats
    readonly property var shades: ["#d79b45", "#9b72cf", "#42a5c6"]
    spacing: 7
    Label { text: meter.stats.title; color: meter.colors.text; font.bold: true }
    Flow {
        Layout.fillWidth: true; Layout.preferredHeight: implicitHeight; spacing: 12
        Repeater {
            model: meter.stats.legend
            Text { required property int index; required property string modelData; color: meter.shades[index]; text: "■  " + modelData }
        }
    }
    Rectangle {
        Layout.fillWidth: true; implicitHeight: 14
        color: meter.colors.bg1; clip: true
        Accessible.name: meter.stats.description
        Row {
            Repeater {
                model: meter.stats.fractions
                Rectangle {
                    required property int index; required property real modelData
                    width: Math.min(modelData, 1) * parent.parent.width
                    height: 14; color: meter.shades[index]
                }
            }
        }
        HoverHandler { id: hover }
        AppToolTip {
            visible: hover.hovered && meter.stats.hint.length > 0
            text: meter.stats.hint
        }
    }
    Label { Layout.fillWidth: true; text: meter.stats.description; color: meter.colors.text; wrapMode: Text.Wrap; textFormat: Text.PlainText }
}
