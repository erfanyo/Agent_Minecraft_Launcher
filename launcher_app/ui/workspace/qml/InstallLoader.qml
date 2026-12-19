import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

SettingsPage {
    id: page
    required property var labels
    property var rows: []
    property string selectedKey
    property string expandedKey
    property var builds: []
    property int buildIndex: 0
    property string buildStatus
    property var apiVersions: []
    property int apiIndex: 0
    property string apiStatus
    signal selectLoader(string key)
    signal expandLoader(string key)
    signal selectBuild(int index)
    signal selectApi(int index)
    Repeater {
        model: page.rows
        delegate: RowLayout {
            required property var modelData
            Layout.fillWidth: true
            ActionButton {
                Layout.fillWidth: true; colors: page.colors
                text: modelData.label; selected: page.selectedKey === modelData.key
                onClicked: page.selectLoader(modelData.key)
            }
            ActionButton {
                visible: modelData.key.length > 0
                colors: page.colors; text: page.expandedKey === modelData.key ? "▾" : "▸"
                Accessible.name: modelData.label + " " + page.labels.version
                onClicked: page.expandLoader(modelData.key)
            }
        }
    }
    component Picker: AppComboBox {
        Layout.fillWidth: true
        popup.height: Math.min(8, count) * 30 + popup.topPadding + popup.bottomPadding
    }
    Label { visible: page.expandedKey.length > 0; text: page.labels.version; color: page.colors.text }
    Picker {
        visible: page.expandedKey.length > 0; enabled: page.builds.length > 0
        model: enabled ? page.builds : [page.buildStatus]; currentIndex: page.buildIndex
        onActivated: i => page.selectBuild(i)
    }
    Label { Layout.fillWidth: true; text: page.labels.explain; wrapMode: Text.Wrap; color: page.colors.muted }
    Label { visible: page.selectedKey === "fabric"; text: "Fabric API"; color: page.colors.text }
    Picker {
        visible: page.selectedKey === "fabric"; enabled: page.apiVersions.length > 0
        model: enabled ? page.apiVersions : [page.apiStatus]; currentIndex: page.apiIndex
        onActivated: i => page.selectApi(i)
    }
}
