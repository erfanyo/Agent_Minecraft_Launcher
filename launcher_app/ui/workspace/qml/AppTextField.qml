import QtQuick
import QtQuick.Controls.Basic

// Shared rounded input field matching AppComboBox's compact surface.
TextField {
    id: control
    readonly property bool arrowTarget: true
    function stepArrow(key: int): bool {
        if (key === Qt.Key_Left) {
            if (control.selectedText.length > 0) {
                control.cursorPosition = Math.min(control.selectionStart, control.selectionEnd)
                return true
            }
            if (control.cursorPosition > 0) { control.cursorPosition -= 1; return true }
        } else if (key === Qt.Key_Right) {
            if (control.selectedText.length > 0) {
                control.cursorPosition = Math.max(control.selectionStart, control.selectionEnd)
                return true
            }
            if (control.cursorPosition < control.text.length) { control.cursorPosition += 1; return true }
        }
        return false
    }
    implicitHeight: 34
    leftPadding: 12
    rightPadding: 12
    topPadding: 0
    bottomPadding: 0
    verticalAlignment: TextInput.AlignVCenter
    color: palette.text
    placeholderTextColor: Qt.alpha(palette.text, 0.5)
    selectionColor: palette.highlight
    selectedTextColor: palette.highlightedText

    background: Rectangle {
        implicitHeight: 34
        radius: 10
        color: Qt.alpha(control.palette.base, 0.72)
        border.width: control.activeFocus ? 1 : 0
        border.color: control.palette.highlight
        opacity: control.enabled ? 1 : 0.6
    }
}
