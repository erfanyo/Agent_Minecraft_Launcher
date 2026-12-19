import QtQuick
import QtQuick.Controls.Basic

ActionButton {
    id: favorite
    required property string hint
    required property string versionLabel
    signal favoriteVersion()
    leftPadding: 2; rightPadding: 2
    Accessible.name: hint
    ToolTip.visible: hovered
    ToolTip.text: hint
    TapHandler {
        acceptedButtons: Qt.RightButton
        onTapped: menu.open()
    }
    Keys.onMenuPressed: menu.open()
    Menu {
        id: menu
        popupType: Popup.Window
        MenuItem { text: favorite.versionLabel; onTriggered: favorite.favoriteVersion() }
    }
}
