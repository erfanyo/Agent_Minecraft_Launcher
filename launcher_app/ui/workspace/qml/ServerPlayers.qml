import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

SettingsPage {
    id: page
    required property var labels
    required property var groups
    property var entries: []
    property bool writable: false
    property int categoryIndex: 0
    readonly property string kind: groups[categoryIndex].key
    property string status
    signal load(string kind)
    signal change(string kind, string name, bool adding)
    signal added()
    onAdded: nameInput.clear()
    Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: page.labels.hint }
    Flow {
        Layout.fillWidth: true
        spacing: 6
        Repeater {
            model: page.groups
            ActionButton {
                required property int index
                required property var modelData
                colors: page.colors
                text: modelData.label
                primary: index === page.categoryIndex
                Accessible.checkable: true
                Accessible.checked: primary
                onClicked: {
                    if (page.categoryIndex !== index) nameInput.clear()
                    page.categoryIndex = index
                    page.load(page.kind)
                }
            }
        }
    }
    RowLayout {
        Layout.fillWidth: true
        Label {
            Layout.fillWidth: true
            text: page.groups[page.categoryIndex].file
            color: page.colors.muted
        }
        ActionButton {
            colors: page.colors; text: page.labels.refresh
            onClicked: page.load(page.kind)
        }
    }
    RowLayout {
        Layout.fillWidth: true
        AppTextField {
            id: nameInput
            Layout.fillWidth: true
            enabled: page.writable
            placeholderText: page.kind === "banned-ips" ? page.labels.ip : page.labels.name
            onAccepted: if (text.trim()) add.clicked()
        }
        ActionButton {
            id: add
            colors: page.colors
            text: page.labels.add
            enabled: page.writable && nameInput.text.trim().length > 0
            onClicked: page.change(page.kind, nameInput.text.trim(), true)
        }
    }
    Label { Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText; text: page.status }
    ListView {
        Layout.fillWidth: true
        Layout.preferredHeight: Math.min(contentHeight, Math.max(160, page.height - 180))
        clip: true
        model: page.entries
        ScrollBar.vertical: ScrollBar {}
        delegate: RowLayout {
            required property var modelData
            width: ListView.view.width - 12
            Label {
                Layout.fillWidth: true; wrapMode: Text.WrapAnywhere
                textFormat: Text.PlainText; text: modelData.label
            }
            ActionButton {
                enabled: page.writable
                colors: page.colors; text: page.labels.remove
                onClicked: page.change(page.kind, modelData.name, false)
            }
        }
    }
}
