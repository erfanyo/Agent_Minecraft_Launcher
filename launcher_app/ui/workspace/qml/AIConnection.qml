import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

SettingsPage {
    id: page
    required property var labels
    required property var providers
    required property string provider
    required property string baseUrlText
    required property string keyText
    required property string modelName
    property bool dialogMode
    property bool fetching
    property var remoteModels: []
    property string message
    signal selectProvider(string identity)
    signal fetch()
    signal edited()
    signal dismiss()
    Label { text: labels.provider }
    KeyPicker {
        Layout.fillWidth: true; model: page.providers; selectedKey: page.provider
        onActivated: page.selectProvider(currentValue)
    }
    Label { text: labels.base }
    AppTextField {
        Layout.fillWidth: true; text: page.baseUrlText; selectByMouse: true
        Accessible.name: labels.base
        onTextEdited: { page.baseUrlText = text; page.remoteModels = []; page.edited() }
    }
    Label { text: labels.key }
    AppTextField {
        Layout.fillWidth: true; text: page.keyText; echoMode: TextInput.Password; selectByMouse: true
        Accessible.name: labels.key
        AppToolTip {
            visible: parent.hovered && page.provider === "mimo"
            text: page.labels.mimoHint
        }
        onTextEdited: { page.keyText = text; page.remoteModels = []; page.edited() }
    }
    Label { text: labels.model }
    AppTextField {
        Layout.fillWidth: true; text: page.modelName; selectByMouse: true
        Accessible.name: labels.model
        onTextEdited: { page.modelName = text; page.edited() }
    }
    ActionButton {
        colors: page.colors; enabled: !page.fetching
        text: page.fetching ? labels.fetching : labels.fetch
        tipText: labels.fetchHint
        onClicked: page.fetch()
    }
    AppTextField {
        id: query; objectName: "modelQuery"; visible: page.remoteModels.length > 0; Layout.fillWidth: true
        placeholderText: labels.search; selectByMouse: true
        onAccepted: {
            const exact = results.model.find(v => v.toLowerCase() === text.trim().toLowerCase())
            if (results.count) page.chooseModel(exact || results.model[0])
        }
        Keys.onDownPressed: if (results.count) { results.currentIndex = 0; results.forceActiveFocus() }
    }
    function chooseModel(value: string) { page.modelName = value; page.edited() }
    onRemoteModelsChanged: query.clear()
    ListView {
        id: results; objectName: "remoteModels"
        Layout.fillWidth: true; Layout.preferredHeight: Math.min(10, count) * 34
        visible: count > 0; clip: true; keyNavigationEnabled: true
        model: page.remoteModels.filter(v => v.toLowerCase().includes(query.text.trim().toLowerCase()))
        ScrollBar.vertical: ScrollBar {}
        Keys.onReturnPressed: if (currentIndex >= 0) page.chooseModel(model[currentIndex])
        delegate: ActionButton {
            required property string modelData
            width: results.width; height: 34; alignStart: true; colors: page.colors
            text: modelData; selected: ListView.isCurrentItem || page.modelName === modelData
            onClicked: page.chooseModel(modelData)
        }
    }
    Label { visible: text.length > 0; Layout.fillWidth: true; text: page.message; textFormat: Text.PlainText; wrapMode: Text.Wrap }
    Label { Layout.fillWidth: true; text: labels.hint; wrapMode: Text.Wrap; color: page.colors.muted; textFormat: Text.StyledText }
    Label { visible: page.dialogMode; text: labels.autosave; color: page.colors.muted }
    ActionButton { visible: page.dialogMode; colors: page.colors; text: labels.close; onClicked: page.dismiss() }
}
