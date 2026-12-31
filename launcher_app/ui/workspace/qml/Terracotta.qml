import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: page
    required property var colors
    required property var labels
    property string statusText
    property string binaryPath
    property bool recovery
    property string nickname
    property string joinCode
    property string hallCode
    property string address
    property string stage
    readonly property bool active: stage.startsWith("host-") || stage.startsWith("guest-")
    property bool busy
    property bool joining
    property bool confirmHost
    property bool canRetry
    property bool hasLog
    property string connection: labels.idle
    property string portStatus: labels.port
    property string membersTitle: labels.members
    property var members: []
    property var instanceNames: [labels.noInstance]
    property int instanceIndex
    property int nodeIndex
    property int bookmarkIndex
    property var bookmarkRows: []
    property string bookmarkEdit
    readonly property var bookmark: bookmarkRows[bookmarkIndex-1]
    signal request(string action, string value)
    signal nodeChosen(int index)
    signal instanceChosen(int index)
    signal nameSaved(string name)
    radius: 14
    color: colors.panel_bg
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true

    component LabelText: Text {
        Layout.fillWidth: true
        color: page.colors.muted
        font.pixelSize: 14
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }
    component Heading: LabelText { color: page.colors.text; font.pixelSize: 17; font.bold: true }
    component Action: ActionButton { colors: page.colors; enabled: !page.busy }
    component Field: AppTextField {
        Layout.fillWidth: true
        color: page.colors.text
        placeholderTextColor: page.colors.muted
        selectByMouse: true
        background: Rectangle {
            radius: 7; color: page.colors.btn_bg
            border.color: parent.activeFocus ? page.colors.accent : page.colors.panel_border
        }
    }
    component Choices: AppComboBox {
        Layout.fillWidth: true
        palette.button: page.colors.btn_bg
        palette.buttonText: page.colors.text
        palette.window: page.colors.content_panel
        palette.text: page.colors.text
        palette.highlight: page.colors.accent
    }
    component Actions: Flow {
        Layout.fillWidth: true
        Layout.preferredHeight: implicitHeight
        spacing: 6
    }

    ScrollView {
        id: view
        anchors.fill: parent
        anchors.margins: 16
        contentWidth: availableWidth
        clip: true
        ColumnLayout {
            width: view.availableWidth
            spacing: 9
            Heading { text: labels.title; font.pixelSize: 21 }
            LabelText { text: labels.info }
            LabelText {
                text: labels.credit
                textFormat: Text.StyledText
                linkColor: page.colors.accent_bright
                onLinkActivated: Qt.openUrlExternally("https://github.com/burningtnt/Terracotta")
            }
            RowLayout {
                Layout.fillWidth: true
                LabelText { text: labels.nodes; Layout.fillWidth: false }
                Choices {
                    model: labels.nodeNames
                    currentIndex: page.nodeIndex
                    onActivated: index => { page.nodeIndex = index; page.nodeChosen(index) }
                }
            }
            LabelText { text: labels.nodeHint }
            Heading { text: labels.hall }
            RowLayout {
                Layout.fillWidth: true
                LabelText { text: labels.instance; Layout.fillWidth: false }
                Choices {
                    enabled: !page.active && !page.busy
                    model: page.instanceNames
                    currentIndex: page.instanceIndex
                    onActivated: index => { page.instanceIndex = index; page.instanceChosen(index) }
                }
            }
            LabelText { text: labels.instanceHint }
            LabelText { text: page.portStatus }
            RowLayout {
                Layout.fillWidth: true
                LabelText { text: labels.nickname; Layout.fillWidth: false }
                Field {
                    text: page.nickname
                    maximumLength: 64
                    readOnly: page.active || page.busy
                    placeholderText: labels.nicknameHint
                    onTextEdited: page.nickname = text
                    onEditingFinished: page.nameSaved(text)
                }
            }
            LabelText { text: page.connection; color: page.colors.text }
            Field {
                visible: page.recovery
                text: page.binaryPath
                placeholderText: labels.program
                onTextEdited: page.binaryPath = text
            }
            Actions {
                visible: page.recovery
                Action { text: labels.choose; onClicked: page.request("choose","") }
                Action { text: labels.download; onClicked: page.request("download","") }
            }
            Field {
                id: joinInput
                visible: page.joining && !page.active
                enabled: !page.busy
                text: page.joinCode
                placeholderText: labels.invitation
                onTextEdited: page.joinCode = text
                onAccepted: page.request("join","")
            }
            RowLayout {
                visible: page.active
                Layout.fillWidth: true
                Field { text: page.hallCode; readOnly: true; placeholderText: labels.code }
                Action {
                    enabled: page.hallCode.length > 0 && ["host-ok","guest-ok"].includes(page.stage)
                    text: labels.copyCode
                    onClicked: page.request("copy",page.hallCode)
                }
            }
            Actions {
                visible: !page.confirmHost
                Action { visible: !page.active && !page.joining; text: labels.host; primary: true; onClicked: page.request("host","") }
                Action { visible: !page.active && page.joining; text: labels.back; onClicked: page.joining = false }
                Action {
                    visible: !page.active
                    text: page.joining ? labels.confirmJoin : labels.join
                    onClicked: {
                        if (page.joining) page.request("join","")
                        else { page.joining = true; joinInput.forceActiveFocus() }
                    }
                }
                Action { visible: page.active; text: page.stage.startsWith("host-") ? labels.disband : labels.leave; onClicked: page.request("leave","") }
                Action { visible: page.canRetry; text: labels.retry; onClicked: page.request("retry","") }
            }
            LabelText { visible: page.confirmHost; text: labels.confirmHint + "\n" + labels.confirmHelp }
            Actions {
                visible: page.confirmHost
                Action { text: labels.proceed; onClicked: page.request("confirmHost","") }
                Action { text: labels.back; onClicked: page.confirmHost = false }
            }
            RowLayout {
                visible: page.address.length > 0
                Layout.fillWidth: true
                Field { readOnly: true; text: page.address }
                Action { text: labels.copyAddress; onClicked: page.request("copy",page.address) }
            }
            LabelText { visible: text.length > 0; text: page.statusText }
            Heading { text: labels.favorites }
            Choices {
                enabled: !page.busy
                model: [labels.selectBookmark].concat(page.bookmarkRows.map(b => b.label))
                currentIndex: page.bookmarkIndex
                onActivated: index => { page.bookmarkIndex = index; page.bookmarkEdit = "" }
            }
            Actions {
                Action { enabled: !page.busy && !page.active && !!page.bookmark; text: page.bookmark && page.bookmark.host ? labels.reopen : labels.joinFavorite; onClicked: page.request("bookmark","") }
                Action { enabled: !page.busy && (page.active ? page.hallCode.length > 0 : page.joining && page.joinCode.trim().length > 0); text: labels.save; onClicked: { page.bookmarkEdit = "save"; remark.text = ""; remark.forceActiveFocus() } }
                Action { enabled: !page.busy && !!page.bookmark; text: labels.rename; onClicked: { page.bookmarkEdit = "rename"; remark.text = page.bookmark.name; remark.forceActiveFocus() } }
                Action { enabled: !page.busy && !!page.bookmark; text: labels.remove; onClicked: { page.bookmarkEdit = ""; page.request("remove","") } }
            }
            RowLayout {
                visible: page.bookmarkEdit.length > 0
                Layout.fillWidth: true
                Field { id: remark; placeholderText: labels.remark; maximumLength: 80 }
                Action { text: labels.ok; enabled: !page.busy && remark.text.trim().length > 0; onClicked: { page.request(page.bookmarkEdit, remark.text); page.bookmarkEdit = "" } }
                Action { text: labels.back; onClicked: page.bookmarkEdit = "" }
            }
            LabelText { text: labels.bookmarkHint }
            Heading { text: page.membersTitle }
            Repeater {
                model: page.members
                LabelText { required property var modelData; text: modelData.name + "  ·  " + modelData.detail }
            }
            Action { enabled: page.hasLog; text: labels.log; onClicked: page.request("log","") }
        }
    }
}
