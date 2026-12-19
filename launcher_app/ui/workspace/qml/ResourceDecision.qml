import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: page
    required property var colors
    required property var options
    required property var labels
    property bool editing: false
    property alias value: input.text
    property int result: -1
    signal dismiss()
    color: colors.bg1
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 16
        Label { Layout.fillWidth: true; textFormat: Text.PlainText; text: page.labels.prompt; wrapMode: Text.Wrap; color: page.colors.text }
        AppTextField {
            id: input; visible: page.editing; Layout.fillWidth: true; Accessible.name: page.labels.prompt
            Component.onCompleted: if (page.editing) { forceActiveFocus(); selectAll() }
            onAccepted: { page.result = 0; page.dismiss() }
        }
        AppComboBox { id: choice; Layout.fillWidth: true; visible: page.options.length > 0; model: page.options }
        Item { Layout.fillHeight: true }
        RowLayout {
            Layout.alignment: Qt.AlignRight
            ActionButton { colors: page.colors; text: page.labels.cancel; onClicked: page.dismiss() }
            ActionButton { colors: page.colors; text: page.labels.ok; onClicked: { page.result = Math.max(0,choice.currentIndex); page.dismiss() } }
        }
    }
    Shortcut { sequence: "Escape"; onActivated: page.dismiss() }
}
