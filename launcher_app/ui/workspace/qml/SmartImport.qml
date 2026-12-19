import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

Item {
    id: page
    required property var colors
    required property var labels
    required property string report
    required property var parts
    required property bool clientFields
    required property bool serverFields
    required property bool aiAvailable
    property alias clientName: client.text
    property alias serverName: server.text
    property alias mcVersion: version.text
    property alias loaderIndex: loader.currentIndex
    property string notice
    signal choose(string key, string kind)
    signal install()
    signal cancel()
    signal ask()
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    Rectangle { anchors.fill: parent; color: page.colors.panel_bg; radius: 12 }
    SettingsPage {
        id: form
        anchors { top: parent.top; left: parent.left; right: parent.right; bottom: footer.top; bottomMargin: 8 }
        colors: page.colors
        background: null
        Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: page.labels.intro }
        ScrollView {
            Layout.fillWidth: true
            Layout.preferredHeight: Math.max(110, Math.min(210, form.height - 360))
            contentWidth: availableWidth
            clip: true
            TextArea { readOnly: true; selectByMouse: true; textFormat: TextEdit.PlainText; wrapMode: TextEdit.Wrap; text: page.report }
        }
        Repeater {
            model: page.parts
            delegate: ColumnLayout {
                id: row
                required property var modelData
                Layout.fillWidth: true
                CheckBox {
                    visible: row.modelData.kind !== "unknown"
                    text: row.modelData.label; checked: row.modelData.selected
                    onToggled: page.choose(row.modelData.key, checked ? row.modelData.kind : "")
                }
                Label { visible: row.modelData.kind === "unknown"; text: row.modelData.label; textFormat: Text.PlainText }
                AppComboBox {
                    visible: row.modelData.kind === "unknown"
                    model: page.labels.unknownOptions
                    onActivated: i => page.choose(row.modelData.key, ["", "client", "server"][i])
                }
            }
        }
        GridLayout {
            columns: 2; Layout.fillWidth: true
            Label { visible: page.clientFields; text: page.labels.client }
            AppTextField { id: client; visible: page.clientFields; Layout.fillWidth: true }
            Label { visible: page.clientFields; text: page.labels.version }
            AppTextField { id: version; visible: page.clientFields; Layout.fillWidth: true }
            Label { visible: page.clientFields; text: page.labels.loader }
            AppComboBox { id: loader; visible: page.clientFields; model: page.labels.loaders }
            Label { visible: page.serverFields; text: page.labels.server }
            AppTextField { id: server; visible: page.serverFields; Layout.fillWidth: true }
        }
    }
    ColumnLayout {
        id: footer
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 16 }
        height: implicitHeight
        spacing: 8
        Label { Layout.fillWidth: true; visible: text.length > 0; text: page.notice; wrapMode: Text.Wrap; color: page.colors.text }
        Flow {
            Layout.fillWidth: true; spacing: 8
            ActionButton { text: page.labels.ai; colors: page.colors; enabled: page.aiAvailable; onClicked: page.ask() }
            ActionButton { text: page.labels.close; colors: page.colors; onClicked: page.cancel() }
            ActionButton { text: page.labels.install; colors: page.colors; primary: true; onClicked: page.install() }
        }
    }
}
