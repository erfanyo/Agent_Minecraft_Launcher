import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

ColumnLayout {
    id: page
    Rectangle { parent: page.parent; anchors.fill: parent; z: -2; color: page.colors.bg1 }
    required property var colors
    required property string folderLabel
    property var instances: []
    property string selectedId
    property string folder
    signal choose(int index)
    function hitIndex(x, y) {
        const pt = list.mapFromItem(page, x, y)
        return list.indexAt(pt.x, pt.y + list.contentY)
    }
    ActionButton {
        Layout.fillWidth: true; colors: page.colors
        text: page.folderLabel; selected: !page.selectedId; onClicked: page.choose(-1)
    }
    ListView {
        id: list; Layout.fillWidth: true; Layout.fillHeight: true
        model: page.instances; clip: true
        ScrollBar.vertical: ScrollBar {}
        delegate: ActionButton {
            required property int index
            required property var modelData
            colors: page.colors; width: list.width; height: 46
            text: modelData.label; selected: page.selectedId === modelData.id
            onClicked: page.choose(index)
        }
    }
    Label { Layout.fillWidth: true; visible: text.length > 0; text: page.folder; color: page.colors.muted; wrapMode: Text.WrapAnywhere; textFormat: Text.PlainText }
}
