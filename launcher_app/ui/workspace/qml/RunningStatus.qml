import QtQuick
import QtQuick.Controls

Row {
    id: root
    required property var colors
    required property string gameText
    required property string serverText
    required property string gameHint
    required property string serverHint
    property bool gameActive: false
    property bool serverActive: false
    spacing: 14

    component Status: Text {
        required property bool running
        required property string hint
        width: Math.min(160, implicitWidth)
        height: 32
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
        font.bold: running
        color: running ? root.colors.success : root.colors.muted
        Accessible.role: Accessible.StaticText
        Accessible.name: text
        Accessible.description: hint
        HoverHandler { id: hover }
        ToolTip.visible: hover.hovered
        ToolTip.delay: 500
        ToolTip.text: hint
    }
    Status { text: root.gameText; hint: root.gameHint; running: root.gameActive }
    Status { text: root.serverText; hint: root.serverHint; running: root.serverActive }
}
