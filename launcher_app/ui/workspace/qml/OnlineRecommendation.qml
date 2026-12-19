import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

Rectangle {
    id: page
    required property var colors
    required property var labels
    property string heading
    property string hint
    property bool resultMode
    property bool canGoBack
    property bool genuine
    property bool easyTier
    property string setupStatus
    property string generateLabel
    property string roomKey
    property string virtualIp
    signal answerRequested(bool value)
    signal backRequested()
    signal restartRequested()
    signal websiteRequested()
    signal tutorialRequested()
    signal generateRequested()
    signal configureRequested()

    radius: 14
    color: colors.panel_bg
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true

    component CopyField: AppTextField {
        Layout.fillWidth: true
        readOnly: true
        selectByMouse: true
        color: page.colors.text
        placeholderTextColor: page.colors.muted
        Accessible.name: placeholderText
        background: Rectangle {
            color: page.colors.btn_bg
            radius: 8
            border.color: parent.activeFocus ? page.colors.accent : page.colors.panel_border
        }
    }

    ScrollView {
        id: viewport
        anchors.fill: parent
        anchors.margins: 16
        contentWidth: availableWidth
        clip: true
        ColumnLayout {
            width: viewport.availableWidth
            spacing: 12
            Text {
                Layout.fillWidth: true
                text: page.heading
                font.pixelSize: 22
                font.weight: Font.DemiBold
                color: page.colors.text
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
            }
            Text {
                Layout.fillWidth: true
                text: page.hint
                font.pixelSize: 14
                color: page.colors.muted
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
            }
            RowLayout {
                visible: !page.resultMode
                ActionButton { colors: page.colors; text: page.labels.yes; primary: true; onClicked: page.answerRequested(true) }
                ActionButton { colors: page.colors; text: page.labels.no; onClicked: page.answerRequested(false) }
            }
            ActionButton {
                visible: !page.resultMode
                enabled: page.canGoBack
                colors: page.colors
                text: page.labels.back
                onClicked: page.backRequested()
            }
            Text {
                visible: page.resultMode && page.genuine
                Layout.fillWidth: true
                text: page.labels.genuine
                color: page.colors.danger
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
            }
            Flow {
                Layout.fillWidth: true
                Layout.preferredHeight: implicitHeight
                spacing: 6
                visible: page.resultMode
                ActionButton { colors: page.colors; text: page.labels.tutorial; primary: true; onClicked: page.tutorialRequested() }
                ActionButton { colors: page.colors; text: page.labels.website; onClicked: page.websiteRequested() }
            }
            ColumnLayout {
                Layout.fillWidth: true
                visible: page.resultMode && page.easyTier
                Text {
                    Layout.fillWidth: true
                    text: page.setupStatus
                    wrapMode: Text.Wrap
                    textFormat: Text.PlainText
                    color: page.colors.muted
                }
                ActionButton {
                    Layout.maximumWidth: viewport.availableWidth
                    visible: page.generateLabel.length > 0
                    text: page.generateLabel
                    colors: page.colors
                    onClicked: page.generateRequested()
                }
                ActionButton { colors: page.colors; text: page.labels.configure; onClicked: page.configureRequested() }
                CopyField { visible: text.length > 0; text: page.roomKey; placeholderText: page.labels.key }
                CopyField { visible: text.length > 0; text: page.virtualIp; placeholderText: page.labels.ip }
            }
            ActionButton { visible: page.resultMode; colors: page.colors; text: page.labels.restart; onClicked: page.restartRequested() }
        }
    }
}
