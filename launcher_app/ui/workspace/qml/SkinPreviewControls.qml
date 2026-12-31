import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: panel
    required property var colors
    required property var labels
    property string playerName: ""
    property int sourceIndex: 0
    property string viewMode: "model"
    property string pose: "stand"
    property bool modelPainting: false
    property bool outer: false
    signal playerChosen(string name)
    function askPlayer() {
        playerNameInput.clear()
        playerDialog.open()
    }
    Dialog {
        id: playerDialog
        objectName: "playerDialog"
        popupType: Popup.Window
        modal: true
        focus: true
        width: Math.max(260, panel.width)
        title: panel.labels.lookup
        standardButtons: Dialog.Ok | Dialog.Cancel
        palette.window: panel.colors.content_panel
        palette.windowText: panel.colors.text
        contentItem: AppTextField {
            id: playerNameInput
            objectName: "playerNameInput"
            placeholderText: panel.labels.javaName
            Accessible.name: placeholderText
            onAccepted: if (text.trim()) playerDialog.accept()
        }
        onOpened: playerNameInput.forceActiveFocus()
        onAccepted: {
            const name = playerNameInput.text.trim()
            if (name) panel.playerChosen(name)
        }
    }
    signal sourceChosen(int index)
    signal viewChosen(string key)
    signal poseChosen(string key)
    signal layerChosen(bool enabled)

    AppComboBox {
        id: source
        objectName: "source"
        Layout.fillWidth: true
        model: panel.playerName ? [panel.labels.mine, panel.playerName, panel.labels.compare] : [panel.labels.mine]
        currentIndex: panel.sourceIndex
        popup.popupType: Popup.Window
        palette.button: panel.colors.btn_bg
        palette.buttonText: panel.colors.text
        Accessible.name: currentText
        AppToolTip {
            visible: parent.hovered
            text: parent.currentText
        }
        onActivated: index => panel.sourceChosen(index)
    }

    component Choice: ToolButton {
        required property string key
        required property bool poseChoice
        objectName: key
        text: panel.labels[key]
        checked: key === (poseChoice ? panel.pose : panel.viewMode)
        Accessible.checkable: true
        Accessible.checked: checked
        palette.buttonText: panel.colors.text
        background: Rectangle {
            radius: 6
            color: parent.checked ? panel.colors.accent_bg : parent.hovered ? panel.colors.btn_bg : "transparent"
            border.color: parent.visualFocus ? panel.colors.accent : "transparent"
            Behavior on color { ColorAnimation { duration: panel.colors.motion ? 120 : 0 } }
        }
        Keys.onReturnPressed: clicked()
        onClicked: poseChoice ? panel.poseChosen(key) : panel.viewChosen(key)
    }

    RowLayout {
        Layout.fillWidth: true
        Row {
            visible: !panel.modelPainting
            Choice { key: "model"; poseChoice: false }
            Choice { key: "views"; poseChoice: false }
        }
        Item { Layout.fillWidth: true }
        SettingsPage.PreferenceSwitch {
            Layout.fillWidth: false
            colors: panel.colors
            text: panel.labels.outer
            checked: panel.outer
            palette.windowText: panel.colors.text
            onToggled: panel.layerChosen(checked)
        }
    }
    Row {
        Choice { key: "stand"; poseChoice: true }
        Choice { key: "walk"; poseChoice: true }
        Choice { key: "wave"; poseChoice: true }
    }
}
