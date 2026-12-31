import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

RowLayout {
    id: bar
    required property var colors
    required property var labels
    property string paintMode: "atlas"
    property string tool: "brush"
    property string arm: "classic"
    property bool canUndo: false
    property bool canRedo: false
    signal action(string key)
    signal mirrorChangedByUser(bool enabled)
    function focusBack() { back.forceActiveFocus() }

    component ActionButton: ToolButton {
        required property string key
        property string glyph: ""
        property bool iconOnly: false
        property bool selected: false
        objectName: key
        text: bar.labels[key]
        Accessible.name: text
        display: iconOnly ? AbstractButton.IconOnly : AbstractButton.TextBesideIcon
        icon.source: glyph ? Qt.resolvedUrl("../../../../icons/" + glyph + ".svg") : ""
        icon.width: 18
        icon.height: 18
        icon.color: enabled ? bar.colors.text : bar.colors.muted
        palette.buttonText: enabled ? bar.colors.text : bar.colors.muted
        AppToolTip {
            visible: parent.hovered && parent.iconOnly
            text: parent.text
        }
        focusPolicy: Qt.StrongFocus
        background: Rectangle {
            radius: 6
            color: parent.selected ? bar.colors.accent_bg : parent.hovered ? bar.colors.btn_bg : "transparent"
            border.color: parent.visualFocus ? bar.colors.accent : "transparent"
            Behavior on color { ColorAnimation { duration: bar.colors.motion ? 120 : 0 } }
        }
        Keys.onReturnPressed: clicked()
        onClicked: bar.action(key)
    }
    ActionButton { id: back; key: "back"; glyph: "arrow-left" }
    Row {
        ActionButton { key: "atlas"; glyph: "skin-cube-net"; iconOnly: true; selected: bar.paintMode === key }
        ActionButton { key: "model"; glyph: "skin-cube"; iconOnly: true; selected: bar.paintMode === key }
    }
    Row {
        ActionButton { key: "brush"; glyph: "skin-brush"; iconOnly: true; selected: bar.tool === key }
        ActionButton { key: "erase"; glyph: "skin-eraser"; iconOnly: true; selected: bar.tool === key }
    }
    SettingsPage.PreferenceSwitch {
        Layout.fillWidth: false
        colors: bar.colors
        objectName: "mirror"
        text: bar.labels.mirror
        palette.windowText: bar.colors.text
        onToggled: bar.mirrorChangedByUser(checked)
    }
    ActionButton { key: "undo"; glyph: "skin-undo"; iconOnly: true; enabled: bar.canUndo }
    ActionButton { key: "redo"; glyph: "skin-redo"; iconOnly: true; enabled: bar.canRedo }
    Item { Layout.fillWidth: true }
    Row {
        ActionButton { key: "classic"; selected: bar.arm === key }
        ActionButton { key: "slim"; selected: bar.arm === key }
    }
}
