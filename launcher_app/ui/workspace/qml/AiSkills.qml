import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: page
    objectName: "skillsMcpDialog"
    required property var colors
    required property var groups
    required property var labels
    required property var mcpClients
    property bool embedded: false
    property int currentTab: 0
    property bool clientsDirty: false
    property string clientStatus: ""
    signal dismiss()
    signal toggle(string key, bool enabled)
    signal saveClients(var rows)
    color: embedded ? colors.chat_panel : colors.bg1
    radius: embedded ? 8 : 0

    function markClientsDirty() {
        clientsDirty = true
        clientStatus = labels.unsaved
    }
    function updateClient(index, key, value) {
        mcpClients[index][key] = value
        markClientsDirty()
    }
    function addClient() {
        const next = mcpClients.slice()
        next.push({name: "mcp" + (next.length + 1), transport: "http", target: ""})
        mcpClients = next
        markClientsDirty()
    }
    function removeClient(index) {
        const next = mcpClients.slice()
        next.splice(index, 1)
        mcpClients = next
        markClientsDirty()
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: page.embedded ? 8 : 14
        spacing: 10
        RowLayout {
            Layout.fillWidth: true
            ActionButton {
                objectName: "skillsTab"
                colors: page.colors; text: page.labels.skills; selected: page.currentTab === 0
                Layout.fillWidth: true
                onClicked: page.currentTab = 0
            }
            ActionButton {
                objectName: "mcpTab"
                colors: page.colors; text: page.labels.mcp; selected: page.currentTab === 1
                Layout.fillWidth: true
                onClicked: page.currentTab = 1
            }
            Item { Layout.fillWidth: true }
        }
        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: page.currentTab
            Item {
                ColumnLayout {
                    anchors.fill: parent
                    ScrollView {
                        id: skillScroll
                        Layout.fillWidth: true; Layout.fillHeight: true
                        contentWidth: availableWidth; clip: true
                        ColumnLayout {
                            width: skillScroll.availableWidth
                            Repeater {
                                model: page.groups
                                ColumnLayout {
                                    required property var modelData
                                    id: group
                                    Layout.fillWidth: true
                                    Label { text: group.modelData.title; font.bold: true; color: page.colors.text }
                                    Label {
                                        visible: !group.modelData.items.length; text: page.labels.empty
                                        color: page.colors.muted; Layout.fillWidth: true; wrapMode: Text.Wrap
                                    }
                                    Repeater {
                                        model: group.modelData.items
                                        ColumnLayout {
                                            required property var modelData
                                            id: row
                                            Layout.fillWidth: true
                                            SettingsPage.PreferenceSwitch {
                                                objectName: "skillSwitch"
                                                colors: page.colors; Layout.fillWidth: true; text: row.modelData.name
                                                checked: row.modelData.enabled
                                                Accessible.name: row.modelData.name
                                                onToggled: page.toggle(row.modelData.id, checked)
                                            }
                                            Label {
                                                Layout.fillWidth: true
                                                text: row.modelData.category + " · " + row.modelData.description
                                                textFormat: Text.PlainText; wrapMode: Text.Wrap; color: page.colors.muted
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                    Label {
                        Layout.fillWidth: true; text: page.labels.hint
                        color: page.colors.muted; wrapMode: Text.Wrap
                    }
                }
            }
            Item {
                ColumnLayout {
                    anchors.fill: parent
                    spacing: 8
                    Label {
                        Layout.fillWidth: true; text: page.labels.mcpHint
                        color: page.colors.text; wrapMode: Text.Wrap
                    }
                    Label {
                        Layout.fillWidth: true; text: page.labels.securityHint
                        color: page.colors.muted; wrapMode: Text.Wrap
                    }
                    ScrollView {
                        id: clientScroll
                        Layout.fillWidth: true; Layout.fillHeight: true
                        contentWidth: availableWidth; clip: true
                        ColumnLayout {
                            width: clientScroll.availableWidth
                            spacing: 8
                            Label {
                                visible: !page.mcpClients.length; text: page.labels.emptyMcp
                                Layout.fillWidth: true; wrapMode: Text.Wrap; color: page.colors.muted
                            }
                            Repeater {
                                id: clientRepeater
                                objectName: "mcpClientRepeater"
                                model: page.mcpClients
                                Rectangle {
                                    required property var modelData
                                    required property int index
                                    id: clientRow
                                    Layout.fillWidth: true
                                    implicitHeight: clientFields.implicitHeight + 16
                                    color: page.colors.panel_bg
                                    radius: 8
                                    ColumnLayout {
                                        id: clientFields
                                        anchors.top: parent.top
                                        anchors.left: parent.left
                                        anchors.right: parent.right
                                        anchors.margins: 8
                                        spacing: 6
                                        GridLayout {
                                            id: clientTop
                                            Layout.fillWidth: true
                                            columns: clientRow.width < 390 ? 2 : 3
                                            columnSpacing: 6
                                            rowSpacing: 6
                                            AppTextField {
                                                objectName: "clientName"
                                                Layout.fillWidth: true
                                                Layout.columnSpan: clientTop.columns === 2 ? 2 : 1
                                                text: clientRow.modelData.name
                                                placeholderText: page.labels.name
                                                selectByMouse: true
                                                onTextEdited: page.updateClient(clientRow.index, "name", text)
                                            }
                                            KeyPicker {
                                                objectName: "clientTransport"
                                                Layout.fillWidth: true
                                                Layout.preferredWidth: 116
                                                model: [
                                                    {key: "http", label: "HTTP"},
                                                    {key: "stdio", label: "stdio"}
                                                ]
                                                selectedKey: clientRow.modelData.transport
                                                onActivated: page.updateClient(clientRow.index, "transport", currentValue)
                                            }
                                            ActionButton {
                                                objectName: "removeClient"
                                                colors: page.colors; text: page.labels.remove
                                                Layout.fillWidth: true
                                                captionFontSize: 12
                                                onClicked: page.removeClient(clientRow.index)
                                            }
                                        }
                                        AppTextField {
                                            objectName: "clientTarget"
                                            Layout.fillWidth: true
                                            text: clientRow.modelData.target
                                            placeholderText: clientRow.modelData.transport === "stdio"
                                                             ? page.labels.command : page.labels.address
                                            selectByMouse: true
                                            onTextEdited: page.updateClient(clientRow.index, "target", text)
                                        }
                                    }
                                }
                            }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        ActionButton {
                            objectName: "addClient"
                            colors: page.colors; text: page.labels.add
                            onClicked: page.addClient()
                        }
                        Item { Layout.fillWidth: true }
                        ActionButton {
                            objectName: "saveClients"
                            colors: page.colors; text: page.labels.save; primary: true
                            enabled: page.clientsDirty
                            onClicked: page.saveClients(page.mcpClients)
                        }
                    }
                    Label {
                        objectName: "clientStatus"
                        visible: !!text; text: page.clientStatus
                        Layout.fillWidth: true; wrapMode: Text.Wrap; color: page.colors.muted
                    }
                }
            }
        }
        ActionButton {
            visible: !page.embedded
            Layout.alignment: Qt.AlignRight
            colors: page.colors; text: page.labels.close; onClicked: page.dismiss()
        }
    }
    Shortcut { sequence: "Escape"; enabled: page.visible; onActivated: page.dismiss() }
}
