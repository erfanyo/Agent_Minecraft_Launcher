import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

Rectangle {
    id: page
    required property var colors
    required property string heading
    required property var entries
    required property string linkLabel
    property string footer
    property string configureLabel
    property bool tutorials: false
    property int recommendedIndex: -1
    signal openRequested(int index)
    signal configureRequested()
    radius: 14
    color: colors.panel_bg
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true

    function revealEntry(index: int) {
        const entry = cards.itemAt(index)
        if (entry) {
            column.forceLayout()
            viewport.contentItem.contentY = Math.min(entry.y,
                Math.max(0, column.height - viewport.availableHeight))
        }
    }

    ScrollView {
        id: viewport
        anchors.fill: parent
        anchors.margins: 14
        contentWidth: availableWidth
        clip: true
        Column {
            id: column
            width: viewport.availableWidth
            spacing: 10
            Text {
                width: parent.width
                text: page.heading
                font.pixelSize: 19
                font.weight: Font.DemiBold
                color: page.colors.text
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
            }
            Repeater {
                id: cards
                model: page.entries
                delegate: Rectangle {
                    id: entry
                    required property int index
                    required property var modelData
                    width: column.width
                    height: details.implicitHeight + 24
                    radius: 10
                    color: Qt.alpha(page.colors.text, 0.045)
                    border.width: page.recommendedIndex === index ? 1 : 0
                    border.color: page.colors.accent
                    MouseArea {
                        anchors.fill: parent
                        enabled: !page.tutorials
                        cursorShape: Qt.PointingHandCursor
                        onClicked: page.openRequested(entry.index)
                    }
                    ColumnLayout {
                        id: details
                        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
                        spacing: 6
                        Text {
                            Layout.fillWidth: true
                            text: entry.modelData.name
                            color: page.colors.text
                            font.pixelSize: 16
                            font.weight: Font.DemiBold
                            wrapMode: Text.Wrap
                            textFormat: Text.PlainText
                        }
                        Text {
                            Layout.fillWidth: true
                            text: entry.modelData.text
                            color: page.colors.muted
                            font.pixelSize: 14
                            wrapMode: Text.Wrap
                            textFormat: Text.PlainText
                        }
                        Flow {
                            Layout.fillWidth: true
                            Layout.preferredHeight: implicitHeight
                            spacing: 6
                            ActionButton {
                                width: Math.min(implicitWidth, parent.width)
                                colors: page.colors
                                text: page.linkLabel
                                onClicked: page.openRequested(entry.index)
                                onVisualFocusChanged: if (visualFocus) page.revealEntry(entry.index)
                            }
                            ActionButton {
                                visible: !page.tutorials && entry.modelData.name === "EasyTier"
                                width: Math.min(implicitWidth, parent.width)
                                colors: page.colors
                                text: page.configureLabel
                                onClicked: page.configureRequested()
                            }
                        }
                    }
                }
            }
            Text {
                width: parent.width
                visible: page.footer.length > 0
                text: page.footer
                color: page.colors.muted
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
            }
        }
    }
}
