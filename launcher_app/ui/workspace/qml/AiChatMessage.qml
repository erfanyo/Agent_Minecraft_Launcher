import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: message
    required property int entryIndex
    required property string kind
    required property string label
    required property string text
    required property var segments
    required property string action
    required property string actionText
    required property string plainText
    required property var colors
    required property var labels
    property bool focusMode: false
    property bool hasSelection: false
    property string selectedText: ""
    readonly property bool bubble: kind === "user" || kind === "ai" || kind === "amcl"
    signal linkChosen(url address)
    signal quoteRequested()
    signal selectAllRequested()
    signal copyRequested()
    signal selectionUpdated()

    implicitHeight: layout.implicitHeight + (bubble ? 16 : 4)
    height: implicitHeight

    function currentSelection() {
        const selected = []
        if (body.selectedText) selected.push(body.selectedText)
        for (let index = 0; index < segmentRepeater.count; ++index) {
            const loader = segmentRepeater.itemAt(index)
            if (loader && loader.item && loader.item.selectedText)
                selected.push(loader.item.selectedText)
        }
        return selected.join("\n")
    }
    function refreshSelection() {
        selectedText = currentSelection()
        selectionUpdated()
    }
    function clearSelection() {
        body.deselect()
        for (let index = 0; index < segmentRepeater.count; ++index) {
            const loader = segmentRepeater.itemAt(index)
            if (loader && loader.item && loader.item.deselect) loader.item.deselect()
        }
        selectedText = ""
    }
    function copySelection() {
        if (body.selectedText) body.copy()
        for (let index = 0; index < segmentRepeater.count; ++index) {
            const loader = segmentRepeater.itemAt(index)
            if (loader && loader.item && loader.item.selectedText) loader.item.copy()
        }
    }

    Rectangle {
        anchors.fill: parent
        visible: message.bubble
        radius: 8
        color: message.kind === "user" ? message.colors.chat_user : message.colors.bg1
    }

    ColumnLayout {
        id: layout
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: message.bubble ? 8 : 2
        spacing: 4

        Text {
            visible: message.label.length > 0
            Layout.fillWidth: true
            Layout.preferredHeight: visible ? implicitHeight : 0
            text: message.label
            textFormat: Text.PlainText
            font.bold: true
            color: message.kind === "ai" ? message.colors.success : message.colors.accent
        }

        TextEdit {
            id: body
            objectName: "chatMessageText"
            visible: text.length > 0
            Layout.fillWidth: true
            Layout.preferredHeight: visible ? contentHeight : 0
            text: message.text
            readOnly: true
            selectByMouse: true
            persistentSelection: true
            activeFocusOnTab: true
            wrapMode: TextEdit.Wrap
            textFormat: TextEdit.PlainText
            color: message.kind === "system" || message.kind === "tool" ? message.colors.muted : message.colors.text
            selectionColor: message.colors.accent_bg
            onSelectedTextChanged: message.refreshSelection()
            TapHandler { acceptedButtons: Qt.RightButton; onTapped: menu.popup() }
        }

        Repeater {
            id: segmentRepeater
            model: message.segments
            delegate: Loader {
                id: segmentLoader
                required property var modelData
                Layout.fillWidth: true
                Layout.preferredHeight: item ? (item.contentHeight !== undefined ? item.contentHeight : item.implicitHeight) : 0
                sourceComponent: modelData.kind === "table" ? tableSegment : textSegment
                onLoaded: {
                    if (modelData.kind === "table") {
                        item.title = modelData.title
                        item.columns = modelData.columns
                        item.rows = modelData.rows
                        item.cells = modelData.cells
                        item.columnCount = modelData.columnCount
                    } else {
                        item.text = modelData.text
                    }
                }
            }
        }

        ActionButton {
            objectName: "messageAction"
            visible: message.actionText.length > 0
            Layout.preferredHeight: visible ? 26 : 0
            height: 26
            colors: message.colors
            text: message.actionText
            onClicked: message.linkChosen(message.action)
        }
    }

    Component {
        id: textSegment
        TextEdit {
            objectName: "chatMessageSegment"
            readOnly: true
            selectByMouse: true
            persistentSelection: true
            wrapMode: TextEdit.Wrap
            textFormat: TextEdit.PlainText
            color: message.kind === "tool" ? message.colors.muted : message.colors.text
            selectionColor: message.colors.accent_bg
            onSelectedTextChanged: message.refreshSelection()
            TapHandler { acceptedButtons: Qt.RightButton; onTapped: menu.popup() }
        }
    }

    Component {
        id: tableSegment
        AiChatTable { colors: message.colors }
    }

    AppMenu {
        id: menu
        popupType: Popup.Window
        AppMenuItem { text: message.labels.copy; enabled: message.hasSelection; onTriggered: message.copyRequested() }
        AppMenuItem { text: message.labels.all; onTriggered: message.selectAllRequested() }
        AppMenuItem {
            text: message.labels.quote
            visible: message.focusMode && message.hasSelection
            height: visible ? implicitHeight : 0
            onTriggered: message.quoteRequested()
        }
    }
}
