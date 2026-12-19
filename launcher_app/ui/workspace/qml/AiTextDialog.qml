import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: panel
    required property var colors
    required property string prompt
    required property string initialText
    required property string acceptText
    required property string cancelText
    required property bool editable
    required property bool confirmOnly
    property alias value: body.text
    property bool accepted: false
    signal dismiss()
    property string extraLabel: ""
    signal extraRequested()
    color: colors.bg1
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        Label { Layout.fillWidth: true; text: panel.prompt; color: panel.colors.text; wrapMode: Text.Wrap }
        ScrollView {
            visible: !panel.confirmOnly; Layout.fillHeight: true; Layout.fillWidth: true
            TextArea {
                id: body
                text: panel.initialText; color: panel.colors.text; readOnly: !panel.editable
                wrapMode: TextEdit.Wrap; selectByMouse: true; textFormat: TextEdit.PlainText
                Component.onCompleted: if (panel.editable) forceActiveFocus()
            }
        }
        RowLayout {
            Layout.alignment: Qt.AlignRight
            ActionButton { colors: panel.colors; visible: !!panel.extraLabel; text: panel.extraLabel; onClicked: panel.extraRequested() }
            ActionButton { colors: panel.colors; visible: panel.editable || panel.confirmOnly; text: panel.cancelText; onClicked: panel.dismiss() }
            ActionButton { colors: panel.colors; text: panel.acceptText; onClicked: { panel.accepted = true; panel.dismiss() } }
        }
    }
    Shortcut { sequence: "Escape"; onActivated: panel.dismiss() }
}
