import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
SettingsPage {
    id: page
    required property var labels
    property var rows: []
    property string message
    property bool confirming
    signal undo(string entry)
    signal clearConfirmed()
    signal dismiss()
    AppComboBox {
        id: picker; Layout.fillWidth: true; model: page.rows; textRole: "label"
    }
    Label {
        Layout.fillWidth: true; wrapMode: Text.WrapAnywhere; textFormat: Text.PlainText
        text: page.rows[picker.currentIndex]?.details || page.labels.empty
    }
    ActionButton { colors: page.colors; text: labels.undo; enabled: picker.currentIndex >= 0; onClicked: page.undo(page.rows[picker.currentIndex].entry) }
    ActionButton { colors: page.colors; text: labels.clear; enabled: page.rows.length > 0; onClicked: page.confirming = true }
    Label { visible: page.confirming; Layout.fillWidth: true; wrapMode: Text.Wrap; text: labels.confirm }
    RowLayout {
        visible: page.confirming
        ActionButton { colors: page.colors; text: labels.cancel; onClicked: page.confirming = false }
        ActionButton { colors: page.colors; text: labels.clear; onClicked: { page.confirming = false; page.clearConfirmed() } }
    }
    Label { Layout.fillWidth: true; text: page.message; wrapMode: Text.Wrap; textFormat: Text.PlainText }
}
