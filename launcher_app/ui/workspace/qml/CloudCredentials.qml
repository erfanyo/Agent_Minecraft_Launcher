import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: page
    required property var colors
    required property var labels
    required property var providers
    property int providerIndex: 0
    property string instructions
    property string statusText
    property alias secretText: secret.text
    readonly property bool secretMasked: secret.echoMode === TextInput.Password
    signal dismiss()
    signal providerSelected(int index)
    signal openOfficialSite()
    signal saveSecret(string secret)
    signal forgetCredential()
    color: colors.panel_bg
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    Keys.onEscapePressed: dismiss()
    focus: true

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 10
        AppComboBox {
            id: provider
            Layout.fillWidth: true
            model: page.providers
            currentIndex: page.providerIndex
            onActivated: index => page.providerSelected(index)
            palette.text: page.colors.text
            palette.buttonText: page.colors.text
            palette.window: page.colors.content_panel
            palette.windowText: page.colors.text
            palette.base: page.colors.bg1
            palette.button: page.colors.bg1
            contentItem: Text {
                leftPadding: 10
                rightPadding: provider.indicator.width + 10
                text: provider.displayText
                color: page.colors.text
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideRight
                textFormat: Text.PlainText
            }
            background: Rectangle {
                color: page.colors.bg1
                border.color: provider.activeFocus ? page.colors.accent : page.colors.panel_border
                radius: 6
            }
        }
        Label {
            Layout.fillWidth: true
            text: page.instructions
            color: page.colors.text
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
        }
        ActionButton {
            colors: page.colors
            text: page.labels.open
            alignStart: true
            onClicked: page.openOfficialSite()
        }
        AppTextField {
            id: secret
            objectName: "cloudCredentialInput"
            Layout.fillWidth: true
            echoMode: TextInput.Password
            passwordCharacter: "•"
            maximumLength: 16384
            placeholderText: page.labels.secretPlaceholder
            placeholderTextColor: page.colors.muted
            color: page.colors.text
            selectionColor: page.colors.accent
            selectedTextColor: page.colors.text
            selectByMouse: true
            onAccepted: page.saveSecret(text)
            background: Rectangle {
                color: page.colors.bg1
                border.color: secret.activeFocus ? page.colors.accent : page.colors.panel_border
                radius: 6
            }
        }
        Label {
            Layout.fillWidth: true
            text: page.statusText
            color: page.colors.muted
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
        }
        Item { Layout.fillHeight: true }
        RowLayout {
            Layout.fillWidth: true
            spacing: 6
            ActionButton {
                colors: page.colors
                text: page.labels.clear
                onClicked: page.forgetCredential()
            }
            Item { Layout.fillWidth: true }
            ActionButton { colors: page.colors; text: page.labels.cancel; onClicked: page.dismiss() }
            ActionButton {
                colors: page.colors
                text: page.labels.save
                primary: true
                onClicked: page.saveSecret(secret.text)
            }
        }
    }
}
