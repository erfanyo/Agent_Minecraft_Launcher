import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Controls.impl

// Compact shared ComboBox used by the QML pages.  The stock Basic style is
// 40px tall with a 40px-ish delegate and an opaque square popup; the pages use
// this control for dense settings/filter rows.
ComboBox {
    id: control
    implicitHeight: 34
    hoverEnabled: true
    readonly property bool arrowTarget: true
    readonly property bool arrowPopupOpen: popup.visible
    // 主题色默认取最近的带 colors 祖先(各 QML 页根),实例显式 palette 仍可覆盖。
    // 不写死这套默认时,未设 palette 的页面会落回系统色板(深色系统下弹层黑底白字)。
    readonly property var _themeColors: {
        var item = control.parent;
        while (item !== null) {
            if (item.colors !== undefined && item.colors !== null) return item.colors;
            item = item.parent;
        }
        return null;
    }
    palette.text: _themeColors ? _themeColors.text : "#1f2430"
    palette.buttonText: _themeColors ? _themeColors.text : "#1f2430"
    palette.windowText: _themeColors ? _themeColors.text : "#1f2430"
    palette.window: _themeColors ? _themeColors.content_panel : "#ffffff"
    palette.base: _themeColors ? _themeColors.bg1 : "#ffffff"
    palette.button: _themeColors ? _themeColors.btn_bg : "#f4f6fa"
    palette.highlight: _themeColors ? _themeColors.accent : "#3B8EEA"
    palette.highlightedText: "#ffffff"
    palette.dark: _themeColors ? _themeColors.muted : "#626a78"
    palette.toolTipBase: _themeColors ? _themeColors.content_panel : "#ffffff"
    palette.toolTipText: _themeColors ? _themeColors.text : "#1f2430"
    Keys.priority: Keys.BeforeItem
    Keys.onReturnPressed: event => {
        if (!popup.visible) {
            event.accepted = true
            Qt.callLater(function() { if (!popup.visible) popup.open() })
        }
        else event.accepted = false
    }
    Keys.onEnterPressed: event => {
        if (!popup.visible) {
            event.accepted = true
            Qt.callLater(function() { if (!popup.visible) popup.open() })
        }
        else event.accepted = false
    }

    delegate: ItemDelegate {
        id: option
        required property var model
        required property int index
        width: ListView.view.width
        implicitHeight: 34
        padding: 0
        leftPadding: 12
        rightPadding: 12
        font.pixelSize: 14
        font.weight: control.currentIndex === index ? Font.DemiBold : Font.Normal
        text: model[control.textRole]
        palette.text: control.palette.buttonText
        highlighted: control.highlightedIndex === index
        hoverEnabled: control.hoverEnabled
        background: Rectangle {
            anchors.fill: parent
            anchors.leftMargin: 3
            anchors.rightMargin: 3
            anchors.topMargin: 1
            anchors.bottomMargin: 1
            radius: 6
            color: option.highlighted || option.hovered
                   ? Qt.alpha(control.palette.highlight, 0.14) : "transparent"
        }
    }

    indicator: ColorImage {
        x: control.mirrored ? control.padding : control.width - width - control.padding
        y: control.topPadding + (control.availableHeight - height) / 2
        color: control.palette.dark
        defaultColor: "#353637"
        source: "qrc:/qt-project.org/imports/QtQuick/Controls/Basic/images/double-arrow.png"
        opacity: control.enabled ? 1 : 0.35
    }

    background: Rectangle {
        implicitWidth: 140
        implicitHeight: 34
        radius: 10
        color: control.popup.visible ? Qt.alpha(control.palette.highlight, 0.16)
               : control.hovered ? Qt.alpha(control.palette.highlight, 0.10)
               : Qt.alpha(control.palette.button, 0.72)
        border.width: control.visualFocus || control.popup.visible ? 1 : 0
        border.color: control.palette.highlight
        opacity: control.enabled ? 1 : 0.6
    }

    popup: Popup {
        y: control.height + 4
        width: control.width
        height: Math.min(contentItem.implicitHeight + topPadding + bottomPadding,
                         control.Window.height - topMargin - bottomMargin)
        topMargin: 4
        bottomMargin: 4
        leftPadding: 6
        rightPadding: 6
        topPadding: 6
        bottomPadding: 6
        transformOrigin: Item.Top
        font: control.font
        palette: control.palette

        contentItem: ListView {
            clip: true
            implicitHeight: contentHeight
            model: control.delegateModel
            currentIndex: control.highlightedIndex
            highlightMoveDuration: 0
            boundsBehavior: Flickable.StopAtBounds
            ScrollIndicator.vertical: ScrollIndicator { }
        }

        background: Rectangle {
            // 与登录信息卡菜单同一弹层标准:content_panel 底 + panel_border 边 + 圆角。
            radius: 9
            color: control.palette.window
            border.width: 1
            border.color: control._themeColors ? control._themeColors.panel_border
                                               : Qt.alpha(control.palette.text, 0.22)
        }

        enter: Transition {
            ParallelAnimation {
                NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 140; easing.type: Easing.OutCubic }
                NumberAnimation { property: "scale"; from: 0.88; to: 1; duration: 210; easing.type: Easing.OutCubic }
            }
        }
        exit: Transition {
            ParallelAnimation {
                NumberAnimation { property: "opacity"; from: 1; to: 0; duration: control._themeColors && control._themeColors.motion === false ? 0 : 130; easing.type: Easing.InCubic }
                NumberAnimation { property: "scale"; from: 1; to: 0.95; duration: control._themeColors && control._themeColors.motion === false ? 0 : 130; easing.type: Easing.InCubic }
            }
        }
    }

    // Toggle guard: with Popup.Window (or certain close-policy paths), Qt closes an
    // open popup as an "outside press" BEFORE delivering the press to the button.
    // The button then thinks it is closed and reopens it on release. Track whether
    // a close happened within this exact press dispatch and make one clean decision.
    property bool _closedInPressCycle: false
    property bool _openOnRelease: false

    Connections {
        target: popup
        function onClosed() {
            control._closedInPressCycle = true
            Qt.callLater(function () { control._closedInPressCycle = false })
        }
    }

    MouseArea {
        id: toggleArea
        anchors.fill: parent
        z: 10
        hoverEnabled: false

        onPressed: function(mouse) {
            mouse.accepted = true
            control.forceActiveFocus(Qt.MouseFocusReason)
            control._openOnRelease = !(popup.visible || control._closedInPressCycle)
        }
        onReleased: function(mouse) {
            mouse.accepted = true
            const inside = mouse.x >= 0 && mouse.x <= width && mouse.y >= 0 && mouse.y <= height
            if (control._openOnRelease) {
                if (inside && !popup.visible)
                    popup.open()
            } else if (popup.visible) {
                popup.close()
            }
        }
        onCanceled: control._openOnRelease = false
    }
}
