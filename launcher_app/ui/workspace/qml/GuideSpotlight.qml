import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: page
    required property var colors
    required property var labels
    property rect target
    property string message
    property bool above: false
    property bool first: true
    property bool last: false
    signal advance()
    signal previous()
    signal skip()
    Rectangle {
        id: hole
        x: page.target.x-4; y: page.target.y-4
        width: page.target.width+8; height: page.target.height+8
        color: "transparent"; border.color: page.colors.accent; border.width: 2
    }
    component Shade: Rectangle { color: "#85000000" }
    Shade { anchors.left: parent.left; anchors.right: parent.right; height: Math.max(0,hole.y) }
    Shade { x: 0; y: hole.y; width: Math.max(0,hole.x); height: hole.height }
    Shade { x: hole.x+hole.width; y: hole.y; width: Math.max(0,page.width-x); height: hole.height }
    Shade { y: hole.y+hole.height; width: parent.width; height: Math.max(0,page.height-y) }
    MouseArea { anchors.fill: parent; onClicked: page.advance() }
    Rectangle {
        id: bubble
        width: Math.min(390,Math.max(1,page.width-16))
        height: Math.min(caption.implicitHeight+22, Math.max(40,page.height-footer.height-28))
        x: Math.max(8,Math.min(page.width-width-8,hole.x+(hole.width-width)/2))
        readonly property real upper: hole.y-height-8
        readonly property real lower: hole.y+hole.height+8
        y: Math.max(4,Math.min(footer.y-height-6, (page.above && upper>=4 || lower+height>footer.y && upper>=4) ? upper : lower))
        radius: 9; color: page.colors.bg1; border.color: page.colors.accent
        ScrollView {
            anchors.fill: parent; anchors.margins: 10; clip: true; contentWidth: availableWidth
            Label { id: caption; width: parent.width; text: page.message; textFormat: Text.PlainText; color: page.colors.text; wrapMode: Text.Wrap }
        }
    }
    Rectangle {
        width: 9; height: 9; rotation: 45; color: page.colors.accent
        visible: bubble.y >= hole.y+hole.height || bubble.y+bubble.height <= hole.y
        x: Math.max(bubble.x+10, Math.min(bubble.x+bubble.width-16,hole.x+hole.width/2-4))
        y: bubble.y >= hole.y+hole.height ? bubble.y-4 : bubble.y+bubble.height-5
    }
    RowLayout {
        id: footer
        anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 8
        ActionButton { colors: page.colors; text: page.labels.skip; onClicked: page.skip() }
        ActionButton { colors: page.colors; enabled: !page.first; text: page.labels.prev; onClicked: page.previous() }
        ActionButton { colors: page.colors; primary: true; text: page.last ? page.labels.finish : page.labels.next; onClicked: page.advance() }
    }
    Keys.onEscapePressed: skip()
}
