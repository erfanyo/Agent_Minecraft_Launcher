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
        implicitHeight: 30
        padding: 0
        leftPadding: 10
        rightPadding: 10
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
            radius: 7
            color: option.highlighted ? Qt.alpha(control.palette.highlight, 0.18)
                   : option.hovered ? Qt.alpha(control.palette.highlight, 0.10) : "transparent"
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
        topPadding: 4
        bottomPadding: 4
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
            radius: 12
            color: Qt.alpha(control.palette.window, 0.96)
            border.width: 1
            border.color: Qt.alpha(control.palette.text, 0.22)
        }

        enter: Transition {
            ParallelAnimation {
                NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 140; easing.type: Easing.OutCubic }
                NumberAnimation { property: "scale"; from: 0.88; to: 1; duration: 210; easing.type: Easing.OutCubic }
            }
        }
    }
}
