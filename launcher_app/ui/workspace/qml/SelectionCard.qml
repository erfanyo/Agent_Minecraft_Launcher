import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

Button {
    id: card
    readonly property bool arrowTarget: true
    Keys.onReturnPressed: event => { if (!event.isAutoRepeat) click() }
    Keys.onEnterPressed: event => { if (!event.isAutoRepeat) click() }
    required property var colors
    property string caption
    property string title
    property string details
    signal inspect()
    onClicked: inspect()
    Accessible.name: caption + " " + title + " " + details
    hoverEnabled: true
    leftPadding: 16; rightPadding: 16; topPadding: 10; bottomPadding: 10
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    background: Rectangle {
        radius: 12
        antialiasing: true
        color: Qt.tint(card.colors.panel_bg, Qt.alpha(card.colors.accent, card.down ? 0.18 : 0.08))
        border.color: card.visualFocus || card.hovered ? card.colors.accent : card.colors.btn_border
        border.width: card.visualFocus ? 2 : 1
    }
    contentItem: ColumnLayout {
        spacing: 3
        Text {
            Layout.fillWidth: true; text: card.caption; color: card.colors.muted
            font.pixelSize: 12; textFormat: Text.PlainText; elide: Text.ElideRight
        }
        Text {
            Layout.fillWidth: true; text: card.title; color: card.colors.text
            font.pixelSize: 19; font.weight: Font.DemiBold
            textFormat: Text.PlainText; elide: Text.ElideRight
        }
        Text {
            Layout.fillWidth: true; visible: card.details.length > 0
            text: card.details; color: card.colors.muted; font.pixelSize: 12
            textFormat: Text.PlainText; elide: Text.ElideRight
        }
    }
    AppToolTip {
        visible: card.hovered && card.title.length > 22
        text: card.title + (card.details ? "\n" + card.details : "")
    }
}
