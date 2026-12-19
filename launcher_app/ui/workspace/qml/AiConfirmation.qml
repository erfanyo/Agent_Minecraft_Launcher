import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: panel
    required property var colors
    required property var labels
    required property string preview
    property alias remember: rememberBox.checked
    signal decision(bool allow)
    signal stop()
    implicitHeight: form.implicitHeight + 16
    color: colors.bg1; radius: 8; border.color: colors.panel_border
    ColumnLayout {
        id: form
        anchors.fill: parent; anchors.margins: 8
        Label { text: panel.labels.heading; color: panel.colors.text; Layout.fillWidth: true; wrapMode: Text.Wrap }
        ScrollView {
            Layout.fillWidth: true; Layout.preferredHeight: 92
            TextArea { text: panel.preview; color: panel.colors.text; readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap; textFormat: TextEdit.PlainText }
        }
        CheckBox { id: rememberBox; text: panel.labels.remember; palette.windowText: panel.colors.text }
        RowLayout {
            ActionButton { colors: panel.colors; text: panel.labels.approve; onClicked: panel.decision(true) }
            ActionButton { colors: panel.colors; text: panel.labels.decline; onClicked: panel.decision(false) }
            ActionButton { objectName: "stop"; colors: panel.colors; text: panel.labels.stop; onClicked: panel.stop() }
        }
    }
}
