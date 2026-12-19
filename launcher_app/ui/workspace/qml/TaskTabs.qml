import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ListView {
    id: tabs
    required property var colors
    required property string closeLabel
    property var titles: []
    property bool closable: true
    signal selectTab(int index)
    signal closeTab(int index)
    model: titles
    orientation: ListView.Horizontal; clip: true; spacing: 4
    onCurrentIndexChanged: if (currentIndex >= 0) positionViewAtIndex(currentIndex,ListView.Contain)
    delegate: Rectangle {
        id: tab
        required property int index
        required property string modelData
        readonly property int closeWidth: tabs.closable ? 30 : 0
        width: Math.min(tabs.width, button.implicitWidth + closeWidth); height: tabs.height; radius: 7
        color: tabs.currentIndex === index ? tabs.colors.accent_bg : tabs.colors.panel_bg
        ActionButton { id: button; anchors.fill: parent; anchors.rightMargin: tab.closeWidth; colors: tabs.colors; captionFontSize: 12; captionHorizontalPadding: 7; text: tab.modelData; onClicked: tabs.selectTab(tab.index) }
        ToolButton { visible: tabs.closable; anchors.right: parent.right; width: tab.closeWidth; height: parent.height; text: "×"; Accessible.name: tabs.closeLabel + " " + tab.modelData; palette.buttonText: tabs.colors.text; onClicked: tabs.closeTab(tab.index) }
    }
}
