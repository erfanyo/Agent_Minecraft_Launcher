import QtQuick
import QtQuick.Controls.Basic

Rectangle {
    id: root
    required property var colors
    property var entries: []
    property int active: -1
    property bool vertical: false
    readonly property bool compact: !vertical && width < implicitWidth - 1
    property real entrance: 1
    property var openingRoutes: []
    property real groupProgress: 1
    property real selectionSpread: 1
    property real selectionX: 0
    property real selectionY: 0
    property real selectionWidth: 0
    property real selectionHeight: 0
    NumberAnimation {
        id: selectionSpreadAnimation
        target: root
        property: "selectionSpread"
        to: 1
        duration: 220
        easing.type: Easing.InOutCubic
    }
    ParallelAnimation {
        id: selectionMove
        NumberAnimation {
            id: selectionXAnimation
            target: root; property: "selectionX"
            duration: 220; easing.type: Easing.InOutCubic
        }
        NumberAnimation {
            id: selectionYAnimation
            target: root; property: "selectionY"
            duration: 220; easing.type: Easing.InOutCubic
        }
        NumberAnimation {
            id: selectionWAnimation
            target: root; property: "selectionWidth"
            duration: 220; easing.type: Easing.InOutCubic
        }
        NumberAnimation {
            id: selectionHAnimation
            target: root; property: "selectionHeight"
            duration: 220; easing.type: Easing.InOutCubic
        }
    }
    function enterGroup() {
        if (colors.motion) groupArrival.restart()
    }
    NumberAnimation {
        id: groupArrival
        target: root; property: "groupProgress"
        from: 0; to: 1; duration: 180
        easing.type: Easing.OutCubic
    }
    function enterMenu() {
        if (vertical && colors.motion) arrival.restart()
    }
    NumberAnimation {
        id: arrival; target: root; property: "entrance"; from: 0; to: 1; duration: 460
    }
    signal chosen(int route)
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    function routeAt(x: real, y: real): int {
        const point = list.contentItem.mapFromItem(root, x, y)
        const index = list.indexAt(point.x, point.y)
        return index >= 0 ? entries[index].route : -1
    }
    function hintAt(x: real, y: real): string {
        const point = list.contentItem.mapFromItem(root, x, y)
        const index = list.indexAt(point.x, point.y)
        return index >= 0 ? entries[index].hint || "" : ""
    }
    function boundsFor(route: int): rect {
        const index = entries.findIndex(item => item.route === route)
        if (index < 0) return Qt.rect(0, 0, 0, 0)
        list.positionViewAtIndex(index, ListView.Contain)
        list.forceLayout()
        const item = list.itemAtIndex(index)
        return item ? item.mapToItem(root, 0, 0, item.width, item.height) : Qt.rect(0, 0, 0, 0)
    }
    function ensureSelectionVisible() {
        const index = list.currentIndex
        if (index < 0) return
        const item = list.itemAtIndex(index)
        if (!item) {
            list.positionViewAtIndex(index, ListView.Contain)
            list.forceLayout()
            return
        }
        if (root.vertical) {
            if (item.y < list.contentY || item.y + item.height > list.contentY + list.height)
                list.positionViewAtIndex(index, ListView.Contain)
        } else if (item.x < list.contentX || item.x + item.width > list.contentX + list.width) {
            list.positionViewAtIndex(index, ListView.Contain)
        }
    }
    function syncSelection(animate) {
        const index = list.currentIndex
        if (index < 0 || list.count <= 0) return
        let item = list.itemAtIndex(index)
        if (!item) {
            list.positionViewAtIndex(index, ListView.Contain)
            list.forceLayout()
            item = list.itemAtIndex(index)
        }
        if (!item) return
        if (!animate || !colors.motion) {
            selectionMove.stop()
            selectionX = item.x
            selectionY = item.y
            selectionWidth = item.width
            selectionHeight = item.height
            selectionSpread = 1
            return
        }
        selectionMove.stop()
        selectionXAnimation.to = item.x
        selectionYAnimation.to = item.y
        selectionWAnimation.to = item.width
        selectionHAnimation.to = item.height
        selectionMove.start()
        selectionSpread = selectionSpreadAnimation.running
            ? Math.max(0.84, selectionSpread) : 0.84
        selectionSpreadAnimation.restart()
    }
    FontMetrics {
        id: metrics
        font.pixelSize: 14
        font.weight: Font.DemiBold
    }
    implicitWidth: vertical ? 150 : entries.reduce(
        (width, item) => width + Math.ceil(metrics.advanceWidth(item.label)) + 35, 10)
    antialiasing: true
    radius: vertical ? 12 : 0
    color: vertical ? colors.wallpaper_panel : colors.bg1
    border.color: vertical ? Qt.alpha(colors.btn_border, 0.8) : "transparent"
    ListView {
        id: list
        anchors.fill: parent
        anchors.margins: 5
        anchors.topMargin: root.vertical ? 5 : 1
        anchors.bottomMargin: root.vertical ? 5 : 1
        clip: true
        orientation: root.vertical ? ListView.Vertical : ListView.Horizontal
        boundsBehavior: Flickable.StopAtBounds
        spacing: 3
        highlightMoveDuration: 0
        highlightResizeDuration: 0
        highlightMoveVelocity: -1
        highlightResizeVelocity: -1
        highlightFollowsCurrentItem: false
        highlight: Item {
            id: highlightHost
            objectName: "navigationHighlight"
            x: root.selectionX
            y: root.selectionY
            width: root.selectionWidth
            height: root.selectionHeight
            visible: root.selectionWidth > 0
            Rectangle {
                id: selectionFill
                objectName: "navigationSelectionFill"
                anchors.fill: parent
                anchors.leftMargin: root.vertical ? 0 : 1
                anchors.rightMargin: root.vertical ? 0 : 1
                anchors.topMargin: 3
                anchors.bottomMargin: 3
                radius: 10
                color: Qt.alpha(root.colors.accent, root.vertical ? 0.13 : 0.19)
                border.width: 1
                border.color: Qt.alpha(root.colors.accent, root.vertical ? 0.16 : 0.22)
                opacity: 0.96
                transform: Scale {
                    origin.x: selectionFill.width / 2
                    origin.y: selectionFill.height / 2
                    xScale: root.vertical || !root.colors.motion ? 1 : root.selectionSpread
                    yScale: 1
                }
                Rectangle {
                    visible: !root.vertical
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.bottom: parent.bottom
                    width: Math.min(24, parent.width * 0.52)
                    height: 3
                    radius: 1.5
                    color: root.colors.accent
                    opacity: 0.9
                }
            }
        }
        model: root.entries
        currentIndex: root.entries.findIndex(item => item.route === root.active)
        onCurrentIndexChanged: {
            root.ensureSelectionVisible()
            root.syncSelection(true)
        }
        onCountChanged: if (count > 0) Qt.callLater(root.syncSelection, false)
        onWidthChanged: Qt.callLater(root.syncSelection, false)
        onHeightChanged: Qt.callLater(root.syncSelection, false)
        Component.onCompleted: {
            root.ensureSelectionVisible()
            root.syncSelection(false)
        }
        ScrollBar.vertical: ScrollBar { policy: root.vertical ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff }
        ScrollBar.horizontal: ScrollBar { policy: root.vertical ? ScrollBar.AlwaysOff : ScrollBar.AsNeeded }
        delegate: ActionButton {
            required property var modelData
            required property int index
            arrowIndex: index; arrowView: list; horizontalList: !root.vertical
            readonly property real progress: !root.colors.motion || !root.vertical ? 1 :
                Math.max(0, Math.min(1, (root.entrance - Math.min(index, 9) * 0.055) * 2))
            slideOffset: -24 * (1 - progress) * (1 - progress)
            opacity: 0.35 + 0.65 * progress
            property url symbol: modelData.iconUrl || ""
            Rectangle {
                visible: modelData.connected === true
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: 3
                width: 6; height: 6; radius: 3
                color: root.colors.success
            }
            leftPadding: symbol.toString().length ? 36 : (root.compact ? 4 : 14)
            rightPadding: root.compact ? 4 : 14
            Image {
                x: 12; anchors.verticalCenter: parent.verticalCenter
                width: 16; height: 16; source: parent.symbol
            }
            colors: root.colors
            ToolTip.visible: hovered && !modelData.hint && contentItem.truncated
            Accessible.description: modelData.hint || ""
            text: modelData.label
            alignStart: root.vertical
            selected: root.active === modelData.route
            readonly property real openFraction: root.colors.motion && root.openingRoutes.includes(modelData.route)
                ? root.groupProgress : 1
            clip: openFraction < 1
            height: root.vertical ? Math.max(1, 38 * openFraction) : list.height
            width: root.vertical ? list.width : implicitWidth - (root.compact ? 20 : 0)
            onClicked: root.chosen(modelData.route)
        }
    }
}
