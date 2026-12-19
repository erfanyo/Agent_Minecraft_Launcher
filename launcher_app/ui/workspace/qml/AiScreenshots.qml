import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: page
    required property var colors
    required property var labels
    property var shots: []
    property string hint: ""
    property var selected: []
    signal accepted()
    signal dismissed()
    color: colors.chat_panel
    radius: 8

    function toggle(i) {
        selected = selected.includes(i) ? selected.filter(x => x !== i) : selected.concat([i])
    }
    function activate(i) {
        if (!selected.includes(i)) toggle(i)
        accept()
    }
    function accept() { accepted() }
    function cancel() { dismissed() }
    function reset() {
        selected = []
        grid.positionViewAtBeginning()
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 8
        spacing: 8

        Label {
            objectName: "recentTitle"
            Layout.fillWidth: true
            text: page.labels.title
            color: page.colors.text
            font.bold: true
            textFormat: Text.PlainText
            elide: Text.ElideRight
        }
        Label {
            objectName: "recentHint"
            Layout.fillWidth: true
            text: page.hint
            color: page.colors.muted
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
        }
        GridView {
            id: grid
            objectName: "recentGrid"
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            readonly property int columnCount: Math.max(1, Math.floor((width - 8) / 150))
            readonly property real itemWidth: Math.max(132, Math.floor((width - 8) / columnCount))
            cellWidth: itemWidth
            cellHeight: 128
            model: page.shots
            ScrollBar.vertical: ScrollBar {}
            delegate: ItemDelegate {
                id: control
                required property int index
                required property var modelData
                objectName: "recentShot"
                width: grid.cellWidth
                height: grid.cellHeight
                padding: 4
                Accessible.name: modelData.name
                background: Rectangle {
                    radius: 7
                    color: page.selected.includes(control.index) ? page.colors.accent_bg : page.colors.bg1
                    border.width: page.selected.includes(control.index) ? 2 : 1
                    border.color: page.selected.includes(control.index) ? page.colors.accent : page.colors.panel_border
                }
                contentItem: ColumnLayout {
                    spacing: 2
                    Image {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        source: control.modelData.url
                        asynchronous: true
                        cache: false
                        sourceSize.width: 320
                        sourceSize.height: 200
                        fillMode: Image.PreserveAspectFit
                    }
                    Label {
                        Layout.fillWidth: true
                        text: control.modelData.name
                        color: page.colors.text
                        font.pixelSize: 12
                        textFormat: Text.PlainText
                        elide: Text.ElideMiddle
                    }
                    Label {
                        Layout.fillWidth: true
                        text: control.modelData.date
                        color: page.colors.muted
                        font.pixelSize: 11
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                    }
                }
                onClicked: page.toggle(control.index)
                onDoubleClicked: page.activate(control.index)
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 4
            ActionButton {
                objectName: "recentCancel"
                colors: page.colors
                text: page.labels.cancel
                Layout.fillWidth: true
                captionHorizontalPadding: 6
                captionFontSize: 12
                onClicked: page.cancel()
            }
            ActionButton {
                objectName: "recentAdd"
                colors: page.colors
                text: page.labels.add + (page.selected.length ? " (" + page.selected.length + ")" : "")
                enabled: page.selected.length > 0
                Layout.fillWidth: true
                captionHorizontalPadding: 6
                captionFontSize: 12
                onClicked: page.accept()
            }
        }
    }
    Shortcut {
        sequence: "Escape"
        enabled: page.visible
        onActivated: page.cancel()
    }
}
