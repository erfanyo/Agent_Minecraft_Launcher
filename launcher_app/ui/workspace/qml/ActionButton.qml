import QtQuick
import QtQuick.Controls.Basic

Button {
    id: button
    readonly property bool arrowTarget: true
    property var arrowView: null
    property int arrowIndex: -1
    property int arrowColumns: 1
    property bool horizontalList: false
    function stepArrow(key: int): bool {
        if (!arrowView) return false
        const horizontal = key === Qt.Key_Left || key === Qt.Key_Right
        if (horizontal && arrowColumns === 1 && !horizontalList || !horizontal && horizontalList) return false
        const step = horizontal ? ((key === Qt.Key_Left) !== colors.rtl ? -1 : 1)
                                : (key === Qt.Key_Up ? -arrowColumns : arrowColumns)
        const next = arrowIndex + step
        if (next < 0 || next >= arrowView.count || (horizontal && !horizontalList &&
                Math.floor(next / arrowColumns) !== Math.floor(arrowIndex / arrowColumns))) return false
        arrowView.positionViewAtIndex(next, ListView.Contain)
        arrowView.forceLayout()
        const target = arrowView.itemAtIndex(next)
        if (target) target.forceActiveFocus(Qt.TabFocusReason)
        return !!target
    }
    Keys.onReturnPressed: event => { if (!event.isAutoRepeat) click() }
    Keys.onEnterPressed: event => { if (!event.isAutoRepeat) click() }
    required property var colors
    // 统一悬停提示文本;为空时退回"文字被截断才提示"的默认行为。
    property string tipText: ""
    property bool tipEnabled: true
    property real slideOffset: 0
    property bool primary: false
    property bool selected: false
    property bool alignStart: false
    property int captionFontSize: 14
    property int captionHorizontalPadding: 14
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    implicitHeight: 38
    implicitWidth: caption.implicitWidth + captionHorizontalPadding * 2 + 4
    contentItem: Text {
        id: caption
        text: button.text
        font.pixelSize: button.captionFontSize
        font.weight: button.selected || button.primary ? Font.DemiBold : Font.Medium
        verticalAlignment: Text.AlignVCenter
        horizontalAlignment: button.alignStart ? Text.AlignLeft : Text.AlignHCenter
        elide: Text.ElideRight
        color: !button.enabled ? button.colors.btn_disabled_text : button.primary ? "white" : button.colors.text
        textFormat: Text.PlainText
    }
    leftPadding: button.captionHorizontalPadding
    rightPadding: button.captionHorizontalPadding
    background: Rectangle {
        antialiasing: true
        radius: Math.min(9, height / 2)
        color: !button.enabled ? button.colors.btn_disabled_bg : button.primary ? button.colors.accent_bg
              : button.selected ? "transparent"
              : button.hovered ? Qt.alpha(button.colors.accent, 0.11) : "transparent"
        border.width: button.visualFocus ? 2 : 0
        border.color: button.colors.accent
        Behavior on color { ColorAnimation { duration: button.colors.motion ? 110 : 0 } }
        Rectangle {
            width: 3; height: 17; radius: 2
            x: 2; anchors.verticalCenter: parent.verticalCenter
            visible: button.selected && button.alignStart
            color: button.colors.accent
        }
    }
    transform: [Translate { x: button.slideOffset }, Scale {
        origin.x: button.width / 2; origin.y: button.height / 2
        xScale: button.down && button.colors.motion ? 0.96 : 1
        yScale: button.down && button.colors.motion ? 0.91 : 1
        Behavior on xScale { NumberAnimation { duration: 125; easing.type: Easing.OutCubic } }
        Behavior on yScale { NumberAnimation { duration: 155; easing.type: Easing.OutBack } }
    }]
    AppToolTip {
        visible: button.hovered && button.tipEnabled
                 && (button.tipText.length > 0 || (button.contentItem === caption && caption.truncated))
        text: button.tipText.length > 0 ? button.tipText : button.text
    }
}
