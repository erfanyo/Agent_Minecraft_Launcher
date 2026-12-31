import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: card
    required property var colors
    required property var labels
    property string playerName
    property string status
    property string avatar
    property bool server: false
    property bool online: false
    property bool offlineAllowed: false
    property string offlineHint
    property bool offlineEditorVisible: false
    property string offlineEditorMode: ""
    property string offlineEditorText: ""
    property string offlineEditorError: ""
    property var options: []
    property double lastAccountMenuToggle: 0
    signal action(string key, string value)
    signal populate(bool microsoft)
    property bool embedded: false
    ResourceBackdrop { surface: card; colors: card.colors; visible: !card.embedded }
    color: embedded ? colors.wallpaper_panel : "transparent"; radius: 12; border.color: colors.panel_border
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 10; spacing: 3
        Item { Layout.fillHeight: true }
        Image { Layout.alignment: Qt.AlignHCenter; Layout.preferredWidth: Math.max(28,Math.min(64,card.height-115)); Layout.preferredHeight: Layout.preferredWidth; source: card.avatar; fillMode: Image.PreserveAspectFit; smooth: false }
        Label { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: card.playerName; textFormat: Text.PlainText; elide: Text.ElideRight; color: card.colors.text; font.bold: true; font.pixelSize: 17 }
        Label { visible: !card.server; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: card.status; color: card.colors.muted; wrapMode: Text.Wrap }
        Item { Layout.fillHeight: true }
        RowLayout {
            Layout.fillWidth: true; visible: !card.server
            Repeater {
                model: [true,false]
                Rectangle {
                    id: option
                    required property bool modelData
                    Layout.fillWidth: true; implicitHeight: 38
                    enabled: modelData || card.offlineAllowed
                    HoverHandler { id: hover; enabled: !option.modelData }
                    AppToolTip {
                        visible: !option.modelData && hover.hovered
                        text: card.offlineHint
                    }
                    radius: 9; color: card.colors.btn_bg
                    border.color: modelData === card.online ? card.colors.accent : card.colors.panel_border
                    ActionButton { anchors.fill: parent; anchors.rightMargin: 36; colors: card.colors; text: option.modelData ? card.labels.online : card.labels.offline; onClicked: card.action(option.modelData ? "online" : "offline","") }
                    ToolButton {
                        id: optionMenuButton
                        objectName: "accountMenuButton"
                        anchors.right: parent.right; height: parent.height; width: 36
                        hoverEnabled: true
                        text: "▾"
                        Accessible.name: (option.modelData ? card.labels.online : card.labels.offline) + " ▾"
                        contentItem: Text {
                            text: optionMenuButton.text
                            color: card.colors.text
                            font.pixelSize: 14
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }
                        background: Rectangle {
                            radius: 9
                            color: optionMenuButton.down || optionMenuButton.hovered
                                ? Qt.alpha(card.colors.accent, 0.14) : "transparent"
                        }
                        Keys.onReturnPressed: card.toggleAccountMenu(optionMenuButton, option.modelData)
                        Keys.onEnterPressed: card.toggleAccountMenu(optionMenuButton, option.modelData)
                        TapHandler {
                            onTapped: card.toggleAccountMenu(optionMenuButton, option.modelData)
                        }
                    }
                }
            }
        }
    }
    Rectangle {
        id: accountEditorOverlay
        objectName: "accountEditorOverlay"
        visible: card.offlineEditorVisible
        z: 100
        anchors.top: parent.bottom
        anchors.topMargin: 6
        anchors.left: parent.left
        anchors.right: parent.right
        implicitHeight: editorColumn.implicitHeight + 20
        height: implicitHeight
        radius: 10
        color: card.colors.content_panel
        border.width: 1
        border.color: card.colors.panel_border
        ColumnLayout {
            id: editorColumn
            anchors.fill: parent
            anchors.margins: 10
            spacing: 4
            Label {
                Layout.fillWidth: true
                text: card.offlineEditorMode === "remove"
                    ? card.labels.offlineRemoveTitle
                    : card.offlineEditorMode === "removeOnline"
                        ? card.labels.onlineRemoveTitle
                        : card.offlineEditorMode === "rename"
                            ? card.labels.offlineRenameTitle : card.labels.offlineAddTitle
                color: card.colors.text
                font.bold: true
            }
            Label {
                Layout.fillWidth: true
                visible: card.offlineEditorMode === "remove"
                    || card.offlineEditorMode === "removeOnline"
                text: card.offlineEditorMode === "removeOnline"
                    ? card.labels.onlineRemovePrompt : card.labels.offlineRemovePrompt
                color: card.colors.muted
                wrapMode: Text.Wrap
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                AppTextField {
                    id: offlineInput
                    Layout.fillWidth: true
                    visible: card.offlineEditorMode !== "remove"
                        && card.offlineEditorMode !== "removeOnline"
                    text: card.offlineEditorText
                    placeholderText: card.labels.offlinePrompt
                    onTextEdited: card.offlineEditorText = text
                    onAccepted: card.confirmOfflineEditor()
                }
                ActionButton {
                    colors: card.colors
                    text: card.offlineEditorMode === "remove"
                        ? card.labels.offlineRemoveConfirm
                        : card.offlineEditorMode === "removeOnline"
                            ? card.labels.onlineRemoveConfirm : card.labels.offlineConfirm
                    onClicked: card.confirmOfflineEditor()
                }
                ActionButton {
                    colors: card.colors
                    text: card.labels.offlineCancel
                    onClicked: card.cancelOfflineEditor()
                }
            }
            Label {
                Layout.fillWidth: true
                visible: card.offlineEditorError.length > 0
                text: card.offlineEditorError
                color: card.colors.danger
                wrapMode: Text.Wrap
            }
        }
    }
    Menu {
        id: menu
        objectName: "accountMenu"
        popupType: Popup.Window
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
        onClosed: card.lastAccountMenuToggle = Date.now()
        implicitWidth: 236
        topPadding: 6; bottomPadding: 6; leftPadding: 6; rightPadding: 6
        background: Rectangle {
            color: card.colors.content_panel
            border.color: card.colors.panel_border
            border.width: 1
            radius: 9
        }
        Repeater {
            model: card.options
            MenuItem {
                id: optionItem
                required property var modelData
                objectName: "accountMenuItem"
                text: modelData.label; enabled: modelData.enabled; checkable: modelData.account
                checked: modelData.current
                implicitHeight: 34
                leftPadding: modelData.account ? 28 : 12
                rightPadding: 12
                contentItem: Text {
                    text: optionItem.text
                    color: optionItem.enabled ? card.colors.text : card.colors.btn_disabled_text
                    font.pixelSize: 14
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                    textFormat: Text.PlainText
                }
                indicator: Label {
                    x: 10
                    anchors.verticalCenter: parent.verticalCenter
                    visible: optionItem.checkable
                    text: optionItem.checked ? "✓" : ""
                    color: card.colors.accent
                    font.bold: true
                }
                background: Rectangle {
                    radius: 6
                    color: optionItem.highlighted || optionItem.hovered
                        ? Qt.alpha(card.colors.accent, 0.14) : "transparent"
                }
                onTriggered: {
                    if (modelData.key === "addOffline") {
                        card.beginOfflineEditor("add", "")
                    } else if (modelData.key === "rename") {
                        card.beginOfflineEditor("rename", card.playerName)
                    } else if (modelData.key === "removeOffline") {
                        card.beginOfflineEditor("remove", "")
                    } else if (modelData.key === "removeOnline") {
                        card.beginOfflineEditor("removeOnline", "")
                    } else {
                        card.action(modelData.key, modelData.value)
                    }
                }
            }
        }
    }
    function beginOfflineEditor(mode, initial) {
        card.offlineEditorMode = mode
        card.offlineEditorText = initial || ""
        card.offlineEditorError = ""
        card.offlineEditorVisible = true
        if (mode !== "remove" && mode !== "removeOnline") {
            offlineInput.forceActiveFocus()
            offlineInput.selectAll()
        }
    }
    function toggleAccountMenu(button, online) {
        const now = Date.now()
        if (now - card.lastAccountMenuToggle < 100) return
        card.lastAccountMenuToggle = now
        if (menu.opened) {
            menu.close()
            return
        }
        card.populate(online)
        menu.parent = button
        menu.x = 0
        menu.y = button.height
        menu.open()
    }
    function confirmOfflineEditor() {
        if (card.offlineEditorMode === "remove") {
            card.action("removeOffline", "")
        } else if (card.offlineEditorMode === "removeOnline") {
            card.action("removeOnline", "")
        } else {
            card.action(card.offlineEditorMode === "rename" ? "rename" : "addOffline",
                        card.offlineEditorText.trim())
        }
    }
    function cancelOfflineEditor() {
        card.offlineEditorVisible = false
        card.offlineEditorMode = ""
        card.offlineEditorText = ""
        card.offlineEditorError = ""
    }
    ToolButton {
        id: shirt; objectName: "skinButton"; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 5
        visible: !card.server; width: 32; height: 32
        icon.source: card.labels.shirt; icon.color: card.colors.text; Accessible.name: card.labels.skin
        AppToolTip {
            visible: parent.hovered
            text: card.labels.skin
        }
        onClicked: card.action("skin","")
    }
}
