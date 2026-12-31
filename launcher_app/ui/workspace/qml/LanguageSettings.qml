import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

SettingsPage {
    id: page
    required property var labels
    required property var choices
    required property int initialIndex
    required property bool syncEnabled
    readonly property string languageKey: picker.currentValue || "auto"
    Label {
        Layout.fillWidth: true; wrapMode: Text.Wrap
        text: page.labels.title; font.pixelSize: 20; font.bold: true
    }
    Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: page.labels.picker }
    AppComboBox {
        id: picker
        objectName: "languagePicker"
        Layout.fillWidth: true; Layout.maximumWidth: 420
        model: page.choices; textRole: "label"; valueRole: "key"
        currentIndex: page.initialIndex
        Accessible.name: page.labels.picker
        background: Rectangle {
            radius: 8
            implicitHeight: 36
            color: Qt.alpha(page.colors.accent, picker.hovered ? 0.13 : 0.06)
            border.color: picker.visualFocus ? page.colors.accent : page.colors.btn_border
        }
        popup.popupType: Popup.Window
        popup.enter: Transition {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: page.colors.motion ? 140 : 0 }
        }
        popup.exit: Transition {
            NumberAnimation { property: "opacity"; from: 1; to: 0; duration: page.colors.motion ? 110 : 0 }
        }
    }
    SettingsPage.PreferenceSwitch {
        colors: page.colors
        objectName: "languageSync"
        Layout.fillWidth: true
        checked: page.syncEnabled
        onToggled: page.syncEnabled = checked
        text: page.labels.sync
    }
    Label { Layout.fillWidth: true; text: page.labels.help; wrapMode: Text.Wrap; color: page.colors.muted }
    Label { Layout.fillWidth: true; text: page.labels.restart; wrapMode: Text.Wrap; color: page.colors.muted }
}
