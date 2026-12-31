import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: page
    required property var colors
    required property var labels
    required property string directory
    required property string filename
    property alias directoryText: directoryField.text
    property alias filenameText: filenameField.text
    property string errorText
    signal dismiss()
    signal browse()
    signal confirm()
    color: colors.panel_bg
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    Keys.onEscapePressed: dismiss()
    focus: true

    component PathField: AppTextField {
        color: page.colors.text
        placeholderTextColor: page.colors.muted
        selectionColor: page.colors.accent
        selectedTextColor: page.colors.text
        selectByMouse: true
        onAccepted: page.confirm()
        background: Rectangle {
            color: page.colors.bg1
            border.color: parent.activeFocus ? page.colors.accent : page.colors.panel_border
            radius: 6
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 10
        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Label { text: page.labels.directory; color: page.colors.text }
            PathField {
                id: directoryField
                Layout.fillWidth: true
                text: page.directory
                Component.onCompleted: cursorPosition = 0
                hoverEnabled: true
                AppToolTip {
                    visible: parent.hovered && parent.text.length > 0
                    text: parent.text
                }
            }
            ActionButton { colors: page.colors; text: page.labels.browse; onClicked: page.browse() }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Label { text: page.labels.filename; color: page.colors.text }
            PathField {
                id: filenameField
                Layout.fillWidth: true
                text: page.filename
                placeholderText: page.labels.placeholder
            }
        }
        Label {
            Layout.fillWidth: true
            visible: text.length > 0
            text: page.errorText
            color: page.colors.text
            font.bold: true
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
        }
        Item { Layout.fillHeight: true }
        RowLayout {
            Layout.fillWidth: true
            Item { Layout.fillWidth: true }
            ActionButton { colors: page.colors; text: page.labels.cancel; onClicked: page.dismiss() }
            ActionButton {
                colors: page.colors
                text: page.labels.confirm
                primary: true
                onClicked: page.confirm()
            }
        }
    }
}
