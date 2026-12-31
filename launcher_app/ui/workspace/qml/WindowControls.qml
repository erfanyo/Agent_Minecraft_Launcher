import QtQuick
import QtQuick.Controls.Basic

Row {
    id: root
    required property var colors
    required property var actions
    required property var labels
    required property bool trafficLights
    property int buttonSize: 32
    property bool pinned: false
    signal requested(string action)
    spacing: 2
    Repeater {
        model: root.actions
        delegate: ToolButton {
            id: button
            required property string modelData
            readonly property bool dot: root.trafficLights && (modelData === "close" || modelData === "minimize")
            width: dot ? 21 : root.buttonSize
            height: root.buttonSize
            hoverEnabled: true
            focusPolicy: Qt.StrongFocus
            readonly property string tipLabel: root.labels[modelData === "pin" && root.pinned ? "unpin" : modelData]
            Accessible.name: tipLabel
            AppToolTip {
                visible: button.hovered && button.tipLabel.length > 0
                delay: 450
                text: button.tipLabel
            }
            onClicked: root.requested(modelData)
            Keys.onReturnPressed: root.requested(modelData)
            Keys.onEnterPressed: root.requested(modelData)
            Keys.onLeftPressed: nextItemInFocusChain(false).forceActiveFocus(Qt.TabFocusReason)
            Keys.onRightPressed: nextItemInFocusChain(true).forceActiveFocus(Qt.TabFocusReason)
            background: Rectangle {
                radius: 6
                color: button.down ? root.colors.accent_bg_pressed : button.hovered || (button.modelData === "pin" && root.pinned) ? root.colors.accent_bg : "transparent"
                border.color: button.visualFocus ? root.colors.accent : "transparent"
            }
            contentItem: Item {
                Rectangle {
                    visible: button.dot
                    anchors.centerIn: parent
                    width: 13; height: 13; radius: 7
                    color: button.modelData === "close" ? "#ff5f57" : "#febc2e"
                }
                Text {
                    visible: !button.dot && button.modelData !== "pin"
                    anchors.centerIn: parent
                    text: ({"attach":"⇥", "close":"✕", "reset":"⤢", "minimize":"—"})[button.modelData] || ""
                    color: root.colors.text
                }
                ShapePin {
                    visible: button.modelData === "pin"
                    anchors.centerIn: parent
                    ink: root.pinned ? root.colors.accent : root.colors.text
                }
            }
        }
    }
    component ShapePin: Canvas {
        required property color ink
        width: 18; height: 18
        onInkChanged: requestPaint()
        onPaint: {
            let ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            ctx.strokeStyle = ink
            ctx.lineWidth = 1.6
            ctx.beginPath()
            ctx.moveTo(5, 3); ctx.lineTo(13, 3); ctx.lineTo(12, 8)
            ctx.lineTo(14, 11); ctx.lineTo(4, 11); ctx.lineTo(6, 8); ctx.closePath()
            ctx.moveTo(9, 11); ctx.lineTo(9, 16); ctx.stroke()
        }
    }
}
