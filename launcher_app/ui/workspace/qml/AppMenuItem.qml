import QtQuick
import QtQuick.Controls.Basic

// 统一主题化菜单项:与登录信息卡账号菜单同一规格(项高 34、圆角 6、
// 高亮/按下打底为强调色半透明)。文字与指示箭头颜色沿用菜单 palette.windowText。
MenuItem {
    id: item
    // 统一悬停提示:菜单项只在该项有提示文本时显示,不出现空白气泡。
    property string tipText: ""
    implicitHeight: 34
    padding: 0
    leftPadding: 12
    rightPadding: 12
    background: Rectangle {
        anchors.fill: parent
        anchors.leftMargin: 3
        anchors.rightMargin: 3
        anchors.topMargin: 1
        anchors.bottomMargin: 1
        radius: 6
        color: item.down ? Qt.alpha(item.palette.highlight, 0.20)
               : item.highlighted ? Qt.alpha(item.palette.highlight, 0.14) : "transparent"
    }
    AppToolTip {
        visible: item.hovered && item.tipText.length > 0
        text: item.tipText
    }
}
