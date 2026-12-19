import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

SettingsPage {
    id: page
    required property var labels
    required property string facts
    required property var choices
    required property string warning
    required property string status
    property alias maximum: upper.value
    property alias minimum: lower.value
    property alias extras: args.text
    signal save()
    signal openFolder()
    signal chooseGc(string flag)

    Label { Layout.fillWidth: true; text: page.facts; textFormat: Text.PlainText; wrapMode: Text.Wrap }
    Label { Layout.fillWidth: true; text: page.labels.hint; wrapMode: Text.Wrap }
    GridLayout {
        columns: 2
        Label { text: page.labels.max }
        AppSpinBox { id: upper; from: 1; to: 256; editable: true }
        Label { text: page.labels.min }
        AppSpinBox { id: lower; from: 0; to: 256; editable: true }
    }
    Label { text: page.labels.extra; font.bold: true }
    AppTextField { id: args; Layout.fillWidth: true; placeholderText: page.labels.example }
    Flow {
        Layout.fillWidth: true; spacing: 6
        Repeater {
            model: page.choices
            ActionButton {
                required property var modelData
                text: modelData.label; colors: page.colors
                ToolTip.visible: hovered; ToolTip.text: modelData.flag
                onClicked: page.chooseGc(modelData.flag)
            }
        }
    }
    Label { Layout.fillWidth: true; visible: text.length > 0; text: page.warning; wrapMode: Text.Wrap }
    RowLayout {
        ActionButton { text: page.labels.save; colors: page.colors; primary: true; onClicked: page.save() }
        ActionButton { text: page.labels.open; colors: page.colors; onClicked: page.openFolder() }
    }
    Label { Layout.fillWidth: true; text: page.status; textFormat: Text.PlainText; wrapMode: Text.Wrap }
}
