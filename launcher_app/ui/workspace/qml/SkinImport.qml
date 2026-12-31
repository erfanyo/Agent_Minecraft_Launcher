import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import QtQml.Models

Button {
    id: button
    required property var colors
    required property var labels
    required property var presets
    required property url defaultExport
    SkinFileDialogs {
        objectName: "skinFileDialogs"
        labels: button.labels
        defaultExport: button.defaultExport
    }
    property var accounts: []
    signal opening()
    signal accountChosen(string uid)
    signal presetChosen(string name, bool slim)
    signal fileChosen(url path)
    text: labels.open + " ▾"
    Accessible.name: labels.open
    implicitHeight: 34
    leftPadding: 12
    rightPadding: 12
    palette.buttonText: colors.text
    contentItem: Text {
        text: button.text
        font.pixelSize: 13
        color: button.enabled ? colors.text : colors.muted
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    background: Rectangle {
        radius: 8
        color: button.down ? Qt.alpha(colors.accent, 0.22)
              : button.hovered ? Qt.alpha(colors.accent, 0.14) : Qt.alpha(colors.btn_bg, 0.92)
        border.width: 1
        border.color: Qt.alpha(colors.btn_border, 0.75)
        Behavior on color { ColorAnimation { duration: colors.motion === false ? 0 : 120 } }
    }
    onClicked: {
        if (sources.opened) {
            sources.close()
            return
        }
        opening()
        sources.open()
    }
    Keys.onReturnPressed: clicked()

    FileDialog {
        id: picker
        title: button.labels.png
        nameFilters: ["PNG (*.png)"]
        onAccepted: button.fileChosen(selectedFile)
    }

    component SourceMenu: AppMenu {
        popupType: Popup.Window
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
    }
    component PresetMenu: SourceMenu {
        id: variants
        required property bool slim
        title: slim ? button.labels.slim : button.labels.classic
        Instantiator {
            model: button.presets
            AppMenuItem {
                required property string modelData
                text: modelData
                onTriggered: button.presetChosen(modelData, variants.slim)
            }
            onObjectAdded: (i, item) => variants.insertItem(i, item)
            onObjectRemoved: (i, item) => variants.removeItem(item)
        }
    }
    SourceMenu {
        id: sources
        y: button.height
        AppMenuItem { text: button.labels.png; onTriggered: picker.open() }
        SourceMenu {
            id: profiles
            title: button.labels.accounts
            Instantiator {
                model: button.accounts
                AppMenuItem {
                    required property var modelData
                    text: modelData.name
                    checked: modelData.current
                    onTriggered: button.accountChosen(modelData.uid)
                }
                onObjectAdded: (i, item) => profiles.insertItem(i, item)
                onObjectRemoved: (i, item) => profiles.removeItem(item)
            }
            AppMenuItem {
                text: button.labels.empty
                visible: !button.accounts.length
                height: visible ? implicitHeight : 0
                enabled: false
            }
        }
        SourceMenu {
            title: button.labels.presets
            PresetMenu { slim: false }
            PresetMenu { slim: true }
        }
    }
}
