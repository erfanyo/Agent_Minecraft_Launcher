import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: page
    ResourceBackdrop { surface: page; colors: page.colors }
    required property var colors
    required property var labels
    property var entries: []
    property var registries: []
    property alias registryIndex: registry.currentIndex
    property alias selectedIndex: results.currentIndex
    property alias shareText: share.text
    property alias registryText: registryInput.text
    property alias shareHint: share.placeholderText
    property bool parsing: false
    property bool installing: false
    property string emptyMessage
    signal action(string key)
    color: "transparent"; radius: 12
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 14
        Label { text: page.labels.title; color: page.colors.text; font.bold: true }
        Label { Layout.fillWidth: true; text: page.labels.note; color: page.colors.muted; wrapMode: Text.Wrap }
        RowLayout {
            AppTextField { id: share; Layout.fillWidth: true; enabled: !page.parsing; placeholderText: page.labels.share; onAccepted: page.action("parse") }
            ActionButton { colors: page.colors; text: page.labels.parse; enabled: !page.parsing; onClicked: page.action("parse") }
        }
        ActionButton { id: advanced; colors: page.colors; text: page.labels.advanced; checkable: true; selected: checked }
        ColumnLayout {
            Layout.fillWidth: true; visible: advanced.checked
            AppComboBox { id: registry; Layout.fillWidth: true; model: page.registries; Accessible.name: page.labels.registry }
            RowLayout {
                AppTextField { id: registryInput; Layout.fillWidth: true; placeholderText: page.labels.url; onAccepted: page.action("add") }
                ActionButton { colors: page.colors; text: page.labels.add; onClicked: page.action("add") }
                ActionButton { colors: page.colors; text: page.labels.remove; enabled: registry.currentIndex >= 0; onClicked: page.action("remove") }
            }
        }
        Label { text: page.labels.plugins; color: page.colors.text }
        ListView {
            id: results
            Layout.fillWidth: true; Layout.fillHeight: true; clip: true; model: page.entries; currentIndex: -1
            ScrollBar.vertical: ScrollBar {}
            Label { visible: !results.count; text: page.emptyMessage; width: parent.width; wrapMode: Text.Wrap; color: page.colors.muted }
            delegate: ItemDelegate {
                required property int index
                required property string modelData
                width: results.width
                contentItem: Text { text: parent.modelData; textFormat: Text.PlainText; color: page.colors.text; wrapMode: Text.Wrap }
                background: Rectangle { radius: 6; color: parent.index === results.currentIndex ? page.colors.accent_bg : "transparent" }
                onClicked: results.currentIndex = index
            }
        }
        Flow {
            Layout.fillWidth: true; spacing: 4
            Repeater {
                model: ["refresh","install","copy","settings"]
                ActionButton {
                    required property string modelData
                    colors: page.colors
                    text: page.labels[modelData === "install" && page.installing ? "busy" : modelData]
                    enabled: modelData === "install" ? results.currentIndex >= 0 && !page.installing : modelData !== "copy" || results.currentIndex >= 0
                    onClicked: page.action(modelData)
                }
            }
        }
    }
}
