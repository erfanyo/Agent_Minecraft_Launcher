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
    palette.button: colors.btn_bg
    palette.buttonText: colors.text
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

    component SourceMenu: Menu {
        popupType: Popup.Window
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
        palette.window: button.colors.content_panel
        palette.windowText: button.colors.text
    }
    component PresetMenu: SourceMenu {
        id: variants
        required property bool slim
        title: slim ? button.labels.slim : button.labels.classic
        Instantiator {
            model: button.presets
            MenuItem {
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
        MenuItem { text: button.labels.png; onTriggered: picker.open() }
        SourceMenu {
            id: profiles
            title: button.labels.accounts
            Instantiator {
                model: button.accounts
                MenuItem {
                    required property var modelData
                    text: modelData.name
                    checked: modelData.current
                    onTriggered: button.accountChosen(modelData.uid)
                }
                onObjectAdded: (i, item) => profiles.insertItem(i, item)
                onObjectRemoved: (i, item) => profiles.removeItem(item)
            }
            MenuItem {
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
