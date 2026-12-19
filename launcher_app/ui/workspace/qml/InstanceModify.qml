import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

SettingsPage {
    id: page
    required property var labels
    required property var loaders
    required property string version
    required property string loader
    signal install(string version, string loader, string build)
    Label { Layout.fillWidth: true; text: labels.info; wrapMode: Text.Wrap }
    Label { text: labels.version }
    AppTextField { id: versionField; Layout.fillWidth: true; text: page.version; selectByMouse: true; Accessible.name: labels.version }
    Label { text: labels.loader }
    KeyPicker { Layout.fillWidth: true; model: page.loaders; selectedKey: page.loader; onActivated: page.loader = currentValue }
    AppTextField { id: number; Layout.fillWidth: true; enabled: !!page.loader; placeholderText: labels.build; selectByMouse: true }
    ActionButton {
        text: labels.install; colors: page.colors; enabled: !!versionField.text.trim()
        onClicked: page.install(versionField.text.trim(), page.loader, page.loader ? number.text.trim() : "")
    }
}
