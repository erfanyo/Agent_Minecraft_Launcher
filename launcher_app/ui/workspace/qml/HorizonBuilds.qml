import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

SettingsPage {
    id: page
    required property var labels
    property string heading
    property string launcher
    property bool configured: false
    property string status
    property var builds: []
    property alias selectedIndex: picker.currentIndex
    signal getLauncher()
    signal chooseLauncher()
    signal loginRequested()
    signal refreshRequested()

    Label {
        Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText
        text: page.heading; font.pixelSize: 20; font.bold: true
    }
    Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: page.labels.note }
    Label {
        Layout.fillWidth: true; wrapMode: Text.WrapAnywhere; textFormat: Text.PlainText
        text: page.launcher; color: page.colors.muted
    }
    Flow {
        Layout.fillWidth: true; spacing: 6
        ActionButton { colors: page.colors; text: page.labels.download; onClicked: page.getLauncher() }
        ActionButton { colors: page.colors; text: page.labels.select; onClicked: page.chooseLauncher() }
        ActionButton { colors: page.colors; text: page.labels.login; enabled: page.configured; onClicked: page.loginRequested() }
    }
    Label { text: page.labels.build; font.bold: true }
    RowLayout {
        Layout.fillWidth: true
        AppComboBox {
            id: picker; Layout.fillWidth: true
            model: page.builds; textRole: "label"; enabled: count > 0
            Accessible.name: page.labels.build
            popup.popupType: Popup.Window
            popup.height: Math.min(8, count) * 30 + popup.topPadding + popup.bottomPadding
        }
        ActionButton { colors: page.colors; text: page.labels.refresh; enabled: page.configured; onClicked: page.refreshRequested() }
    }
    Label { Layout.fillWidth: true; visible: text.length > 0; wrapMode: Text.Wrap; textFormat: Text.PlainText; text: page.status }
}
