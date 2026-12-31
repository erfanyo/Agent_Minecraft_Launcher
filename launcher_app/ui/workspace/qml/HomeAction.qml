import QtQuick
import QtQuick.Controls.Basic

ActionButton {
    id: homeAction
    property string moreLabel
    property string moreText: "⋯"
    property bool showMore: false
    property var menuEntries: []
    property bool menuOnClick: false
    signal moreRequested(real x, real y)
    signal commandChosen(string key)

    function openMenu() {
        if (menuEntries.length === 0 || !enabled) return
        if (menu.opened) {
            menu.close()
            return
        }
        menu.open()
    }
    function choose(key: string): bool {
        if (!enabled) return false
        for (const entry of menuEntries) {
            if (!entry.separator && entry.key === key && entry.enabled !== false) {
                commandChosen(key)
                return true
            }
        }
        return false
    }

    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    // 悬停在右侧展开箭头时只由箭头显示提示,避免与主按钮重复弹两个气泡。
    tipEnabled: !more.hovered
    rightPadding: showMore ? 44 : leftPadding
    onClicked: if (menuOnClick) openMenu()
    background: Rectangle {
        radius: homeAction.primary ? 12 : 9
        gradient: homeAction.primary && homeAction.enabled ? launchGradient : null
        Gradient {
            id: launchGradient
            GradientStop { position: 0; color: homeAction.down ? homeAction.colors.accent_bg_pressed : homeAction.colors.accent_bright }
            GradientStop { position: 1; color: homeAction.down ? homeAction.colors.accent_bg_pressed
                                                 : homeAction.hovered ? homeAction.colors.accent_bg_hover : homeAction.colors.accent_bg }
        }
        color: !homeAction.enabled ? homeAction.colors.btn_disabled_bg
              : homeAction.primary ? homeAction.colors.accent_bg
              : homeAction.down ? homeAction.colors.btn_bg_pressed : homeAction.colors.btn_bg
        border.width: homeAction.visualFocus ? 2 : homeAction.primary ? 0 : 1
        border.color: homeAction.hovered || homeAction.visualFocus ? homeAction.colors.accent : homeAction.colors.btn_border
    }
    contentItem: Text {
        text: homeAction.text
        color: !homeAction.enabled ? homeAction.colors.btn_disabled_text : homeAction.primary ? "white" : homeAction.colors.text
        font.pixelSize: homeAction.primary ? 17 : 14
        font.weight: homeAction.primary ? Font.Bold : Font.Medium
        verticalAlignment: Text.AlignVCenter
        horizontalAlignment: Text.AlignHCenter
        textFormat: Text.PlainText
        elide: Text.ElideRight
    }
    ActionButton {
        id: more
        objectName: "homeMoreButton"
        anchors.right: parent.right
        anchors.rightMargin: 6
        anchors.verticalCenter: parent.verticalCenter
        width: 36; height: 32
        visible: homeAction.showMore
        colors: homeAction.colors
        text: homeAction.moreText
        Accessible.name: homeAction.moreLabel.length > 0 ? homeAction.moreLabel : homeAction.tipText
        tipText: homeAction.moreLabel.length > 0 ? homeAction.moreLabel : homeAction.tipText
        onClicked: {
            if (homeAction.menuEntries.length > 0) {
                homeAction.openMenu()
                return
            }
            const p = mapToItem(homeAction, 0, height)
            homeAction.moreRequested(p.x, p.y)
        }
    }
    AppMenu {
        id: menu
        objectName: "homeMenu"
        popupType: Popup.Window
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
        x: homeAction.colors.rtl ? homeAction.width - implicitWidth : 0
        y: homeAction.height + 4
        Repeater {
            model: homeAction.menuEntries
            delegate: Loader {
                required property var modelData
                sourceComponent: modelData.separator ? separator : menuItem
                onLoaded: {
                    if (modelData.separator) return
                    item.commandKey = modelData.key || ""
                    item.text = modelData.label || ""
                    item.enabled = modelData.enabled !== false
                    item.hint = modelData.hint || ""
                }
            }
        }
    }
    Component {
        id: menuItem
        AppMenuItem {
            property string commandKey
            property string hint
            objectName: "homeMenuItem"
            onTriggered: homeAction.choose(commandKey)
            tipText: hint
        }
    }
    Component {
        id: separator
        MenuSeparator { objectName: "homeMenuSeparator" }
    }
}
