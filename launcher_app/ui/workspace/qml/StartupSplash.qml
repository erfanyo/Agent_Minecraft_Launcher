import QtQuick

Rectangle {
    id: splash
    width: 540
    height: 300
    radius: 20
    color: palette.window
    property string message
    SystemPalette { id: palette }
    Image {
        id: logo
        x: 44; y: 58
        width: 58; height: 58
        source: "../../../../icons/grass_block.png"
        fillMode: Image.PreserveAspectFit
    }
    Column {
        anchors.left: logo.right
        anchors.leftMargin: 20
        anchors.verticalCenter: logo.verticalCenter
        spacing: 5
        Text { text: "AMCL"; color: palette.windowText; font.pointSize: 20; font.bold: true }
        Text { text: qsTr("正在准备你的游戏与工具…"); color: palette.windowText; opacity: 0.72; font.pointSize: 10 }
    }
    Text {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 14
        text: splash.message
        color: palette.windowText
        opacity: 0.8
    }
}
