import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

RowLayout {
    id: bar
    ResourceBackdrop { surface: bar; colors: bar.colors; visible: bar.showBackdrop }
    required property var colors
    property bool showBackdrop: true
    required property string hint
    required property string caption
    property alias query: input.text
    signal submitted()
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    AppTextField {
        id: input
        Layout.fillWidth: true; Layout.fillHeight: true
        placeholderText: bar.hint; Accessible.name: bar.hint
        selectByMouse: true; color: bar.colors.text; placeholderTextColor: bar.colors.muted
        background: Rectangle {
            radius: 8; color: bar.colors.bg1
            border.color: input.activeFocus ? bar.colors.accent : bar.colors.btn_border
        }
        onAccepted: bar.submitted()
    }
    ActionButton { colors: bar.colors; text: bar.caption; primary: true; onClicked: bar.submitted() }
}
