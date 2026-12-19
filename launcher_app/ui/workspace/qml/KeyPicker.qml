import QtQuick
import QtQuick.Controls.Basic

AppComboBox {
    required property string selectedKey
    textRole: "label"
    valueRole: "key"
    currentIndex: Math.max(0, model.findIndex(item => item.key === selectedKey))
    popup.popupType: Popup.Window
}
