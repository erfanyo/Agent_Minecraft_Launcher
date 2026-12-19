import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

RowLayout {
    id: row
    ResourceBackdrop { surface: row; colors: row.colors; visible: row.showBackdrop }
    required property var colors
    property bool showBackdrop: true
    property string caption
    property string retryText
    property bool busy: false
    property bool retryVisible: false
    property bool warning: false
    signal retry()
    Label { Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText; text: row.caption; color: row.warning ? row.colors.text : row.colors.muted }
    BusyIndicator { visible: row.busy; running: visible; implicitWidth: 20; implicitHeight: 20 }
    ActionButton { colors: row.colors; visible: row.retryVisible; text: row.retryText; onClicked: row.retry() }
}
