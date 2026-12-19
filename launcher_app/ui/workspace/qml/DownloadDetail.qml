import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: page
    required property var colors
    required property var labels
    property real done: 0
    property real total: 1
    property bool hasCancel
    property bool hasRetry
    property bool canCancel
    property bool canRetry
    signal cancel()
    signal retry()
    function appendLog(text) { log.appendLog(text) }
    function clearLog() { log.clearLog() }
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 10
        LogPane { id: log; colors: page.colors; Layout.fillWidth: true; Layout.fillHeight: true }
        RowLayout {
            Layout.fillWidth: true
            Label { text: page.labels.progress; color: page.colors.text }
            ProgressBar { Layout.fillWidth: true; from: 0; to: Math.max(page.total, 1); value: page.done; palette.highlight: page.colors.accent }
            Label { text: page.done + " / " + page.total; color: page.colors.text }
        }
        RowLayout {
            ActionButton { colors: page.colors; text: page.labels.cancel; visible: page.hasCancel; enabled: page.canCancel; onClicked: page.cancel() }
            ActionButton {
                colors: page.colors; text: page.labels.retry
                visible: page.hasRetry; enabled: page.canRetry; onClicked: page.retry()
                ToolTip.visible: hovered
                ToolTip.text: page.labels.retryHint
            }
        }
    }
}
