import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Popup {
    id: popup
    required property var colors
    property var sections: []
    property string configureText: ""
    property string manageText: ""
    signal chosen(string group, string key)
    signal configure()
    signal manage()
    width: 330
    height: Math.min(400, column.implicitHeight + 20)
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
    background: Rectangle { color: popup.colors.bg1; border.color: popup.colors.panel_border; radius: 10 }
    contentItem: ScrollView {
        id: scroll
        clip: true
        contentWidth: availableWidth
        ColumnLayout {
            id: column
            width: scroll.availableWidth
            Repeater {
                model: popup.sections
                ColumnLayout {
                    id: group
                    required property var modelData
                    Layout.fillWidth: true
                    Label { text: group.modelData.label; color: popup.colors.muted; font.bold: true }
                    Repeater {
                        model: group.modelData.items
                        ItemDelegate {
                            required property var modelData
                            Layout.fillWidth: true
                            contentItem: Text {
                                text: parent.modelData.label
                                textFormat: Text.PlainText; wrapMode: Text.Wrap
                                color: popup.colors.text
                            }
                            background: Rectangle {
                                radius: 6
                                color: parent.modelData.key === group.modelData.current ? popup.colors.accent_bg : popup.colors.btn_bg
                            }
                            onClicked: popup.chosen(group.modelData.key, modelData.key)
                        }
                    }
                }
            }
            ActionButton { visible: !!popup.configureText; text: popup.configureText; colors: popup.colors; onClicked: popup.configure() }
            ActionButton {
                objectName: "manageModels"
                visible: !!popup.manageText; text: popup.manageText; colors: popup.colors
                Layout.fillWidth: true
                onClicked: popup.manage()
            }
        }
    }
}
