import QtQuick
import QtQuick.Controls.Basic

AppComboBox {
    id: picker
    ResourceBackdrop { surface: picker; colors: picker.colors; visible: picker.showBackdrop }
    required property var colors
    property bool showBackdrop: true
    property var choices: []
    model: choices
    textRole: "label"
    palette.text: colors.text
    palette.buttonText: colors.text
    palette.button: colors.bg1
    palette.base: colors.bg1
    palette.window: colors.content_panel
    palette.windowText: colors.text
    popup.objectName: "filePopup"
    popup.popupType: Popup.Window
    popup.height: Math.min(8, count) * 30 + popup.topPadding + popup.bottomPadding
    delegate: ItemDelegate {
        required property int index
        required property var modelData
        width: picker.width; height: 30
        highlighted: picker.highlightedIndex === index
        text: modelData.label
        AppToolTip {
            theme: picker.colors
            visible: parent.hovered && !!parent.modelData.tip
            text: parent.modelData.tip
        }
    }
}
