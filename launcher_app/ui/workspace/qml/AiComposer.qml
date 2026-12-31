import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: panel
    required property var colors
    required property var labels
    property alias draft: input.text
    property alias hint: input.placeholderText
    property bool running: false
    property bool hasModel: true
    property bool vision: true
    property int used: 0
    property int limit: 1
    signal action(string key)
    property var images: []
    signal removeImage(int index)
    signal pasteRequested()
    signal optionChosen(string group, string key)
    signal configureEffort()
    signal manageModels()
    function showChoices(rows, configureText, modelMenu) {
        choices.parent = modelMenu ? modelTool : preferenceTool
        choices.sections = rows
        choices.configureText = configureText
        choices.manageText = modelMenu ? panel.labels.manageModels : ""
        choices.y = -choices.height
        if (!choices.opened) choices.open()
    }
    function closeChoices() { choices.close() }
    AiChoices {
        id: choices
        colors: panel.colors
        onChosen: (group,key) => panel.optionChosen(group,key)
        onConfigure: panel.configureEffort()
        onManage: { panel.closeChoices(); panel.manageModels() }
    }
    function pasteText() { input.paste() }
    function focusInput() { input.forceActiveFocus() }
    color: colors.chat_panel; radius: 8
    border.color: input.activeFocus ? colors.accent : colors.panel_border
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 5
        ListView {
            Layout.fillWidth: true; Layout.preferredHeight: 42
            visible: count > 0; orientation: ListView.Horizontal; clip: true
            model: panel.images
            delegate: Item {
                required property string modelData
                required property int index
                width: 60; height: 42
                Image { width: 42; height: 42; sourceSize.width: 84; source: parent.modelData; fillMode: Image.PreserveAspectFit }
                ToolButton { anchors.right: parent.right; text: "×"; Accessible.name: panel.labels.remove; onClicked: panel.removeImage(parent.index) }
            }
        }
        ScrollView {
            Layout.fillWidth: true; Layout.fillHeight: true
            TextArea {
                id: input
                objectName: "draft"
                textFormat: TextEdit.PlainText
                wrapMode: TextEdit.Wrap
                selectByMouse: true
                color: panel.colors.text
                placeholderTextColor: panel.colors.muted
                background: Item {}
                Keys.onPressed: event => {
                    if (input.inputMethodComposing) return
                    if (event.matches(StandardKey.Paste)) {
                        panel.pasteRequested()
                        event.accepted = true
                    } else if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter) && !(event.modifiers & Qt.ShiftModifier)) {
                        if (panel.hasModel && !panel.running && !event.isAutoRepeat) panel.action("enter")
                        event.accepted = true
                    }
                }
                TapHandler { acceptedButtons: Qt.RightButton; onTapped: editMenu.popup() }
                AppMenu {
                    id: editMenu
                    popupType: Popup.Window
                    AppMenuItem { text: panel.labels.undo; enabled: input.canUndo; onTriggered: input.undo() }
                    AppMenuItem { text: panel.labels.redo; enabled: input.canRedo; onTriggered: input.redo() }
                    MenuSeparator {}
                    AppMenuItem { text: panel.labels.cut; enabled: !!input.selectedText; onTriggered: input.cut() }
                    AppMenuItem { text: panel.labels.copy; enabled: !!input.selectedText; onTriggered: input.copy() }
                    AppMenuItem { text: panel.labels.paste; onTriggered: panel.pasteRequested() }
                    AppMenuItem { text: panel.labels.remove; enabled: !!input.selectedText; onTriggered: input.remove(input.selectionStart,input.selectionEnd) }
                    AppMenuItem { text: panel.labels.all; onTriggered: input.selectAll() }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 2
            component Tool: ToolButton {
                id: tool
                required property string key
                objectName: key
                text: panel.labels[key] || ""
                Accessible.name: panel.labels[key + "Tip"] || text
                Layout.minimumWidth: 32
                Layout.preferredWidth: Math.max(36, implicitWidth)
                Layout.preferredHeight: 34
                implicitHeight: 34
                hoverEnabled: true
                property string tipText: Accessible.name
                AppToolTip {
                    visible: tool.hovered && tool.tipText.length > 0
                    text: tool.tipText
                }
                palette.buttonText: panel.colors.text
                onClicked: {
                    if ((key === "model" || key === "preferences") && choices.opened
                            && choices.parent === (key === "model" ? modelTool : preferenceTool)) {
                        choices.close()
                        return
                    }
                    panel.action(key)
                }
                background: Rectangle {
                    radius: 9
                    color: tool.down ? panel.colors.accent_bg_pressed
                           : tool.hovered ? Qt.alpha(panel.colors.accent, 0.11) : "transparent"
                    border.width: tool.visualFocus ? 2 : 0
                    border.color: panel.colors.accent
                }
            }
            Tool { id: preferenceTool; key: "preferences" }
            Item { Layout.fillWidth: true }
            Tool { key: "test"; visible: panel.hasModel }
            Tool { key: "image"; visible: panel.vision }
            Tool { key: "recent"; visible: panel.vision }
            Tool { id: modelTool; key: "model" }
            Tool {
                key: panel.running ? "stop" : "send"; visible: panel.running || panel.hasModel
                text: panel.running ? "■" : panel.labels.send
                Accessible.name: panel.running ? panel.labels.stopTip : panel.labels.sendTip
                tipText: panel.running ? panel.labels.stopTip : panel.labels.sendTip + " · " + panel.used + " / " + panel.limit
                palette.buttonText: "#ffffff"
                font.pixelSize: 18
                font.bold: true
                contentItem: Text {
                    text: panel.running ? "■" : panel.labels.send
                    color: "#ffffff"
                    font.pixelSize: 18
                    font.bold: true
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
                background: Canvas {
                    id: ring
                    property real ratio: Math.min(1, panel.used / Math.max(1, panel.limit))
                    property color stroke: ratio < 0.6 ? panel.colors.success : ratio < 0.85 ? panel.labels.warning : panel.colors.danger
                    onRatioChanged: requestPaint()
                    onStrokeChanged: requestPaint()
                    onPaint: {
                        const ctx = getContext("2d")
                        ctx.clearRect(0,0,width,height)
                        const radius = Math.max(0,Math.min(width,height)/2-2)
                        ctx.lineWidth = 2
                        ctx.beginPath(); ctx.arc(width/2,height/2,radius,0,2*Math.PI); ctx.fillStyle = panel.colors.accent; ctx.fill()
                        ctx.beginPath(); ctx.arc(width/2,height/2,radius,0,2*Math.PI); ctx.strokeStyle = Qt.alpha("#ffffff", 0.35); ctx.stroke()
                        ctx.beginPath(); ctx.arc(width/2,height/2,radius,-Math.PI/2,2*Math.PI*ratio-Math.PI/2); ctx.strokeStyle = stroke; ctx.stroke()
                    }
                }
            }
        }
    }
}
