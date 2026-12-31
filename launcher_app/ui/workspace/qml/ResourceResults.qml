import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ListView {
    id: list
    ResourceBackdrop { surface: list; colors: list.colors; visible: list.showBackdrop }
    required property var colors
    property bool showBackdrop: true
    required property var entries
    property string statusText: ""
    property bool statusBusy: false
    property bool statusRetryVisible: false
    property string statusRetryText: ""
    signal statusRetry()
    signal chosen(int row)
    signal contextRequested(int row)
    readonly property real offset: contentY - originY
    readonly property real maxOffset: Math.max(0, contentHeight - height)
    readonly property int stride: 84
    function restore(y) { forceLayout(); contentY = originY + Math.min(y, maxOffset) }
    function rowAt(x, y) { return indexAt(x, y + contentY) }
    model: entries
    header: Item {
        id: statusHeader
        width: list.width
        height: statusHeaderRow.visible ? 28 : 0
        Row {
            id: statusHeaderRow
            anchors.left: parent.left
            anchors.leftMargin: 8
            anchors.verticalCenter: parent.verticalCenter
            spacing: 8
            visible: list.statusText !== "" || list.statusBusy
            BusyIndicator {
                width: 16; height: 16
                anchors.verticalCenter: parent.verticalCenter
                running: visible && list.statusBusy
                visible: list.statusBusy
            }
            Text {
                objectName: "resource_header_status_label"
                anchors.verticalCenter: parent.verticalCenter
                text: list.statusText
                color: list.colors.muted
                font.pixelSize: 12
                width: Math.max(0, Math.min(implicitWidth, statusHeader.width - 100))
                elide: Text.ElideRight
                visible: text.length > 0
            }
            ActionButton {
                anchors.verticalCenter: parent.verticalCenter
                visible: list.statusRetryVisible
                implicitHeight: 22
                captionFontSize: 11
                captionHorizontalPadding: 8
                colors: list.colors
                text: list.statusRetryText
                onClicked: list.statusRetry()
            }
        }
    }
    currentIndex: -1
    activeFocusOnTab: true
    keyNavigationEnabled: false
    readonly property bool arrowTarget: true
    readonly property bool arrowGrid: true
    function moveArrow(key: int): bool {
        if (!count || (key !== Qt.Key_Up && key !== Qt.Key_Down)) return false
        const row = Math.min(count - 1, Math.max(0, currentIndex + (key === Qt.Key_Up ? -1 : 1)))
        chosen(row)
        positionViewAtIndex(row, ListView.Contain)
        return true
    }
    Keys.onPressed: event => {
        if (event.key === Qt.Key_Up || event.key === Qt.Key_Down)
            event.accepted = moveArrow(event.key)
    }
    clip: true
    reuseItems: true
    ScrollBar.vertical: ScrollBar {}
    delegate: ItemDelegate {
        id: card
        required property int index
        required property string caption
        required property string platform
        required property string cover
        width: list.width; height: list.stride
        TapHandler { acceptedButtons: Qt.RightButton; onTapped: list.contextRequested(card.index) }
        onClicked: { list.forceActiveFocus(); list.chosen(index) }
        background: Rectangle {
            radius: 8
            color: card.index === list.currentIndex ? list.colors.accent_bg : card.hovered ? list.colors.bg1 : "transparent"
        }
        contentItem: RowLayout {
            Image {
                Layout.preferredWidth: 44; Layout.preferredHeight: 44
                source: card.cover; fillMode: Image.PreserveAspectFit; cache: false
            }
            ColumnLayout {
                Layout.fillWidth: true; spacing: 0
                Text {
                    Layout.fillWidth: true; color: list.colors.text; font.bold: true
                    text: card.caption.split("\n")[0]; textFormat: Text.PlainText; elide: Text.ElideRight
                }
                Text {
                    Layout.fillWidth: true; color: list.colors.muted; maximumLineCount: 2
                    text: card.caption.split("\n").slice(1).join("\n")
                    textFormat: Text.PlainText; wrapMode: Text.Wrap; elide: Text.ElideRight
                }
                Text { text: card.platform; color: list.colors.muted; font.pixelSize: 11 }
            }
        }
    }
}
