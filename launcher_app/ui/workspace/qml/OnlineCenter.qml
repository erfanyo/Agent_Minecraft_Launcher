import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: page
    objectName: "onlineCenter"
    required property var colors
    property var entries: []
    property int active: -1
    property var openingRoutes: []
    property var pageItems: []
    signal chosen(int route)

    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true

    function enterMenu() {
        menu.enterMenu()
    }
    function enterGroup() {
        menu.enterGroup()
    }
    function reveal() {
        if (colors.motion) revealAnimation.restart()
    }
    function createPage(urlString, props) {
        const component = Qt.createComponent(urlString)
        if (component.status === Component.Error) {
            console.warn("联机页加载失败:", urlString, component.errorString())
            return null
        }
        const item = component.createObject(pageArea, props || {})
        if (!item) {
            console.warn("联机页创建失败:", urlString)
            return null
        }
        item.anchors.fill = pageArea
        item.visible = false
        pageItems.push(item)
        return item
    }
    function createInlinePage(source) {
        const item = Qt.createQmlObject(source, pageArea, "online-page.qml")
        if (!item) return null
        item.anchors.fill = pageArea
        item.visible = false
        pageItems.push(item)
        return item
    }
    function showPage(item) {
        for (const candidate of pageItems) {
            if (candidate) candidate.visible = (candidate === item)
        }
    }
    function syncPageColors() {
        for (const item of pageItems) {
            if (!item) continue
            try {
                if (item.colors !== undefined) item.colors = page.colors
            } catch (error) {
                // Plugin pages may not opt into the shared palette property.
            }
        }
    }
    onColorsChanged: syncPageColors()
    onVisibleChanged: {
        if (visible) menu.enterMenu()
    }

    Navigation {
        id: menu
        objectName: "onlineMenu"
        anchors.left: parent.left
        anchors.leftMargin: 14
        anchors.top: parent.top
        anchors.topMargin: 14
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 14
        width: 150
        vertical: true
        colors: page.colors
        entries: page.entries
        active: page.active
        openingRoutes: page.openingRoutes
        onChosen: route => page.chosen(route)
    }
    Item {
        id: pageArea
        objectName: "onlinePages"
        anchors.left: menu.right
        anchors.leftMargin: 12
        anchors.right: parent.right
        anchors.rightMargin: 14
        anchors.top: parent.top
        anchors.topMargin: 14
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 14
    }
    NumberAnimation {
        id: revealAnimation
        target: pageArea
        property: "opacity"
        from: 0.35
        to: 1
        duration: 180
        easing.type: Easing.OutCubic
    }
}
