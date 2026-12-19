import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
SettingsPage {
    id: page
    required property var labels
    property string title
    property var scripts: []
    property var errors: []
    property int selected: -1
    property bool errorsOpen
    property string summary
    property string hint
    property string sourceText
    property int mark: -1
    signal refresh()
    signal openFolder()
    signal choose(int index)
    signal showError(int index)
    Label { text: page.title }
    Flow {
        Layout.fillWidth: true; Layout.preferredHeight: implicitHeight
        ActionButton { colors: page.colors; text: labels.errors; selected: page.errorsOpen; onClicked: page.errorsOpen = !page.errorsOpen }
        ActionButton { colors: page.colors; text: labels.refresh; onClicked: page.refresh() }
        ActionButton { colors: page.colors; text: labels.open; onClicked: page.openFolder() }
    }
    Label { visible: page.errorsOpen; text: page.summary; wrapMode: Text.Wrap; Layout.fillWidth: true }
    AppComboBox { visible: page.errorsOpen && count > 0; Layout.fillWidth: true; model: page.errors; currentIndex: -1; onActivated: page.showError(currentIndex) }
    Label { visible: page.errorsOpen && text.length; text: page.hint; Layout.fillWidth: true; wrapMode: Text.Wrap }
    AppComboBox { Layout.fillWidth: true; Accessible.name: page.labels.script; currentIndex: page.selected; model: page.scripts; onActivated: page.choose(currentIndex) }
    ScrollView {
        Layout.fillWidth: true; Layout.preferredHeight: Math.max(140, page.height - 300); clip: true
        TextArea {
            id: editor; readOnly: true; selectByMouse: true; textFormat: TextEdit.PlainText; font.family: "Consolas"
            text: page.sourceText; color: page.colors.text
            function highlight() {
                deselect()
                if (page.mark < 0) { cursorPosition = 0; return }
                const lines = text.split("\n")
                let offset = 0
                for (let i = 0; i < Math.min(page.mark,lines.length); ++i) offset += lines[i].length+1
                select(offset,offset+(lines[page.mark] || "").length)
            }
            Connections { target: page; function onSourceTextChanged() { Qt.callLater(editor.highlight) } function onMarkChanged() { Qt.callLater(editor.highlight) } }
        }
    }
    Label { text: labels.note; Layout.fillWidth: true; wrapMode: Text.Wrap }
}
