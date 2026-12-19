import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: panel

    required property var colors
    required property string pinText
    required property string pinTip
    required property string detailText
    property string hint
    property var records: []
    property string moreText
    signal recordAction(int index, string action)
    signal toggleMore()
    ActionButton {
        objectName: "pinHandle"
        Layout.fillWidth: true
        colors: panel.colors
        text: panel.pinText
        ToolTip.text: panel.pinTip
        ToolTip.visible: hovered
        onClicked: panel.keyboardCapture()
    }
    signal keyboardCapture()
    Label { Layout.fillWidth: true; color: panel.colors.muted; text: panel.hint; wrapMode: Text.Wrap }
    Repeater {
        model: panel.records
        RowLayout {
            required property var modelData
            required property int index
            id: row
            Layout.fillWidth: true
            ActionButton { Layout.fillWidth: true; colors: panel.colors; text: row.modelData.name; ToolTip.text: row.modelData.tip; ToolTip.visible: hovered; onClicked: panel.recordAction(row.index,"locate") }
            ActionButton { colors: panel.colors; text: panel.detailText; onClicked: panel.recordAction(row.index,"preview") }
            ActionButton { colors: panel.colors; text: "×"; onClicked: panel.recordAction(row.index,"remove") }
        }
    }
    ActionButton { Layout.fillWidth: true; colors: panel.colors; visible: !!panel.moreText; text: panel.moreText; onClicked: panel.toggleMore() }
}
