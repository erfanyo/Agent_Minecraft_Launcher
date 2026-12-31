import QtQuick
import QtQuick.Controls.Basic

// 统一主题化菜单弹层:与登录信息卡(AccountCard)的账号菜单同一标准。
// 未显式设 palette 的菜单原先落回系统色板,深色系统下就是黑底白字。
Menu {
    id: menu
    // 从最近的带 colors 祖先取当前主题(页面根/控件均可);主题换色后自动重算。
    readonly property var _themeColors: {
        var item = menu.parent;
        while (item !== null) {
            if (item.colors !== undefined && item.colors !== null) return item.colors;
            item = item.parent;
        }
        return null;
    }
    popupType: Popup.Window
    palette.window: _themeColors ? _themeColors.content_panel : "#ffffff"
    palette.windowText: _themeColors ? _themeColors.text : "#1f2430"
    palette.text: _themeColors ? _themeColors.text : "#1f2430"
    palette.buttonText: _themeColors ? _themeColors.text : "#1f2430"
    palette.base: _themeColors ? _themeColors.bg1 : "#ffffff"
    palette.button: _themeColors ? _themeColors.btn_bg : "#f4f6fa"
    palette.light: _themeColors ? Qt.alpha(_themeColors.accent, 0.14) : Qt.alpha("#3B8EEA", 0.14)
    palette.midlight: _themeColors ? Qt.alpha(_themeColors.accent, 0.20) : Qt.alpha("#3B8EEA", 0.20)
    palette.highlight: _themeColors ? _themeColors.accent : "#3B8EEA"
    palette.highlightedText: "#ffffff"
    palette.dark: _themeColors ? _themeColors.panel_border : "#cfd5e0"
    palette.toolTipBase: _themeColors ? _themeColors.content_panel : "#ffffff"
    palette.toolTipText: _themeColors ? _themeColors.text : "#1f2430"
    topPadding: 6
    bottomPadding: 6
    leftPadding: 6
    rightPadding: 6
    enter: Transition {
        ParallelAnimation {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: menu._themeColors && menu._themeColors.motion === false ? 0 : 130; easing.type: Easing.OutCubic }
            NumberAnimation { property: "scale"; from: 0.96; to: 1; duration: menu._themeColors && menu._themeColors.motion === false ? 0 : 160; easing.type: Easing.OutCubic }
        }
    }
    exit: Transition {
        ParallelAnimation {
            NumberAnimation { property: "opacity"; from: 1; to: 0; duration: menu._themeColors && menu._themeColors.motion === false ? 0 : 110; easing.type: Easing.InCubic }
            NumberAnimation { property: "scale"; from: 1; to: 0.96; duration: menu._themeColors && menu._themeColors.motion === false ? 0 : 110; easing.type: Easing.InCubic }
        }
    }
    background: Rectangle {
        implicitWidth: 200
        implicitHeight: 40
        color: menu.palette.window
        border.color: menu.palette.dark
        border.width: 1
        radius: 9
    }
}
