import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: page
    required property var colors
    required property var labels
    property var rows: []
    signal choose(int row)
    signal toggle(int row)
    function hit(x, y) {
        const p = view.contentItem.mapFromItem(page, x, y)
        return view.indexAt(p.x,p.y)
    }
    function bounds(i) {
        view.forceLayout()
        view.positionViewAtIndex(i,ListView.Contain)
        view.forceLayout()
        const item = view.itemAtIndex(i)
        return item ? item.mapToItem(page,0,0,item.width,item.height) : Qt.rect(0,0,0,0)
    }
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    Label { text: page.labels.title; font.bold: true; font.pixelSize: 20; color: page.colors.text }
    Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: page.labels.hint; color: page.colors.muted }
    ListView {
        id: view
        Layout.fillWidth: true; Layout.fillHeight: true
        clip: true; model: page.rows; reuseItems: true; activeFocusOnTab: true
        Keys.onReturnPressed: if (currentIndex >= 0) page.choose(currentIndex)
        Keys.onEnterPressed: if (currentIndex >= 0) page.choose(currentIndex)
        Keys.onRightPressed: if (currentIndex >= 0 && model[currentIndex].group && !model[currentIndex].open) page.toggle(currentIndex)
        Keys.onLeftPressed: if (currentIndex >= 0 && model[currentIndex].open) page.toggle(currentIndex)
        ScrollBar.vertical: ScrollBar {}
        delegate: RowLayout {
            required property int index
            required property var modelData
            width: view.width - 14; height: modelData.depth ? 36 : 44
            Item { Layout.preferredWidth: modelData.depth * 16 }
            ActionButton {
                visible: modelData.group; colors: page.colors
                text: modelData.open ? "▾" : "▸"; Accessible.name: modelData.label
                onClicked: { view.currentIndex = index; page.toggle(index) }
            }
            ActionButton {
                Layout.fillWidth: true; colors: page.colors; alignStart: true
                text: modelData.label; selected: view.activeFocus && view.currentIndex === index
                onClicked: { view.currentIndex = index; page.choose(index) }
            }
            Label { text: modelData.month; color: page.colors.muted }
        }
    }
}
