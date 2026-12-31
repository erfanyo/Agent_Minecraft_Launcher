import QtQuick
import QtQuick.Controls.Basic
import QtQml.Models

Menu {
    id: contextMenu
    required property var colors
    property var entries: []
    signal commandChosen(string key)

    objectName: "instanceContextMenu"
    popupType: Popup.Window

    function findCommand(rows, key) {
        for (const row of rows) {
            if (!row.separator && !row.children && row.key === key) return row
            if (row.children) {
                const found = findCommand(row.children, key)
                if (found) return found
            }
        }
        return null
    }
    function choose(key: string): bool {
        const entry = findCommand(entries, key)
        if (!entry || entry.enabled === false) return false
        commandChosen(key)
        return true
    }
    function openAt(x: real, y: real) {
        if (entries.length === 0) return
        contextMenu.x = x
        contextMenu.y = y
        open()
    }

    component CommandItem: MenuItem {
        required property var modelData
        property string commandKey: modelData.key || ""
        property string hint: modelData.hint || ""
        objectName: "instanceMenuItem"
        text: modelData.label || ""
        enabled: modelData.enabled !== false
        onTriggered: contextMenu.choose(commandKey)
        contentItem: Text {
            text: parent.text
            color: parent.enabled ? contextMenu.colors.text : contextMenu.colors.btn_disabled_text
            font.pixelSize: 14
            verticalAlignment: Text.AlignVCenter
            textFormat: Text.PlainText
            elide: Text.ElideRight
        }
        background: Rectangle {
            radius: 5
            color: parent.hovered ? Qt.alpha(contextMenu.colors.accent, 0.13) : "transparent"
        }
        AppToolTip {
            theme: contextMenu.colors
            visible: parent.hovered && parent.hint.length > 0
            text: parent.hint
        }
    }

    background: Rectangle {
        color: contextMenu.colors.content_panel
        border.color: contextMenu.colors.panel_border
        border.width: 1
        radius: 8
    }
    Instantiator {
        model: contextMenu.entries
        delegate: DelegateChooser {
            role: "kind"
            DelegateChoice {
                roleValue: "separator"
                MenuSeparator {
                    required property var modelData
                    objectName: "instanceMenuSeparator"
                }
            }
            DelegateChoice {
                roleValue: "submenu"
                Menu {
                    id: submenu
                    required property var modelData
                    property var entries: modelData.children || []
                    objectName: "instanceContextSubmenu"
                    title: modelData.label || ""
                    enabled: modelData.enabled !== false
                    popupType: Popup.Window
                    background: Rectangle {
                        color: contextMenu.colors.content_panel
                        border.color: contextMenu.colors.panel_border
                        border.width: 1
                        radius: 8
                    }
                    Instantiator {
                        model: submenu.entries
                        delegate: CommandItem {}
                        onObjectAdded: (index, item) => submenu.insertItem(index, item)
                        onObjectRemoved: (index, item) => submenu.removeItem(item)
                    }
                }
            }
            DelegateChoice { CommandItem {} }
        }
        onObjectAdded: (index, object) => {
            if (object.objectName === "instanceContextSubmenu")
                contextMenu.insertMenu(index, object)
            else
                contextMenu.insertItem(index, object)
        }
        onObjectRemoved: (index, object) => {
            if (object.objectName === "instanceContextSubmenu")
                contextMenu.removeMenu(object)
            else
                contextMenu.removeItem(object)
        }
    }
}
