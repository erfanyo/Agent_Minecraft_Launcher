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
    property string combinedText: ""
    property string combinedHint: ""
    property bool combinedActive: false
    spacing: 14

    component Status: Text {
        required property bool running
        required property string hint
        width: Math.min(200, implicitWidth)
        height: 32
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
        font.bold: running
        color: running ? root.colors.success : root.colors.muted
        Accessible.role: Accessible.StaticText
        Accessible.name: text
        Accessible.description: hint
        HoverHandler { id: hover }
        AppToolTip {
            visible: hover.hovered && parent.hint.length > 0
            delay: 400
            text: parent.hint
        }
    }

    Status {
        objectName: "combinedStatus"
        text: root.combinedText || root.gameText
        hint: root.combinedHint || root.gameHint
        running: root.combinedActive
    }
}
