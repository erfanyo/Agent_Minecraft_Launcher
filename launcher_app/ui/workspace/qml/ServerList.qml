import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

ColumnLayout {
    id: page
    required property var colors
    required property var labels
    property var rows: []
    property int selectedIndex: -1
    property bool running: false
    signal selectRow(int index)
    signal launchRow()
    signal action(string key)
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: page.labels.hint; color: page.colors.muted }
    ListView {
        id: list
        Layout.fillWidth: true; Layout.fillHeight: true; clip: true
        model: page.rows; currentIndex: page.selectedIndex
        activeFocusOnTab: true
        keyNavigationEnabled: false
        Keys.onPressed: event => {
            if (!count) return
            if (event.key === Qt.Key_Up || event.key === Qt.Key_Down) {
                page.selectRow(Math.max(0, Math.min(count - 1, currentIndex + (event.key === Qt.Key_Up ? -1 : 1))))
                event.accepted = true
            } else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                page.launchRow()
                event.accepted = true
            }
        }
        ScrollBar.vertical: ScrollBar {}
        delegate: ItemDelegate {
            required property int index
            required property string modelData
            width: list.width; text: modelData
            highlighted: page.selectedIndex === index
            palette.text: page.colors.text
            palette.highlight: page.colors.accent_bg
            contentItem: Text {
                text: modelData; color: page.colors.text
                elide: Text.ElideRight; textFormat: Text.PlainText
            }
            onClicked: page.selectRow(index)
            onDoubleClicked: { page.selectRow(index); page.launchRow() }
            Keys.onReturnPressed: { page.selectRow(index); page.launchRow() }
            TapHandler {
                acceptedButtons: Qt.RightButton
                onTapped: (point) => { page.selectRow(index); menu.popup(parent, point.position.x, point.position.y) }
            }
        }
        AppMenu {
            id: menu
            AppMenuItem { text: page.running ? page.labels.stop : page.labels.start; onTriggered: page.action("toggle") }
            AppMenuItem { text: page.labels.folder; onTriggered: page.action("folder") }
            AppMenuItem { text: page.labels.details; onTriggered: page.action("details") }
            AppMenuItem { text: page.labels.refresh; onTriggered: page.action("refresh") }
        }
    }
}
