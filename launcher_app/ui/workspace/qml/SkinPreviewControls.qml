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
    property Item lookupAnchor: null
    signal playerChosen(string name)
    function askPlayer() {
        playerNameInput.clear()
        if (lookupAnchor) {
            const pt = lookupAnchor.mapToItem(panel, 0, 0)
            playerDialog.width = Math.min(300, Math.max(240, panel.width))
            const maxX = Math.max(0, panel.width - playerDialog.width)
            playerDialog.x = Math.max(0, Math.min(maxX, pt.x))
            playerDialog.y = pt.y - playerDialog.implicitHeight - 8
        }
        playerDialog.open()
    }
    Dialog {
        id: playerDialog
        objectName: "playerDialog"
        popupType: Popup.Item
        modal: false
        dim: false
        focus: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
        width: Math.min(300, Math.max(240, panel.width))
        title: panel.labels.lookup
        standardButtons: Dialog.Ok | Dialog.Cancel
        palette.window: panel.colors.content_panel
        palette.windowText: panel.colors.text
        background: Rectangle {
            radius: 10
            color: panel.colors.content_panel
            border.width: 1
            border.color: panel.colors.accent
        }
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
        implicitHeight: 34
        background: Rectangle {
            radius: 8
            color: parent.hovered && !parent.checked ? Qt.alpha(panel.colors.accent, 0.12) : "transparent"
            border.color: parent.visualFocus ? panel.colors.accent : "transparent"
            Behavior on color { ColorAnimation { duration: panel.colors.motion === false ? 0 : 120 } }
        }
        Keys.onReturnPressed: clicked()
        onClicked: poseChoice ? panel.poseChosen(key) : panel.viewChosen(key)
    }

    // Segmented button group with a sliding accent pill behind the checked choice.
    component PillGroup: Item {
        id: group
        default property alias choices: innerRow.data
        implicitWidth: innerRow.implicitWidth
        implicitHeight: innerRow.implicitHeight
        property Item activeItem: {
            var found = null
            for (var i = 0; i < innerRow.children.length; ++i) {
                var c = innerRow.children[i]
                if (c.checked === true)
                    found = c
            }
            return found
        }
        Rectangle {
            id: groupPill
            z: 0
            radius: 8
            height: innerRow.implicitHeight
            anchors.verticalCenter: parent.verticalCenter
            x: group.activeItem ? (innerRow.x + group.activeItem.x) : 0
            width: group.activeItem ? group.activeItem.width : 0
            color: panel.colors.accent_bg
            Behavior on x { NumberAnimation { duration: panel.colors.motion === false ? 0 : 190; easing.type: Easing.OutCubic } }
            Behavior on width { NumberAnimation { duration: panel.colors.motion === false ? 0 : 190; easing.type: Easing.OutCubic } }
        }
        Row {
            id: innerRow
            z: 1
            spacing: 0
            y: (group.height - height) / 2
        }
    }

    RowLayout {
        Layout.fillWidth: true
        PillGroup {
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
    PillGroup {
        Choice { key: "stand"; poseChoice: true }
        Choice { key: "walk"; poseChoice: true }
        Choice { key: "wave"; poseChoice: true }
    }
}
