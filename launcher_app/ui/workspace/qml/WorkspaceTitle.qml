import QtQuick
import QtQuick.Controls.Basic

Rectangle {
    id: bar
    required property var colors
    required property string caption
    required property var labels
    required property bool mac
    property bool pinned: false
    property var statusActions: []
    property alias entries: navigation.entries
    property alias active: navigation.active
    property alias navigationVisible: navigation.visible
    property alias gameText: status.gameText
    property alias serverText: status.serverText
    property alias gameHint: status.gameHint
    property alias serverHint: status.serverHint
    property alias gameActive: status.gameActive
    property alias serverActive: status.serverActive
    property alias combinedText: status.combinedText
    property alias combinedHint: status.combinedHint
    property alias combinedActive: status.combinedActive
    signal chosen(int route)
    signal requested(string action)
    signal statusRequested(int index)
    signal touchMoveStarted(point position)
    signal touchMoveMoved(point position)
    signal touchMoveFinished()
    property bool touchDragActive: false
    function boundsFor(route: int): rect {
        const rect = navigation.boundsFor(route)
        return navigation.mapToItem(bar, rect.x, rect.y, rect.width, rect.height)
    }
    color: colors.bg1
    MouseArea {
        anchors.fill: parent
        onPressed: mouse => {
            // QMouseEvent source 0 is a real mouse; touch/stylus is
            // synthesized by Qt and needs our manual fallback because
            // QWindow.startSystemMove() does not follow touch on Windows.
            if (mouse.source === 0) {
                bar.requested("move")
            } else {
                bar.touchDragActive = true
                bar.touchMoveStarted(mapToGlobal(mouse.x, mouse.y))
            }
        }
        onPositionChanged: mouse => {
            if (pressed && bar.touchDragActive)
                bar.touchMoveMoved(mapToGlobal(mouse.x, mouse.y))
        }
        onReleased: {
            if (bar.touchDragActive) {
                bar.touchDragActive = false
                bar.touchMoveFinished()
            }
        }
        onCanceled: {
            if (bar.touchDragActive) {
                bar.touchDragActive = false
                bar.touchMoveFinished()
            }
        }
        onDoubleClicked: bar.requested("maximize")
    }
    component Caption: Text {
        text: bar.caption
        font.bold: true
        color: bar.colors.text
        height: 32
        verticalAlignment: Text.AlignVCenter
    }
    component Controls: WindowControls {
        colors: bar.colors
        labels: bar.labels
        trafficLights: bar.mac
        pinned: bar.pinned
        onRequested: action => bar.requested(action)
    }
    Row {
        id: leading
        x: 10
        anchors.verticalCenter: parent.verticalCenter
        Caption { visible: !bar.mac }
        Controls { visible: bar.mac; actions: ["close","minimize","pin"] }
    }
    Row {
        id: trailing
        anchors.right: parent.right
        anchors.rightMargin: 6
        anchors.verticalCenter: parent.verticalCenter
        spacing: 6
        Repeater {
            model: bar.statusActions
            delegate: Button {
                required property var modelData
                required property int index
                text: modelData.text
                height: 32
                width: Math.min(125, implicitWidth)
                AppToolTip {
                    visible: parent.hovered && (parent.modelData.hint || "").length > 0
                    text: parent.modelData ? (parent.modelData.hint || "") : ""
                }
                onClicked: bar.statusRequested(index)
            }
        }
        RunningStatus {
            id: status
            colors: bar.colors
            gameText: ""; serverText: ""; gameHint: ""; serverHint: ""
        }
        Controls { actions: bar.mac ? ["reset"] : ["reset","pin","minimize","close"] }
        Caption { visible: bar.mac }
    }
    Navigation {
        id: navigation
        colors: bar.colors
        readonly property real start: leading.x + leading.width + 6
        width: Math.min(implicitWidth, Math.max(0, trailing.x - start - 6))
        x: Math.max(start, Math.min((bar.width-width)/2, trailing.x-width-6))
        height: 34
        anchors.verticalCenter: parent.verticalCenter
        onChosen: route => bar.chosen(route)
    }
}
