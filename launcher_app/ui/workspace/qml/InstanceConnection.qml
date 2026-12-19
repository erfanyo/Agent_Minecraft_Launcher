import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

SettingsPage {
    id: page
    required property var labels
    property string status
    signal bridge()
    signal rcon()
    signal refresh()
    Label { text: labels.heading; font.bold: true; font.pixelSize: 18 }
    Label { Layout.fillWidth: true; text: labels.help; wrapMode: Text.Wrap }
    Flow {
        Layout.fillWidth: true; Layout.preferredHeight: implicitHeight; spacing: 8
        ActionButton {
            id: trigger; colors: page.colors; text: page.labels.configure + " ▾"
            onClicked: menu.opened ? menu.close() : menu.open()
            Menu {
                id: menu; y: trigger.height
                closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
                MenuItem { text: page.labels.bridge; onTriggered: page.bridge() }
                MenuItem { text: page.labels.rcon; onTriggered: page.rcon(); ToolTip.visible: hovered; ToolTip.text: page.labels.rconHint }
            }
        }
        ActionButton { colors: page.colors; text: page.labels.refresh; onClicked: page.refresh() }
    }
    Label { Layout.fillWidth: true; text: page.status; wrapMode: Text.Wrap; textFormat: Text.PlainText }
}
