import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: page
    objectName: "instanceDetails"
    required property var colors
    property var entries: []
    property int active: -1
    property var openingRoutes: []
    property var pageItems: []
    property bool confirmPending: false
    property string confirmText: ""
    property string confirmLabel: "继续"
    property string cancelLabel: "取消"
    signal chosen(int route)
    signal confirmAction()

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
            console.warn("实例页加载失败:", urlString, component.errorString())
            return null
        }
        const item = component.createObject(pageArea, props || {})
        if (!item) {
            console.warn("实例页创建失败:", urlString)
            return null
        }
        item.anchors.fill = pageArea
        item.visible = false
        pageItems.push(item)
        return item
    }
    function createInlinePage(source) {
        const item = Qt.createQmlObject(source, pageArea, "instance-page.qml")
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
    function clearPages(keep) {
        const remaining = []
        for (const item of pageItems) {
            if (!item) continue
            if (item === keep) {
                remaining.push(item)
                continue
            }
            item.visible = false
            item.destroy()
        }
        pageItems = remaining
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
        objectName: "instanceMenu"
        anchors.left: parent.left
        anchors.leftMargin: 8
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        width: 150
        vertical: true
        visible: page.entries.length > 0
        colors: page.colors
        entries: page.entries
        active: page.active
        openingRoutes: page.openingRoutes
        onChosen: route => page.chosen(route)
    }
    Item {
        id: pageArea
        objectName: "instancePages"
        anchors.left: menu.visible ? menu.right : parent.left
        anchors.leftMargin: menu.visible ? 0 : 8
        anchors.right: parent.right
        anchors.rightMargin: 8
        anchors.top: parent.top
        anchors.bottom: parent.bottom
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
    InlineConfirm {
        objectName: "instanceMaintenanceConfirm"
        z: 20
        visible: page.confirmPending
        anchors.left: pageArea.left
        anchors.right: pageArea.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: 8
        anchors.rightMargin: 8
        anchors.bottomMargin: 8
        colors: page.colors
        prompt: page.confirmText
        confirmText: page.confirmLabel
        cancelText: page.cancelLabel
        confirmObjectName: "instanceMaintenanceConfirmYes"
        cancelObjectName: "instanceMaintenanceConfirmCancel"
        onConfirmed: {
            page.confirmPending = false
            page.confirmAction()
        }
        onCancelled: page.confirmPending = false
    }
}
