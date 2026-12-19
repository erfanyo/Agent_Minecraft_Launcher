import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: panel
    required property var colors
    required property var labels
    property var sessions: []
    property string launchText: ""
    property string currentKey: ""
    property bool canLaunch: false
    signal activate(int index)
    signal showMenu(int index, real x, real y)
    signal instanceCommand(string key)
    signal create()
    signal save()
    signal launch()
    function openInstanceMenu(entries, x: real, y: real) {
        instanceMenu.entries = entries
        instanceMenu.openAt(x, y)
    }
    InstanceContextMenu {
        id: instanceMenu
        colors: panel.colors
        onCommandChosen: key => panel.instanceCommand(key)
    }
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    radius: 12; color: colors.content_panel
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 10
        spacing: 6
        Text {
            text: panel.labels.heading; color: panel.colors.text
            font.pixelSize: 16; font.weight: Font.DemiBold
        }
        RowLayout {
            Layout.fillWidth: true
            ActionButton { Layout.fillWidth: true; colors: panel.colors; text: panel.labels.create; onClicked: panel.create() }
            ActionButton { Layout.fillWidth: true; colors: panel.colors; text: panel.labels.save; onClicked: panel.save() }
        }
        ListView {
            id: list
            Layout.fillWidth: true; Layout.fillHeight: true
            clip: true; model: panel.sessions
            ScrollBar.vertical: ScrollBar {}
            delegate: ActionButton {
                id: row
                required property var modelData
                required property int index
                arrowIndex: index; arrowView: list
                width: list.width; height: 36
                alignStart: true
                leftPadding: modelData.nested ? 28 : 12
                colors: panel.colors; text: modelData.title
                selected: modelData.kind === "instance" && modelData.key === panel.currentKey
                onClicked: panel.activate(index)
                TapHandler {
                    acceptedButtons: Qt.RightButton
                    onTapped: (eventPoint) => {
                        const p = row.mapToItem(panel, eventPoint.position)
                        panel.showMenu(row.index, p.x, p.y)
                    }
                }
            }
        }
        ActionButton {
            Layout.fillWidth: true
            colors: panel.colors; primary: true; text: panel.launchText
            enabled: panel.canLaunch; onClicked: panel.launch()
        }
    }
}
