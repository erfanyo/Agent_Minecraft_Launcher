import QtQuick
import QtQuick.Controls.Basic

ActionButton {
    id: favorite
    required property string hint
    required property string versionLabel
    signal favoriteVersion()
    leftPadding: 2; rightPadding: 2
    Accessible.name: hint
    tipText: hint
    TapHandler {
        acceptedButtons: Qt.RightButton
        onTapped: menu.open()
    }
    Keys.onMenuPressed: menu.open()
    AppMenu {
        id: menu
        popupType: Popup.Window
        AppMenuItem { text: favorite.versionLabel; onTriggered: favorite.favoriteVersion() }
    }
}
