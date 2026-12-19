import QtQuick

// Siblings of the root stay fixed while the result list scrolls. PanelWallpaper
// paints the aligned wallpaper between the opaque base and the translucent tint.
Item {
    id: backdrop
    property color tint: colors.wallpaper_panel
    property real radius: 12
    required property Item surface
    required property var colors
    parent: surface.parent
    // surface 本身可能由 Layout 管理；改挂到同一父项后不能用 anchors.fill，
    // 否则 Qt 会把背景也当成布局子项。显式绑定几何可保留原来的兄弟层级。
    x: surface.x
    y: surface.y
    width: surface.width
    height: surface.height
    z: -2
    // Only the shared translucent panel tint is drawn here; the scene wallpaper
    // behind it shows through at the same opacity as the sidebar Navigation.
    Rectangle {
        parent: surface.parent
        x: surface.x
        y: surface.y
        width: surface.width
        height: surface.height
        radius: backdrop.radius
        border.width: 1
        border.color: Qt.alpha(backdrop.colors.btn_border, 0.8)
        z: -0.5
        visible: backdrop.visible && surface.visible
        color: backdrop.tint
    }
}
