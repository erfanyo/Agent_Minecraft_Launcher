import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

RowLayout {
    id: bar
    required property var colors
    required property string status
    required property string importLabel
    property bool showImport: true
    property bool warning: false
    property real done: 0
    property real total: 100
    signal importPack()
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    Label {
        Layout.fillWidth: true
        text: bar.status; textFormat: Text.PlainText; elide: Text.ElideRight
        color: bar.warning ? bar.colors.danger : bar.colors.text
        AppToolTip {
            visible: hover.hovered && parent.truncated
            text: parent.text
        }
        HoverHandler { id: hover }
    }
    ProgressBar { Layout.preferredWidth: Math.min(110, bar.width * 0.18); from: 0; to: bar.total; value: bar.done }
    ActionButton { colors: bar.colors; text: bar.importLabel; visible: bar.showImport; onClicked: bar.importPack() }
}
