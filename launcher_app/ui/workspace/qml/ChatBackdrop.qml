import QtQuick

Item {
    id: surface
    required property var colors
    property int headerHeight: 0
    readonly property int pageTop: headerHeight + confirmationHeight
    readonly property rect pageBounds: Qt.rect(0, pageTop, width, Math.max(0, height - pageTop))
    readonly property int confirmationHeight: confirmation.item ? Math.ceil(confirmation.item.implicitHeight) : 0
    readonly property alias confirmationItem: confirmation.item
    function showConfirmation(preview: string, labels: var) {
        confirmation.setSource(Qt.resolvedUrl("AiConfirmation.qml"), {
            preview: preview, labels: labels, colors: Qt.binding(() => surface.colors)
        })
    }
    function closeConfirmation() { confirmation.source = "" }
    property bool showTasks: false
    TaskWorkspace {
        objectName: "embeddedTasks"
        x: surface.pageBounds.x
        y: surface.pageBounds.y
        width: surface.pageBounds.width
        height: surface.pageBounds.height
        visible: surface.showTasks
        colors: surface.colors
        closeLabel: ""
    }
    Loader {
        id: confirmation
        anchors.top: parent.top
        anchors.topMargin: surface.headerHeight
        width: parent.width
        height: surface.confirmationHeight
    }
    FloatingResizeFrame {
        anchors.fill: parent
        z: 100
    }
    Rectangle {
        parent: surface.parent
        anchors.fill: parent
        z: -2
        color: surface.colors.bg1
    }
}
