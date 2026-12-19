import QtQuick

// These handles are part of the chat scene, not a second QQuickWidget overlay.
// Only the outer edges accept input; conversation and composer stay untouched.
Item {
    id: frame
    objectName: "floatingResizeFrame"
    property bool active: false
    signal resizeRequested(int edges)
    enabled: active

    component ResizeHandle: MouseArea {
        required property int edges
        acceptedButtons: Qt.LeftButton
        cursorShape: {
            if (edges === Qt.LeftEdge || edges === Qt.RightEdge) return Qt.SizeHorCursor
            if (edges === Qt.TopEdge || edges === Qt.BottomEdge) return Qt.SizeVerCursor
            return edges === (Qt.TopEdge | Qt.LeftEdge) || edges === (Qt.BottomEdge | Qt.RightEdge)
                ? Qt.SizeFDiagCursor : Qt.SizeBDiagCursor
        }
        onPressed: frame.resizeRequested(edges)
    }

    ResizeHandle {
        objectName: "resizeTopLeft"
        edges: Qt.TopEdge | Qt.LeftEdge
        anchors.left: parent.left
        anchors.top: parent.top
        width: 24
        height: 8
    }
    ResizeHandle {
        objectName: "resizeTopRight"
        edges: Qt.TopEdge | Qt.RightEdge
        anchors.right: parent.right
        anchors.top: parent.top
        width: 24
        height: 8
    }
    ResizeHandle {
        objectName: "resizeBottomLeft"
        edges: Qt.BottomEdge | Qt.LeftEdge
        anchors.left: parent.left
        anchors.bottom: parent.bottom
        width: 24
        height: 24
    }
    ResizeHandle {
        objectName: "resizeBottomRight"
        edges: Qt.BottomEdge | Qt.RightEdge
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        width: 24
        height: 24
    }
    ResizeHandle {
        objectName: "resizeLeft"
        edges: Qt.LeftEdge
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.topMargin: 30
        anchors.bottomMargin: 24
        width: 16
    }
    ResizeHandle {
        objectName: "resizeRight"
        edges: Qt.RightEdge
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.topMargin: 30
        anchors.bottomMargin: 24
        width: 16
    }
    ResizeHandle {
        objectName: "resizeTop"
        edges: Qt.TopEdge
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.leftMargin: 24
        anchors.rightMargin: 24
        height: 5
    }
    ResizeHandle {
        objectName: "resizeBottom"
        edges: Qt.BottomEdge
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: 24
        anchors.rightMargin: 24
        height: 16
    }
}
