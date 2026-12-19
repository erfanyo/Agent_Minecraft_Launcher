import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

SettingsPage {
    id: page
    required property var labels
    required property var regions
    required property var strategies
    required property var sources
    required property string strategy
    required property string sourceKey
    property string regionKey
    property var customRows: []
    property string selectedId
    signal edited()
    signal addMirror(string name, string base)
    signal removeMirror(string identity)
    function clearInputs() { nameField.clear(); baseField.clear() }

    component Heading: Label { Layout.fillWidth: true; font.pixelSize: 18; font.bold: true; wrapMode: Text.Wrap }
    component Hint: Label { Layout.fillWidth: true; color: page.colors.muted; wrapMode: Text.Wrap; textFormat: Text.PlainText }
    component Pick: KeyPicker { Layout.fillWidth: true; Layout.maximumWidth: 520 }
    Heading { text: labels.title }
    Hint { text: labels.region }
    Pick {
        model: page.regions; selectedKey: page.regionKey
        onActivated: index => {
            page.regionKey = currentValue
            if (!currentValue) return
            page.strategy = model[index].strategy
            page.sourceKey = model[index].source
            page.edited()
        }
    }
    Hint { text: labels.regionHint }
    Hint { text: labels.strategy }
    Pick {
        id: strategyPicker; model: page.strategies; selectedKey: page.strategy
        onActivated: { page.strategy = currentValue; page.edited() }
    }
    Hint { text: page.strategies[strategyPicker.currentIndex].hint }
    Hint { text: labels.source }
    Pick {
        id: sourcePicker; model: page.sources; selectedKey: page.sourceKey
        enabled: page.strategy !== "official_only"
        onActivated: { page.sourceKey = currentValue; page.edited() }
    }
    Hint { text: page.sources[sourcePicker.currentIndex]?.hint || "" }
    Heading { text: labels.custom }
    Hint { text: labels.help }
    AppTextField { id: nameField; Layout.fillWidth: true; placeholderText: labels.name; selectByMouse: true }
    AppTextField { id: baseField; Layout.fillWidth: true; placeholderText: labels.url; selectByMouse: true }
    ActionButton { colors: page.colors; text: labels.add; onClicked: page.addMirror(nameField.text,baseField.text) }
    Repeater {
        model: page.customRows
        ActionButton {
            required property var modelData
            Layout.fillWidth: true; alignStart: true; colors: page.colors
            text: modelData.name + " — " + modelData.url
            selected: page.selectedId === modelData.id
            onClicked: page.selectedId = modelData.id
        }
    }
    ActionButton {
        enabled: page.selectedId.length > 0
        colors: page.colors; text: labels.remove; onClicked: page.removeMirror(page.selectedId)
    }
}
