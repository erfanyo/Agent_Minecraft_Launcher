import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

FocusScope {
    id: panel
    required property var colors
    property int defaultIndex: -1
    focus: true
    Keys.onReturnPressed: event => { if (!event.isAutoRepeat) choose(defaultIndex) }
    Keys.onEnterPressed: event => { if (!event.isAutoRepeat) choose(defaultIndex) }
    property string heading
    property string message
    property var choices: []
    property string optionLabel
    property alias checked: option.checked
    readonly property real scrollRange: Math.max(0, scroll.contentItem.contentHeight - scroll.availableHeight)
    property bool active: true
    signal chosen(int index)
    signal dismiss()
    function choose(index) {
        if (active && index >= 0 && index < choices.length) {
            active = false
            chosen(index)
        }
    }
    function focusChoice(index) {
        const button = actions.itemAt(index)
        if (button) button.forceActiveFocus(Qt.TabFocusReason)
    }
    function reset(body, labels) {
        message = body
        choices = labels
        active = true
        forceActiveFocus()
        scroll.contentItem.contentY = 0
    }
    Keys.onEscapePressed: dismiss()
    Keys.onRightPressed: focusChoice(choices.length - 1)
    Keys.onLeftPressed: focusChoice(0)
    Rectangle { anchors.fill: parent; color: panel.colors.bg1; radius: 9; border.color: panel.colors.panel_border }
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 10
        Label { Layout.fillWidth: true; visible: !!text; text: panel.heading; color: panel.colors.text; font.bold: true; wrapMode: Text.Wrap; textFormat: Text.PlainText }
        ScrollView {
            id: scroll
            Layout.fillWidth: true; Layout.fillHeight: true; clip: true; contentWidth: availableWidth
            TextEdit {
                width: scroll.availableWidth; text: panel.message; readOnly: true; selectByMouse: true
                wrapMode: TextEdit.Wrap; textFormat: TextEdit.PlainText; color: panel.colors.text
            }
        }
        CheckBox { id: option; visible: !!panel.optionLabel; text: panel.optionLabel; palette.windowText: panel.colors.text }
        Flow {
            Layout.fillWidth: true; spacing: 4
            Repeater {
                id: actions; model: panel.choices
                ActionButton {
                    required property int index
                    required property string modelData
                    colors: panel.colors; text: modelData
                    enabled: panel.active
                    onClicked: panel.choose(index)
                    Keys.onLeftPressed: panel.focusChoice(Math.max(0,index-1))
                    Keys.onRightPressed: panel.focusChoice(Math.min(actions.count-1,index+1))
                }
            }
        }
    }
}
