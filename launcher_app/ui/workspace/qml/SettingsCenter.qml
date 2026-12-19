import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: page
    objectName: "settingsCenter"
    required property var colors
    property var entries: []
    property int active: -1
    property string hint: ""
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
            console.warn("设置页加载失败:", urlString, component.errorString())
            return null
        }
        const item = component.createObject(pageArea, props || {})
        if (!item) {
            console.warn("设置页创建失败:", urlString)
            return null
        }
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
                // Plugin pages are free to omit the shared palette property.
            }
        }
    }
    onColorsChanged: syncPageColors()
    onVisibleChanged: {
        if (visible) menu.enterMenu()
    }

    Navigation {
        id: menu
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.left: parent.left
        anchors.leftMargin: 14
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
        objectName: "settingsPages"
        anchors.left: menu.right
        anchors.leftMargin: 12
        anchors.right: parent.right
        anchors.rightMargin: 14
        anchors.top: parent.top
        anchors.topMargin: 14
        anchors.bottom: hintLabel.top
        anchors.bottomMargin: 4
    }
    Label {
        id: hintLabel
        objectName: "settingsHint"
        anchors.left: pageArea.left
        anchors.right: pageArea.right
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 14
        text: page.hint
        visible: text.length > 0
        color: page.colors.muted
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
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
