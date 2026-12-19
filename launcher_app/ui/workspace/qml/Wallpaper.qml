import QtQuick
import QtQuick.Effects

Item {
    id: viewport
    // All viewports use the same image coordinates, including embedded navigation panels.
    property url imageUrl
    property size textureSize: Qt.size(1, 1)
    property size canvasSize: Qt.size(width, height)
    property point offset: Qt.point(0, 0)
    property real strength: 0
    property color tint: "transparent"
    readonly property bool ready: sourceImage.status === Image.Ready
    clip: true
    Item {
        width: viewport.textureSize.width
        height: viewport.textureSize.height
        transformOrigin: Item.TopLeft
        scale: Math.max(viewport.canvasSize.width / width, viewport.canvasSize.height / height)
        x: (viewport.canvasSize.width - width * scale) / 2 - viewport.offset.x
        y: (viewport.canvasSize.height - height * scale) / 2 - viewport.offset.y
        Image {
            id: sourceImage
            anchors.fill: parent
            source: viewport.imageUrl
            fillMode: Image.PreserveAspectCrop
            visible: viewport.strength === 0
        }
        MultiEffect {
            anchors.fill: parent
            source: sourceImage
            visible: viewport.strength > 0
            blurEnabled: true
            blurMax: 64
            blur: viewport.strength / 80
            autoPaddingEnabled: false
        }
    }
    Rectangle { anchors.fill: parent; color: viewport.tint }
}
