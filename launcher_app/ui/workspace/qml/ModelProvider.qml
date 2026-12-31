import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: card
    required property var dataRow
    required property var host
    property bool expanded: dataRow.expanded
    property bool advanced
    property bool fetching
    property string fetchMessage
    property bool reachable: !!dataRow.reachable
    property string reachMessage: ""
    readonly property string pid: dataRow.pid
    implicitHeight: content.implicitHeight + 20
    radius: 10; color: Qt.alpha(host.colors.text, 0.05)
    function loadRows(rows) {
        catalog.clear()
        for (const row of rows) {
            const modalities = Array.isArray(row.input_modalities) ? row.input_modalities : ["text"]
            catalog.append({
                modelId: row.id || "", display: row.name || "",
                contextLength: row.context_window ? String(row.context_window) : "",
                maxOutput: row.max_output_tokens ? String(row.max_output_tokens) : "",
                textChecked: modalities.indexOf("text") >= 0,
                imageChecked: modalities.indexOf("image") >= 0
            })
        }
        if (catalog.count <= 20) search.clear()
    }
    ListModel { id: catalog }
    Component.onCompleted: loadRows(dataRow.models)
    Connections {
        target: card.host
        function onReplaceRows(identity, rows) { if (identity === card.pid) card.loadRows(rows) }
        function onFetchStatus(identity, busy, message) {
            if (identity === card.pid) { card.fetching = busy; card.fetchMessage = message }
        }
        function onProviderStatus(identity, available, message) {
            if (identity === card.pid) { card.reachable = available; card.reachMessage = message }
        }
    }
    ColumnLayout {
        id: content
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 10 }
        RowLayout {
            Layout.fillWidth: true
            Label { Layout.fillWidth: true; text: name.text.trim() || card.dataRow.label; font.bold: true; textFormat: Text.PlainText; elide: Text.ElideRight }
            Rectangle {
                implicitWidth: 9; implicitHeight: 9; radius: 5
                color: card.reachable ? card.host.colors.success : card.host.colors.danger
                HoverHandler { id: hover }
                AppToolTip {
                    visible: hover.hovered
                    text: card.reachable ? card.host.labels.available
                        : (card.reachMessage || card.host.labels.unreachable)
                }
            }
            ActionButton { colors: card.host.colors; text: card.expanded ? card.host.labels.fold : card.host.labels.edit; onClicked: { card.expanded = !card.expanded; card.host.expandedProvider(card.pid,card.expanded) } }
            ActionButton { colors: card.host.colors; text: card.host.labels.remove; onClicked: card.host.removeProvider(card.pid) }
        }
        ColumnLayout {
            visible: card.expanded; Layout.fillWidth: true
            AppTextField {
                id: name; visible: card.pid.startsWith("custom"); Layout.fillWidth: true
                text: card.dataRow.name; placeholderText: card.host.labels.name; selectByMouse: true
                onTextEdited: card.host.editProvider(card.pid,"name",text)
            }
            AppTextField {
                id: key; Layout.fillWidth: true; text: card.dataRow.api_key
                echoMode: TextInput.Password; placeholderText: card.host.labels.key; selectByMouse: true
                onTextEdited: card.host.editProvider(card.pid,"api_key",text)
            }
            ActionButton { colors: card.host.colors; text: card.advanced ? card.host.labels.foldAdvanced : card.host.labels.advanced; onClicked: card.advanced = !card.advanced }
            AppTextField {
                id: base; visible: card.advanced; Layout.fillWidth: true; text: card.dataRow.base_url
                placeholderText: card.host.labels.base; selectByMouse: true
                onTextEdited: card.host.editProvider(card.pid,"base_url",text)
            }
            Label { text: card.host.labels.catalog + " · " + catalog.count }
            Flow {
                Layout.fillWidth: true; Layout.preferredHeight: implicitHeight; spacing: 6
                ActionButton { colors: card.host.colors; text: card.host.labels.reset; onClicked: card.host.rowsAction(card.pid,"reset",-1) }
                ActionButton { colors: card.host.colors; enabled: !card.fetching; text: card.fetching ? card.host.labels.fetching : card.host.labels.fetch; onClicked: card.host.rowsAction(card.pid,"fetch",-1) }
            }
            Label { Layout.fillWidth: true; visible: text.length > 0; wrapMode: Text.Wrap; textFormat: Text.PlainText; text: card.fetchMessage }
            AppTextField { id: search; visible: catalog.count > 20; Layout.fillWidth: true; placeholderText: card.host.labels.search }
            ListView {
                id: list
                Layout.fillWidth: true; Layout.preferredHeight: Math.min(200, contentHeight)
                clip: true; model: catalog; reuseItems: false
                ScrollBar.vertical: ScrollBar {}
                delegate: Item {
                    id: item
            required property int index
            required property string modelId
            required property string display
            required property string contextLength
            required property string maxOutput
            required property bool textChecked
            required property bool imageChecked
            width: list.width
            visible: !search.text.trim() || (modelId + " " + display).toLowerCase().includes(search.text.trim().toLowerCase())
            height: visible ? line.implicitHeight + 3 : 0
            function chosenModalities() {
                const values = []
                if (textInputBox.checked) values.push("text")
                if (imageInputBox.checked) values.push("image")
                return values
            }
            ColumnLayout {
                id: line; width: parent.width; spacing: 4
                RowLayout {
                    Layout.fillWidth: true
                    AppTextField {
                        Layout.fillWidth: true; Layout.preferredWidth: 1; text: item.modelId; selectByMouse: true
                        placeholderText: card.host.labels.id
                        onTextEdited: { catalog.setProperty(item.index,"modelId",text); card.host.editRow(card.pid,item.index,"id",text) }
                    }
                    AppTextField {
                        Layout.fillWidth: true; Layout.preferredWidth: 1; text: item.display; selectByMouse: true
                        placeholderText: card.host.labels.display
                        onTextEdited: { catalog.setProperty(item.index,"display",text); card.host.editRow(card.pid,item.index,"name",text) }
                    }
                    ActionButton { colors: card.host.colors; text: "×"; Accessible.name: card.host.labels.remove; onClicked: card.host.rowsAction(card.pid,"remove",item.index) }
                }
                RowLayout {
                    Layout.fillWidth: true
                    ColumnLayout {
                        Layout.fillWidth: true
                        Label { text: card.host.labels.contextLength; color: card.host.colors.muted; font.pixelSize: 12 }
                        AppTextField {
                            Layout.fillWidth: true; text: item.contextLength; selectByMouse: true
                            placeholderText: card.host.labels.contextPlaceholder
                            onTextEdited: {
                                catalog.setProperty(item.index, "contextLength", text)
                                card.host.editRow(card.pid, item.index, "context_window", text)
                            }
                        }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        Label { text: card.host.labels.maxOutput; color: card.host.colors.muted; font.pixelSize: 12 }
                        AppTextField {
                            Layout.fillWidth: true; text: item.maxOutput; selectByMouse: true
                            placeholderText: card.host.labels.maxOutputPlaceholder
                            onTextEdited: {
                                catalog.setProperty(item.index, "maxOutput", text)
                                card.host.editRow(card.pid, item.index, "max_output_tokens", text)
                            }
                        }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Label { text: card.host.labels.inputModalities; color: card.host.colors.muted }
                    CheckBox {
                        id: textInputBox
                        text: card.host.labels.textInput; checked: item.textChecked; font.pixelSize: 13
                        onToggled: {
                            catalog.setProperty(item.index, "textChecked", checked)
                            card.host.editRow(card.pid, item.index, "input_modalities", item.chosenModalities())
                        }
                    }
                    CheckBox {
                        id: imageInputBox
                        text: card.host.labels.imageInput; checked: item.imageChecked; font.pixelSize: 13
                        onToggled: {
                            catalog.setProperty(item.index, "imageChecked", checked)
                            card.host.editRow(card.pid, item.index, "input_modalities", item.chosenModalities())
                        }
                    }
                }
            }
        }
            }
            ActionButton { colors: card.host.colors; text: card.host.labels.add; onClicked: card.host.rowsAction(card.pid,"add",-1) }
        }
    }
}
