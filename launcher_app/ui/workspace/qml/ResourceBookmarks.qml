import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

RowLayout {
    id: bar
    ResourceBackdrop { surface: bar; colors: bar.colors }
    required property var colors
    required property var labels
    required property var types
    property var folders: []
    property alias folderIndex: folder.currentIndex
    property alias typeIndex: kind.currentIndex
    signal chooseFolder()
    signal addFolder(string name)
    signal deleteFolder()
    signal manage(string operation, string value)
    property var versions: []
    property var destinations: []
    function openActions(saved, others) {
        versions = saved
        destinations = others
        menu.popup()
    }
    AppMenu {
        id: menu
        popupType: Popup.Window
        AppMenuItem { text: bar.labels.remove; onTriggered: bar.manage("remove","") }
        AppMenu {
            id: removeVersionMenu
            title: bar.labels.removeVersion
            Instantiator {
                model: bar.versions
                AppMenuItem { required property string modelData; text: modelData; onTriggered: bar.manage("version",modelData) }
                onObjectAdded: (index, item) => removeVersionMenu.insertItem(index,item)
                onObjectRemoved: (index, item) => removeVersionMenu.removeItem(item)
            }
        }
        AppMenu {
            id: copyMenu
            title: bar.labels.copy
            Instantiator {
                model: bar.destinations
                AppMenuItem { required property string modelData; text: modelData; onTriggered: bar.manage("copy",modelData) }
                onObjectAdded: (index, item) => copyMenu.insertItem(index,item)
                onObjectRemoved: (index, item) => copyMenu.removeItem(item)
            }
        }
    }
    Label { text: bar.labels.folder; color: bar.colors.text }
    AppComboBox { id: folder; Layout.fillWidth: true; model: bar.folders; onActivated: bar.chooseFolder() }
    AppComboBox { id: kind; model: bar.types }
    ActionButton { colors: bar.colors; text: bar.labels.add; onClicked: { name.text = ""; prompt.open(); name.forceActiveFocus() } }
    ActionButton { colors: bar.colors; text: bar.labels.deleteFolder; onClicked: bar.deleteFolder() }
    Popup {
        id: prompt
        popupType: Popup.Window
        focus: true
        palette.window: bar.colors.content_panel
        palette.windowText: bar.colors.text
        palette.text: bar.colors.text
        palette.buttonText: bar.colors.text
        palette.button: bar.colors.btn_bg
        palette.base: bar.colors.bg1
        palette.highlight: bar.colors.accent
        palette.highlightedText: "#ffffff"
        palette.dark: bar.colors.muted
        background: Rectangle {
            color: bar.colors.content_panel
            border.color: bar.colors.panel_border
            border.width: 1
            radius: 9
        }
        RowLayout {
            AppTextField { id: name; placeholderText: bar.labels.name; onAccepted: { bar.addFolder(text); prompt.close() } }
            ActionButton { colors: bar.colors; text: bar.labels.add; onClicked: { bar.addFolder(name.text); prompt.close() } }
        }
    }
}
