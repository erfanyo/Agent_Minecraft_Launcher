import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: page
    required property var colors
    required property var groups
    required property var labels
    required property bool writable
    required property string status
    property bool confirmPending: false
    property string confirmText: ""
    signal edited(string key, string value)
    signal save()
    signal cancel()
    signal confirmSave()
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    Rectangle { anchors.fill: parent; color: page.colors.panel_bg; radius: 12 }
    SettingsPage {
        id: form
        anchors { top: parent.top; left: parent.left; right: parent.right; bottom: footer.top; bottomMargin: 8 }
        colors: page.colors
        background: null
        Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: page.labels.hint }
        Repeater {
            model: page.groups
            delegate: ColumnLayout {
                id: section
                required property var modelData
                Layout.fillWidth: true
                Label { text: section.modelData.title; font.bold: true; font.pixelSize: 17 }
                Repeater {
                    model: section.modelData.fields
                    delegate: ColumnLayout {
                        id: row
                        required property var modelData
                        Layout.fillWidth: true
                        Label { text: row.modelData.label; textFormat: Text.PlainText }
                        Loader {
                            Layout.fillWidth: true
                            enabled: page.writable
                            sourceComponent: row.modelData.options.length ? choice : field
                        }
                        Component {
                            id: choice
                            AppComboBox {
                                model: row.modelData.options
                                textRole: "label"
                                currentIndex: row.modelData.index
                                onActivated: index => page.edited(row.modelData.key, model[index].value)
                            }
                        }
                        Component {
                            id: field
                            AppTextField {
                                text: row.modelData.value
                                selectByMouse: true
                                echoMode: row.modelData.secret ? TextInput.Password : TextInput.Normal
                                validator: row.modelData.integer ? numberValidator : null
                                IntValidator { id: numberValidator }
                                onTextEdited: page.edited(row.modelData.key, text)
                            }
                        }
                        Label {
                            Layout.fillWidth: true; visible: text.length > 0
                            text: row.modelData.hint; wrapMode: Text.Wrap; color: page.colors.muted
                        }
                    }
                }
            }
        }
    }
    ColumnLayout {
        id: footer
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 16 }
        height: implicitHeight
        spacing: 8
        Label { Layout.fillWidth: true; text: page.status; wrapMode: Text.Wrap; textFormat: Text.PlainText; color: page.colors.text }
        InlineConfirm {
            objectName: "propertiesDangerConfirm"
            visible: page.confirmPending
            colors: page.colors
            prompt: page.confirmText
            confirmText: page.labels.confirmSave
            cancelText: page.labels.cancel
            confirmObjectName: "propertiesDangerConfirmYes"
            cancelObjectName: "propertiesDangerConfirmCancel"
            onConfirmed: {
                page.confirmPending = false
                page.confirmSave()
            }
            onCancelled: page.confirmPending = false
        }
        RowLayout {
            ActionButton { colors: page.colors; primary: true; enabled: page.writable; text: page.labels.save; onClicked: page.save() }
            ActionButton { colors: page.colors; text: page.labels.cancel; onClicked: page.cancel() }
        }
    }
}
