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
    Menu {
        id: menu
        popupType: Popup.Window
        MenuItem { text: bar.labels.remove; onTriggered: bar.manage("remove","") }
        Menu {
            id: removeVersionMenu
            title: bar.labels.removeVersion
            Instantiator {
                model: bar.versions
                MenuItem { required property string modelData; text: modelData; onTriggered: bar.manage("version",modelData) }
                onObjectAdded: (index, item) => removeVersionMenu.insertItem(index,item)
                onObjectRemoved: (index, item) => removeVersionMenu.removeItem(item)
            }
        }
        Menu {
            id: copyMenu
            title: bar.labels.copy
            Instantiator {
                model: bar.destinations
                MenuItem { required property string modelData; text: modelData; onTriggered: bar.manage("copy",modelData) }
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
        RowLayout {
            AppTextField { id: name; placeholderText: bar.labels.name; onAccepted: { bar.addFolder(text); prompt.close() } }
            ActionButton { colors: bar.colors; text: bar.labels.add; onClicked: { bar.addFolder(name.text); prompt.close() } }
        }
    }
}
