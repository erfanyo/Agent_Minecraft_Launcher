import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

Rectangle {
    id: page
    required property var colors
    required property var labels
    required property var groups
    property var commands: []
    property string message
    signal send(string command)
    signal copyRequested(string command)
    signal add(string title, string command)
    signal remove(int index, string title, string command)
    signal added()
    color: "transparent"
    GridLayout {
        anchors.fill: parent
        columns: page.width < 680 ? 1 : 2
        CommandTemplates {
            Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 540
            colors: page.colors; labels: page.labels; groups: page.groups
            onSend: command => page.send(command)
            onCopyRequested: command => page.copyRequested(command)
        }
        SettingsPage {
            id: custom
            Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 350
            colors: page.colors
            property bool editing
            property bool confirming
            readonly property var selected: page.commands[picker.currentIndex]
            Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: page.labels.custom; font.bold: true }
            AppComboBox { id: picker; Layout.fillWidth: true; model: page.commands; textRole: "name"; onCurrentIndexChanged: custom.confirming = false }
            Label { Layout.fillWidth: true; textFormat: Text.PlainText; wrapMode: Text.WrapAnywhere; text: custom.selected?.command || "" }
            Flow {
                Layout.fillWidth: true; Layout.preferredHeight: implicitHeight; spacing: 4
                ActionButton { colors: page.colors; text: page.labels.add; onClicked: { custom.editing = true; custom.confirming = false; titleField.forceActiveFocus() } }
                ActionButton { colors: page.colors; text: page.labels.send; enabled: !!custom.selected; onClicked: page.send(custom.selected.command) }
                ActionButton { colors: page.colors; text: page.labels.copy; enabled: !!custom.selected; onClicked: page.copyRequested(custom.selected.command) }
                ActionButton { colors: page.colors; text: page.labels.remove; enabled: !!custom.selected; onClicked: custom.confirming = true }
            }
            Label { visible: custom.confirming; text: page.labels.question }
            RowLayout {
                visible: custom.confirming
                ActionButton { colors: page.colors; text: page.labels.cancel; onClicked: custom.confirming = false }
                ActionButton { colors: page.colors; text: page.labels.confirm; onClicked: { custom.confirming = false; page.remove(picker.currentIndex, custom.selected.name, custom.selected.command) } }
            }
            AppTextField { id: titleField; Layout.fillWidth: true; visible: custom.editing; placeholderText: page.labels.name }
            TextArea { id: body; Layout.fillWidth: true; visible: custom.editing; placeholderText: page.labels.body; wrapMode: TextEdit.Wrap }
            RowLayout {
                visible: custom.editing
                ActionButton { colors: page.colors; text: page.labels.confirm; enabled: !!titleField.text.trim() && !!body.text.trim(); onClicked: page.add(titleField.text.trim(), body.text.trim()) }
                ActionButton { colors: page.colors; text: page.labels.cancel; onClicked: { custom.editing = false; titleField.clear(); body.clear() } }
            }
            Connections { target: page; function onAdded() { custom.editing = false; titleField.clear(); body.clear(); picker.currentIndex = page.commands.length - 1 } }
            Label { Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText; text: page.message; visible: !!text }
        }
    }
}
