import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

Rectangle {
    id: page
    required property var colors
    required property var labels
    property string roomName
    property string roomSecret
    property string virtualIp
    property string corePath
    property string statusText
    property string ipStatus
    property string peerStatus
    property bool ipValid
    property bool busy
    property bool refreshing
    property bool recovery
    property var devices: []
    signal actionRequested(string action)
    signal copyRequested(string value)
    radius: 14
    color: colors.panel_bg
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true

    component BodyText: Text {
        Layout.fillWidth: true
        font.pixelSize: 14
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
        color: page.colors.muted
    }
    component ControlButton: ActionButton {
        colors: page.colors
        enabled: !page.busy
    }
    component CopyButton: ActionButton {
        property string value
        property string caption: page.labels.copy
        colors: page.colors
        enabled: value.length > 0
        text: feedback.running ? page.labels.copied : caption
        onClicked: { page.copyRequested(value); feedback.restart() }
        Timer { id: feedback; interval: 1000 }
    }
    component RoomField: RowLayout {
        required property string label
        required property string value
        property bool canCopy: true
        Layout.fillWidth: true
        BodyText { text: label; Layout.fillWidth: false }
        AppTextField {
            Layout.fillWidth: true
            Layout.minimumWidth: 20
            text: value
            readOnly: true
            selectByMouse: true
            Accessible.name: label
            placeholderText: page.labels.empty
            color: page.colors.text
            placeholderTextColor: page.colors.muted
            background: Rectangle {
                color: page.colors.btn_bg; radius: 7
                border.color: parent.activeFocus ? page.colors.accent : page.colors.panel_border
            }
        }
        CopyButton { value: parent.canCopy ? parent.value : "" }
    }

    ScrollView {
        id: viewport
        anchors.fill: parent
        anchors.margins: 16
        contentWidth: availableWidth
        clip: true
        ColumnLayout {
            width: viewport.availableWidth
            spacing: 10
            BodyText { text: page.labels.title; font.pixelSize: 21; font.bold: true; color: page.colors.text }
            BodyText { text: page.labels.info }
            BodyText { text: page.labels.compatibility }
            BodyText { text: page.statusText; color: page.colors.text }
            BodyText { visible: page.recovery; text: page.corePath || page.labels.path }
            Flow {
                visible: page.recovery
                Layout.fillWidth: true
                Layout.preferredHeight: implicitHeight
                spacing: 6
                ControlButton { text: page.labels.choose; onClicked: page.actionRequested("choose") }
                ControlButton { text: page.labels.download; onClicked: page.actionRequested("download") }
            }
            Flow {
                Layout.fillWidth: true
                Layout.preferredHeight: implicitHeight
                spacing: 6
                ControlButton { primary: true; text: page.labels.start; onClicked: page.actionRequested("start") }
                ControlButton { text: page.labels.stop; onClicked: page.actionRequested("stop") }
            }
            RoomField { label: page.labels.room; value: page.roomName }
            RoomField { label: page.labels.secret; value: page.roomSecret }
            RoomField { label: page.labels.ip; value: page.virtualIp; canCopy: page.ipValid }
            CopyButton {
                caption: page.labels.share
                value: page.roomName && page.roomSecret ? "房间名：" + page.roomName + "\n密钥：" + page.roomSecret : ""
                ToolTip.visible: hovered
                ToolTip.text: page.labels.shareHint
            }
            BodyText { text: page.ipStatus }
            RowLayout {
                Layout.fillWidth: true
                BodyText { text: page.labels.devices; font.pixelSize: 17; font.bold: true; color: page.colors.text }
                ActionButton { colors: page.colors; enabled: !page.refreshing; text: page.labels.refresh; onClicked: page.actionRequested("refresh") }
            }
            BodyText { text: page.labels.deviceHint }
            Repeater {
                model: page.devices.length ? [page.labels.columns].concat(page.devices) : []
                delegate: RowLayout {
                    id: device
                    required property var modelData
                    Layout.fillWidth: true
                    Repeater {
                        model: device.modelData
                        BodyText {
                            required property string modelData
                            text: modelData
                            Layout.preferredWidth: 1
                            color: page.colors.text
                        }
                    }
                }
            }
            BodyText { text: page.peerStatus }
        }
    }
}
