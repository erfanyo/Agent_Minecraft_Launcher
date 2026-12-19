import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: page
    required property var colors
    required property var labels
    property var rows: []
    property string statusText
    property bool loading
    signal refresh()
    signal dismiss()
    color: colors.bg1
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    Keys.onEscapePressed: dismiss()
    focus: true

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 8
        RowLayout {
            Layout.fillWidth: true
            Text {
                Layout.fillWidth: true
                text: page.labels.title
                color: page.colors.text
                font.pixelSize: 19
                font.bold: true
            }
            ActionButton {
                colors: page.colors
                text: page.labels.refresh
                enabled: !page.loading
                onClicked: page.refresh()
            }
            ActionButton { colors: page.colors; text: page.labels.close; onClicked: page.dismiss() }
        }
        ListView {
            id: entries
            objectName: "changelogEntries"
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: page.rows
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}
            delegate: Item {
                id: row
                required property var modelData
                required property int index
                width: entries.width
                height: content.implicitHeight
                Column {
                    id: content
                    width: parent.width
                    Item { width: 1; height: row.modelData.kind === "version" ? 16 : 4 }
                    Rectangle {
                        width: parent.width
                        height: 1
                        visible: row.index > 0 && row.modelData.kind === "version"
                        color: page.colors.panel_border
                    }
                    Item {
                        width: 1
                        height: 7
                        visible: row.index > 0 && row.modelData.kind === "version"
                    }
                    Flow {
                        width: parent.width
                        spacing: 8
                        visible: row.modelData.kind === "version"
                        Text {
                            text: row.modelData.text
                            textFormat: Text.StyledText
                            color: page.colors.accent
                            font.pixelSize: 19
                            font.bold: true
                        }
                        Text {
                            text: row.modelData.date
                            visible: text.length > 0
                            color: page.colors.muted
                            font.pixelSize: 12
                        }
                    }
                    Text {
                        x: 4
                        width: parent.width - 8
                        visible: row.modelData.kind === "group"
                        text: row.modelData.text
                        textFormat: Text.StyledText
                        wrapMode: Text.Wrap
                        color: page.colors.accent
                        font.pixelSize: 14
                        font.bold: true
                    }
                    Text {
                        x: 20
                        width: parent.width - 20
                        visible: row.modelData.kind === "item"
                        text: "• " + row.modelData.text
                        textFormat: Text.StyledText
                        wrapMode: Text.Wrap
                        color: page.colors.text
                        font.pixelSize: 13
                        lineHeight: 1.25
                    }
                }
            }
        }
        Text {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: page.statusText
            color: page.colors.muted
        }
    }
}
