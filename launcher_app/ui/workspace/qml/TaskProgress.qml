import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: page
    required property var colors
    required property string cancelLabel
    property string status
    property int progress: 0
    property bool busy: true
    property bool cancellable: false
    property bool compact: false
    signal dismiss()
    signal cancel()
    color: colors.bg1
    function appendLog(message) { logPane.appendLog(message) }
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 10
        Label { Layout.fillWidth: true; text: page.status; color: page.colors.text; textFormat: Text.PlainText; wrapMode: Text.Wrap; maximumLineCount: 3; elide: Text.ElideRight }
        ProgressBar { Layout.fillWidth: true; from: 0; to: 1000; value: page.progress; indeterminate: page.busy; palette.highlight: page.colors.accent }
        LogPane {
            id: logPane
            visible: !page.compact
            Layout.fillHeight: true
            Layout.fillWidth: true
            colors: page.colors
        }
        ActionButton { visible: !page.compact; Layout.alignment: Qt.AlignRight; colors: page.colors; text: page.cancelLabel; enabled: page.cancellable; onClicked: page.cancel() }
    }
}
