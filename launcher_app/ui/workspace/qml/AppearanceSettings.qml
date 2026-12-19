import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import QtQuick.Layouts

SettingsPage {
    id: page
    required property var labels
    required property var choices
    required property string modeKey
    required property string themeKey
    required property string sourceKey
    required property string presetKey
    required property bool animations
    required property int maskValue
    required property int blurValue
    required property string userPath
    property string templateKey
    property var custom: ({})
    property string readability
    property bool warning
    property string colorSlot
    property string colorTitle
    property color colorValue: "white"
    readonly property bool dragging: blur.pressed || mask.pressed
    signal modeEdited()
    signal visualEdited()
    signal themeEdited()
    signal strengthEdited(bool isMask)
    signal command(string action, string argument)
    signal colorPicked(string slot, string value)
    signal imageDropped(url localUrl)

    function chooseColor(slot, title, value) {
        page.colorSlot = slot
        page.colorTitle = title
        page.colorValue = value
        colorDialog.open()
    }

    ColorDialog {
        id: colorDialog
        objectName: "colorDialog"
        title: page.colorTitle
        selectedColor: page.colorValue
        onAccepted: page.colorPicked(page.colorSlot, selectedColor.toString())
        onRejected: page.colorSlot = ""
    }

    component Heading: Label { Layout.fillWidth: true; font.pixelSize: 18; font.bold: true }
    component Hint: Label { Layout.fillWidth: true; color: page.colors.muted; wrapMode: Text.Wrap; textFormat: Text.PlainText }
    component Picker: KeyPicker { Layout.fillWidth: true; Layout.maximumWidth: 460 }
    Heading { text: labels.appearance }
    Hint { text: labels.mode }
    Picker {
        objectName: "modePicker"; model: choices.mode; selectedKey: page.modeKey
        onActivated: { page.modeKey = currentValue; page.modeEdited() }
    }
    Hint { text: labels.modeHint }
    Hint { text: labels.theme }
    Picker { model: choices.theme; selectedKey: page.themeKey; onActivated: { page.themeKey = currentValue; page.themeEdited() } }
    SettingsPage.PreferenceSwitch {
        colors: page.colors; checked: page.animations; text: labels.motion
        onToggled: { page.animations = checked; page.visualEdited() }
    }
    Hint { text: labels.motionHint }
    Heading { text: labels.paletteTitle }
    Flow {
        Layout.fillWidth: true; Layout.preferredHeight: implicitHeight; spacing: 6
        Repeater {
            model: page.choices.colors
            ActionButton {
                required property var modelData
                colors: page.colors
                text: modelData.label + " · " + (page.custom[modelData.key] || page.labels.normal)
                onClicked: page.command("color",modelData.key)
            }
        }
        ActionButton { colors: page.colors; text: page.labels.reset; onClicked: page.command("resetColors","") }
    }
    Hint { text: labels.colorHint }
    Hint { text: labels.templateLabel }
    Picker { model: choices.templates; selectedKey: page.templateKey; onActivated: page.templateKey = currentValue }
    ActionButton { colors: page.colors; text: labels.apply; onClicked: page.command("template",page.templateKey) }
    Hint { text: page.readability; color: page.warning ? page.colors.danger : page.colors.success }
    Heading { text: labels.wallpaper }
    Hint { text: labels.source }
    Picker {
        model: choices.sources; selectedKey: page.sourceKey
        onActivated: { page.sourceKey = currentValue; page.visualEdited() }
    }
    Hint {
        text: labels.official; textFormat: Text.StyledText; linkColor: page.colors.accent_bright
        onLinkActivated: Qt.openUrlExternally("https://www.minecraft.net/zh-hans/collectibles")
    }
    Hint { visible: page.sourceKey === "preset"; text: labels.preset }
    Picker {
        visible: page.sourceKey === "preset"; model: choices.presets; selectedKey: page.presetKey
        onActivated: { page.presetKey = currentValue; page.visualEdited() }
    }
    ActionButton {
        Layout.fillWidth: true
        visible: page.sourceKey === "user"; colors: page.colors
        text: labels.pick
        onClicked: page.command("wallpaper","")
        DropArea {
            anchors.fill: parent
            onEntered: drag => { drag.accepted = drag.hasUrls && drag.urls.length === 1 && drag.urls[0].toString().toLowerCase().startsWith("file:") }
            onDropped: drop => { if (drop.hasUrls && drop.urls.length === 1) page.imageDropped(drop.urls[0]) }
        }
    }
    Hint { visible: page.sourceKey === "user"; text: page.userPath || labels.noFile }
    Hint { text: labels.blur.replace("{v0}",page.blurValue) + (page.blurValue ? "" : labels.off) }
    Slider {
        id: blur
        Layout.fillWidth: true
        objectName: "wallpaperBlur"
        enabled: page.sourceKey !== "none"; from: 0; to: 80; stepSize: 1; value: page.blurValue
        Accessible.name: labels.blur.replace("{v0}",page.blurValue)
        onMoved: { page.blurValue = Math.round(value); page.strengthEdited(false) }
        onPressedChanged: if (!pressed) page.visualEdited()
    }
    Hint { text: labels.mask.replace("{v0}",page.maskValue) }
    Slider {
        id: mask
        Layout.fillWidth: true
        objectName: "wallpaperMask"
        from: 0; to: 80; stepSize: 1; value: page.maskValue
        Accessible.name: labels.mask.replace("{v0}",page.maskValue)
        onMoved: { page.maskValue = Math.round(value); page.strengthEdited(true) }
        onPressedChanged: if (!pressed) page.visualEdited()
    }
    ActionButton { colors: page.colors; text: labels.defaults; onClicked: page.command("defaults","") }
    Hint { text: labels.wallHint }
}
