import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

RowLayout {
    id: page
    required property var colors
    required property string hint
    required property string sendLabel
    property bool running: false
    property alias command: input.text
    signal send()
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    AppTextField {
        id: input; Layout.fillWidth: true; placeholderText: page.hint
        color: page.colors.text; placeholderTextColor: page.colors.muted
        background: Rectangle { color: page.colors.bg1; radius: 6; border.color: input.activeFocus ? page.colors.accent : page.colors.btn_border }
        enabled: page.running; onAccepted: page.send()
    }
    ActionButton { colors: page.colors; text: page.sendLabel; enabled: page.running && input.text.trim().length > 0; onClicked: page.send() }
}
