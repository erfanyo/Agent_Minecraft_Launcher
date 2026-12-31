import QtQuick
import QtQuick.Controls.Basic

// 统一主题化的悬停提示:与菜单/下拉弹层同一视觉标准
// (content_panel 底、panel_border 边、圆角 6、colors.text 文字)。
// 作为控件子项声明,主题色从祖先 colors 中取;找不到时回退到父控件 palette 的 toolTip 角色。
ToolTip {
    id: tip
    // 弹层等不在页面 Item 树里的场合可显式传入主题 colors;默认从父项链上取。
    property var theme: null
    readonly property var _themeColors: {
        if (theme !== null) return theme;
        var item = tip.parent;
        while (item !== null) {
            if (item.colors !== undefined && item.colors !== null) return item.colors;
            item = item.parent;
        }
        return null;
    }
    readonly property var _parentPalette: tip.parent && tip.parent.palette !== undefined ? tip.parent.palette : null
    palette.toolTipBase: _themeColors ? _themeColors.content_panel
                        : (_parentPalette && _parentPalette.toolTipBase !== undefined ? _parentPalette.toolTipBase : "#ffffff")
    palette.toolTipText: _themeColors ? _themeColors.text
                        : (_parentPalette && _parentPalette.toolTipText !== undefined ? _parentPalette.toolTipText : "#1f2430")
    padding: 8
    background: Rectangle {
        color: tip.palette.toolTipBase
        border.width: 1
        border.color: tip._themeColors ? tip._themeColors.panel_border
                      : (tip._parentPalette && tip._parentPalette.mid !== undefined ? tip._parentPalette.mid : "#cfd5e0")
        radius: 6
    }
    contentItem: Text {
        text: tip.text
        color: tip.palette.toolTipText
        font: tip.font
        wrapMode: Text.Wrap
        textFormat: Text.AutoText
    }
}
