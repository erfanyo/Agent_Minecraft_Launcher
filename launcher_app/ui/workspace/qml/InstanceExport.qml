import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

SettingsPage {
    id: page
    required property string heading
    required property string description
    required property string hint
    required property string serverHint
    required property var actions
    signal chosen(int index)
    component Copy: Label { Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText }
    Copy { text: page.heading; font.bold: true; font.pixelSize: 18 }
    Copy { text: page.description }
    ActionButton { colors: page.colors; text: page.actions[0]; primary: true; onClicked: page.chosen(0) }
    ActionButton { colors: page.colors; text: page.actions[1]; onClicked: page.chosen(1) }
    Copy { text: page.serverHint; color: page.colors.muted }
    ActionButton { colors: page.colors; text: page.actions[2]; onClicked: page.chosen(2) }
    Copy { text: page.hint; color: page.colors.muted }
}
