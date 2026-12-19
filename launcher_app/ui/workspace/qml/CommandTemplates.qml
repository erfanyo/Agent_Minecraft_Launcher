import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

SettingsPage {
    id: page
    required property var groups
    required property var labels
    signal send(string command)
    signal copyRequested(string command)
    readonly property var entry: template.currentIndex >= 0 ? template.model[template.currentIndex] : null
    property var values: ({})
    onEntryChanged: values = ({})
    Label { Layout.fillWidth: true; text: labels.version; wrapMode: Text.Wrap }
    Label { text: labels.category }
    AppComboBox {
        id: category; objectName: "category"; Layout.fillWidth: true; model: page.groups; textRole: "label"
    }
    Label { text: labels.template }
    AppComboBox {
        id: template; objectName: "templates"; Layout.fillWidth: true; textRole: "label"
        model: category.currentIndex >= 0 ? page.groups[category.currentIndex].entries : []
        onModelChanged: currentIndex = count ? 0 : -1
    }
    Repeater {
        model: page.entry ? page.entry.fields : []
        RowLayout {
            required property var modelData
            Layout.fillWidth: true
            Label { text: modelData.key }
            AppTextField {
                Layout.fillWidth: true; placeholderText: modelData.hint
                text: page.values[modelData.key] || ""
                onTextEdited: page.values = Object.assign({}, page.values, {[modelData.key]: text})
            }
        }
    }
    Label { text: labels.preview }
    TextArea {
        id: preview; objectName: "commandPreview"; Layout.fillWidth: true; readOnly: true; selectByMouse: true
        wrapMode: TextEdit.Wrap; textFormat: TextEdit.PlainText
        text: page.entry ? page.entry.command.replace(/\{(\w+)\}/g, (raw, key) => (page.values[key] || "").trim() || raw) : ""
    }
    RowLayout {
        ActionButton { colors: page.colors; text: labels.send; enabled: !!preview.text; onClicked: page.send(preview.text) }
        ActionButton { colors: page.colors; text: labels.copy; enabled: !!preview.text; onClicked: page.copyRequested(preview.text) }
    }
}
