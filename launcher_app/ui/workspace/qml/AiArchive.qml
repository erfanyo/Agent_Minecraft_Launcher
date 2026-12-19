import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: page
    required property var colors
    required property var labels
    property var records: []
    signal saveRequested()
    signal restoreRequested(int index)
    signal deleteRequested(int index)
    color: colors.chat_panel
    radius: 8

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 8
        spacing: 8

        Label {
            text: page.labels.hint
            color: page.colors.muted
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            ListView {
                id: list
                objectName: "archiveList"
                anchors.fill: parent
                clip: true
                currentIndex: -1
                model: page.records
                activeFocusOnTab: true
                boundsBehavior: Flickable.StopAtBounds
                spacing: 4
                ScrollBar.vertical: ScrollBar {}

                delegate: ItemDelegate {
                    id: control
                    required property int index
                    required property var modelData
                    width: list.width
                    height: Math.max(64, contentItem.implicitHeight + topPadding + bottomPadding)
                    padding: 10
                    objectName: "archiveRow"
                    implicitHeight: contentItem.implicitHeight + topPadding + bottomPadding
                    background: Rectangle {
                        radius: 6
                        color: control.index === list.currentIndex ? page.colors.accent_bg : "transparent"
                        border.width: list.activeFocus && control.index === list.currentIndex ? 1 : 0
                        border.color: page.colors.accent
                    }
                    contentItem: ColumnLayout {
                        spacing: 3
                        Text {
                            objectName: "archiveTitle"
                            Layout.fillWidth: true
                            text: control.modelData.title
                            textFormat: Text.PlainText
                            color: page.colors.text
                            font.weight: Font.Medium
                            wrapMode: Text.WrapAnywhere
                            maximumLineCount: 2
                            elide: Text.ElideRight
                        }
                        Text {
                            objectName: "archiveMetadata"
                            Layout.fillWidth: true
                            text: control.modelData.createdAt + "  ·  " + control.modelData.count + " " + page.labels.entries
                            textFormat: Text.PlainText
                            color: page.colors.muted
                            font.pixelSize: 12
                            elide: Text.ElideRight
                        }
                    }
                    onClicked: {
                        list.currentIndex = index
                        list.forceActiveFocus()
                    }
                    onDoubleClicked: page.restoreRequested(index)
                }

                Keys.onReturnPressed: if (currentIndex >= 0) page.restoreRequested(currentIndex)
                Keys.onEnterPressed: if (currentIndex >= 0) page.restoreRequested(currentIndex)
            }

            Label {
                objectName: "archiveEmpty"
                anchors.centerIn: parent
                width: Math.min(parent.width, implicitWidth + 4)
                visible: list.count === 0
                text: page.labels.empty
                color: page.colors.muted
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 4
            ActionButton {
                objectName: "archiveSave"
                colors: page.colors
                text: page.labels.save
                Layout.fillWidth: true
                captionHorizontalPadding: 6
                captionFontSize: 12
                onClicked: page.saveRequested()
            }
            ActionButton {
                objectName: "archiveRestore"
                colors: page.colors
                text: page.labels.restore
                enabled: list.currentIndex >= 0
                Layout.fillWidth: true
                captionHorizontalPadding: 6
                captionFontSize: 12
                onClicked: page.restoreRequested(list.currentIndex)
            }
            ActionButton {
                objectName: "archiveDelete"
                colors: page.colors
                text: page.labels.remove
                enabled: list.currentIndex >= 0
                Layout.fillWidth: true
                captionHorizontalPadding: 6
                captionFontSize: 12
                onClicked: page.deleteRequested(list.currentIndex)
            }
        }
    }

    function replaceRecords(rows) {
        records = rows
        list.currentIndex = -1
    }
}
