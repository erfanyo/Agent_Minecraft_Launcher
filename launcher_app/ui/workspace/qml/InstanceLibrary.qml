import QtQuick
import QtQuick.Controls.Basic

Rectangle {
    id: panel
    required property var colors
    property var catalog
    property string emptyText
    property int selection: -1
    property bool tiles: false
    signal selectRow(int row)
    signal activateRow(int row)
    signal menuAt(int row, real x, real y)
    signal instanceCommand(string key)
    signal foldersDropped(var urls)
    function rowAt(x: real, y: real): int {
        const p = grid.contentItem.mapFromItem(panel, x, y)
        return grid.indexAt(p.x, p.y)
    }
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
    color: colors.wallpaper_panel; radius: 12
    border.color: colors.panel_border
    GridView {
        id: grid
        anchors.fill: parent; anchors.margins: 6; clip: true
        model: panel.catalog
        focus: true; activeFocusOnTab: true
        boundsBehavior: Flickable.StopAtBounds
        keyNavigationEnabled: false
        cellWidth: width / (panel.tiles ? Math.max(1, Math.floor(width / 138)) : 1)
        cellHeight: panel.tiles ? 112 : 58
        currentIndex: panel.selection
        onCurrentIndexChanged: if (currentIndex >= 0) positionViewAtIndex(currentIndex, GridView.Contain)
        readonly property bool arrowTarget: true
        readonly property bool arrowGrid: true
        function moveArrow(key: int): bool {
            const columns = Math.max(1, Math.round(width / cellWidth))
            const horizontal = key === Qt.Key_Left || key === Qt.Key_Right
            if (horizontal && !panel.tiles) return false
            const delta = horizontal ? ((key === Qt.Key_Left) !== panel.colors.rtl ? -1 : 1)
                                     : (key === Qt.Key_Up ? -columns : columns)
            const next = currentIndex < 0 ? 0 : currentIndex + delta
            if (next < 0 || next >= count || (horizontal && currentIndex >= 0 &&
                    Math.floor(next / columns) !== Math.floor(currentIndex / columns))) return false
            panel.selectRow(next)
            return true
        }
        Keys.onPressed: event => {
            if ([Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down].includes(event.key))
                event.accepted = moveArrow(event.key)
        }
        Keys.onReturnPressed: if (currentIndex >= 0) panel.activateRow(currentIndex)
        Keys.onEnterPressed: if (currentIndex >= 0) panel.activateRow(currentIndex)
        ScrollBar.vertical: ScrollBar {}
        delegate: Item {
            id: row
            required property int index
            required property string name
            required property string facts
            required property string imageUrl
            width: grid.cellWidth; height: grid.cellHeight
            Accessible.role: Accessible.ListItem
            Accessible.name: name + " " + facts
            Accessible.selected: index === panel.selection
            Accessible.onPressAction: panel.selectRow(index)
            Rectangle {
                anchors.fill: parent; anchors.margins: 2; radius: 9
                color: row.index === panel.selection ? Qt.alpha(panel.colors.accent, 0.19)
                      : hover.hovered ? Qt.alpha(panel.colors.accent, 0.09) : "transparent"
                border.width: row.index === panel.selection && grid.activeFocus ? 1 : 0
                border.color: panel.colors.accent
                Behavior on color { ColorAnimation { duration: panel.colors.motion ? 120 : 0 } }
            }
            Image {
                id: icon; source: row.imageUrl
                x: panel.tiles ? (parent.width - width) / 2 : 12
                y: panel.tiles ? 10 : (parent.height - height) / 2
                width: panel.tiles ? 42 : 32; height: width
                fillMode: Image.PreserveAspectFit
            }
            Column {
                x: panel.tiles ? 6 : 56
                y: panel.tiles ? 57 : (parent.height - height) / 2
                width: parent.width - x - 8; spacing: 2
                Text {
                    width: parent.width; text: row.name; font.pixelSize: 15; font.weight: Font.DemiBold
                    textFormat: Text.PlainText; elide: Text.ElideRight; color: panel.colors.text
                    horizontalAlignment: panel.tiles ? Text.AlignHCenter : Text.AlignLeft
                }
                Text {
                    width: parent.width; text: row.facts; font.pixelSize: 12
                    textFormat: Text.PlainText; elide: Text.ElideRight; color: panel.colors.muted
                    horizontalAlignment: panel.tiles ? Text.AlignHCenter : Text.AlignLeft
                }
            }
            HoverHandler { id: hover }
            TapHandler {
                onTapped: { grid.forceActiveFocus(); panel.selectRow(row.index) }
                onDoubleTapped: panel.activateRow(row.index)
            }
            TapHandler {
                acceptedButtons: Qt.RightButton
                onTapped: (eventPoint) => {
                    const p = row.mapToItem(panel, eventPoint.position)
                    panel.menuAt(row.index, p.x, p.y)
                }
            }
        }
    }
    Text {
        anchors.centerIn: parent; width: parent.width - 20
        visible: grid.count === 0; text: panel.emptyText
        wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter
        color: panel.colors.muted; font.pixelSize: 14
    }
    DropArea {
        anchors.fill: parent
        keys: ["text/uri-list"]
        onDropped: drop => panel.foldersDropped(drop.urls)
    }
}
