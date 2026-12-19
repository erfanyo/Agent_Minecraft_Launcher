import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

ColumnLayout {
    id: log
    required property var colors
    required property var labels
    property alias query: search.text
    property string counter
    property bool hasMatches: false
    signal step(int direction)
    function reveal(first, last) {
        body.select(first, last)
        const r = body.positionToRectangle(first)
        if (r.y < viewport.contentY || r.y + r.height > viewport.contentY + viewport.height)
            viewport.contentY = Math.max(0, Math.min(r.y, viewport.contentHeight - viewport.height))
    }
    function follow(shouldFollow) {
        if (shouldFollow && !query.length) viewport.contentY = Math.max(0, viewport.contentHeight - viewport.height)
    }
    RowLayout {
        Layout.fillWidth: true
        AppTextField {
            id: search; Layout.fillWidth: true; Layout.minimumWidth: 35
            placeholderText: log.labels.search; onAccepted: log.step(1)
            color: log.colors.text; placeholderTextColor: log.colors.muted
            background: Rectangle { radius: 6; color: log.colors.bg1; border.color: search.activeFocus ? log.colors.accent : log.colors.btn_border }
        }
        Label { text: log.counter; color: log.colors.muted }
        ActionButton { text: "↑"; Accessible.name: log.labels.previous; colors: log.colors; enabled: log.hasMatches; onClicked: log.step(-1) }
        ActionButton { text: "↓"; Accessible.name: log.labels.next; colors: log.colors; enabled: log.hasMatches; onClicked: log.step(1) }
        ActionButton { text: log.labels.clear; colors: log.colors; onClicked: { search.clear(); body.deselect(); body.forceActiveFocus() } }
    }
    Flickable {
        id: viewport; Layout.fillWidth: true; Layout.fillHeight: true
        clip: true; boundsBehavior: Flickable.StopAtBounds
        contentHeight: body.implicitHeight
        ScrollBar.vertical: ScrollBar {}
        TextEdit {
            id: body; objectName: "serverLogText"; width: Math.max(1, viewport.width - 12)
            readOnly: true; selectByMouse: true; persistentSelection: true
            wrapMode: TextEdit.Wrap; textFormat: TextEdit.PlainText
            color: log.colors.text; selectionColor: log.colors.accent_bg
        }
    }
}
