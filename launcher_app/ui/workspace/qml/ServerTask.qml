import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: page
    required property var colors
    required property string status
    property bool busy: false
    property int total: 0
    property int done: 0
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    Label { Layout.fillWidth: true; color: page.colors.text; text: page.status; textFormat: Text.PlainText; wrapMode: Text.Wrap }
    ProgressBar { Layout.fillWidth: true; visible: page.busy; indeterminate: page.total <= 0; to: Math.max(1, page.total); value: page.done }
}
