import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: pane
    objectName: "quickLog"
    required property var colors
    property var labels: ({})
    property var searchController: null
    property int maximumLines: 2000
    property alias query: search.text
    property string counter
    property bool hasMatches: false
    readonly property alias selectedText: body.selectedText
    readonly property alias text: body.text
    signal step(int direction)
    spacing: 6

    function reveal(first, last) {
        body.select(first, last)
        const r = body.positionToRectangle(first)
        if (r.y < viewport.contentY || r.y + r.height > viewport.contentY + viewport.height)
            viewport.contentY = Math.max(0, Math.min(r.y, viewport.contentHeight - viewport.height))
    }
    function follow(shouldFollow) {
        if (shouldFollow && !query.length) Qt.callLater(function() {
            viewport.contentY = Math.max(0, viewport.contentHeight - viewport.height)
        })
    }
    function clearSearch() {
        search.clear()
        body.deselect()
        body.forceActiveFocus()
    }
    function clearLog() {
        lineLengths = []
        if (searchController) searchController.clear()
        else body.clear()
    }
    property var lineLengths: []
    function appendLog(message) {
        if (searchController) {
            searchController.appendPlainText(message, viewport.atYEnd)
            return
        }
        // Standalone QML fallback; TaskPages attaches the native controller.
        const follow = viewport.atYEnd
        const lines = message.split("\n").slice(-maximumLines)
        for (const line of lines) lineLengths.push(line.length + 1)
        body.insert(body.length, (lineLengths.length > lines.length ? "\n" : "") + lines.join("\n"))
        if (lineLengths.length > maximumLines) {
            const removed = lineLengths.splice(0, lineLengths.length - maximumLines)
            body.remove(0, removed.reduce((sum, n) => sum + n, 0))
        }
        pane.follow(follow)
    }

    RowLayout {
        objectName: "logSearchBar"
        Layout.fillWidth: true
        AppTextField {
            id: search
            Layout.fillWidth: true
            Layout.minimumWidth: 35
            placeholderText: pane.labels.search || ""
            onAccepted: pane.step(1)
            color: pane.colors.text
            placeholderTextColor: pane.colors.muted
            background: Rectangle {
                radius: 6
                color: pane.colors.bg1
                border.color: search.activeFocus ? pane.colors.accent : pane.colors.btn_border
            }
        }
        Label { text: pane.counter; color: pane.colors.muted }
        ActionButton {
            text: "↑"
            Accessible.name: pane.labels.previous || ""
            colors: pane.colors
            enabled: pane.hasMatches
            onClicked: pane.step(-1)
        }
        ActionButton {
            text: "↓"
            Accessible.name: pane.labels.next || ""
            colors: pane.colors
            enabled: pane.hasMatches
            onClicked: pane.step(1)
        }
        ActionButton {
            text: pane.labels.clear || ""
            colors: pane.colors
            onClicked: pane.clearSearch()
        }
    }
    Flickable {
        id: viewport
        Layout.fillWidth: true
        Layout.fillHeight: true
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        contentHeight: body.implicitHeight
        ScrollBar.vertical: ScrollBar {}
        TextEdit {
            id: body
            objectName: "taskLog"
            width: Math.max(1, viewport.width - 12)
            readOnly: true
            selectByMouse: true
            persistentSelection: true
            wrapMode: TextEdit.Wrap
            textFormat: TextEdit.PlainText
            color: pane.colors.text
            selectionColor: pane.colors.accent_bg
        }
    }
}
