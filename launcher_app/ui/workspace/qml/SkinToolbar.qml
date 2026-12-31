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
        property bool pillMode: false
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
        implicitHeight: 34
        background: Rectangle {
            radius: 8
            color: (parent.selected && !parent.pillMode) ? bar.colors.accent_bg
                  : (parent.pillMode
                     ? (parent.hovered && !parent.selected ? Qt.alpha(bar.colors.accent, 0.12) : "transparent")
                     : (parent.hovered ? Qt.alpha(bar.colors.accent, 0.14) : Qt.alpha(bar.colors.btn_bg, 0.92)))
            border.color: parent.pillMode ? "transparent" : (parent.visualFocus ? bar.colors.accent : Qt.alpha(bar.colors.btn_border, 0.6))
            Behavior on color { ColorAnimation { duration: bar.colors.motion === false ? 0 : 120 } }
        }
        Keys.onReturnPressed: clicked()
        onClicked: bar.action(key)
    }

    // Segmented button group with a sliding accent pill behind the active choice.
    component PillGroup: Item {
        id: group
        default property alias choices: innerRow.data
        implicitWidth: innerRow.implicitWidth
        implicitHeight: innerRow.implicitHeight
        property Item activeItem: {
            var found = null
            for (var i = 0; i < innerRow.children.length; ++i) {
                var c = innerRow.children[i]
                if (c.selected === true)
                    found = c
            }
            return found
        }
        Rectangle {
            id: groupPill
            z: 0
            radius: 8
            height: innerRow.implicitHeight
            anchors.verticalCenter: parent.verticalCenter
            x: group.activeItem ? (innerRow.x + group.activeItem.x) : 0
            width: group.activeItem ? group.activeItem.width : 0
            color: bar.colors.accent_bg
            Behavior on x { NumberAnimation { duration: bar.colors.motion === false ? 0 : 190; easing.type: Easing.OutCubic } }
            Behavior on width { NumberAnimation { duration: bar.colors.motion === false ? 0 : 190; easing.type: Easing.OutCubic } }
        }
        Row {
            id: innerRow
            z: 1
            spacing: 0
            y: (group.height - height) / 2
        }
    }
    ActionButton { id: back; key: "back"; glyph: "arrow-left" }
    PillGroup {
        ActionButton { pillMode: true; key: "atlas"; glyph: "skin-cube-net"; iconOnly: true; selected: bar.paintMode === key }
        ActionButton { pillMode: true; key: "model"; glyph: "skin-cube"; iconOnly: true; selected: bar.paintMode === key }
    }
    PillGroup {
        ActionButton { pillMode: true; key: "brush"; glyph: "skin-brush"; iconOnly: true; selected: bar.tool === key }
        ActionButton { pillMode: true; key: "erase"; glyph: "skin-eraser"; iconOnly: true; selected: bar.tool === key }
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
    PillGroup {
        ActionButton { pillMode: true; key: "classic"; selected: bar.arm === key }
        ActionButton { pillMode: true; key: "slim"; selected: bar.arm === key }
    }
}
