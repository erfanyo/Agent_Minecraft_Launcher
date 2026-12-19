import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: panel
    required property var colors
    required property var labels
    property string question: ""
    property var options: []
    signal submit(var values)
    signal cancel()
    color: colors.content_panel
    radius: 8
    border.color: colors.panel_border
    implicitHeight: form.implicitHeight + 16
    function start(prompt, choices) {
        question = prompt
        options = []
        options = choices
        extra.clear()
        scroll.contentItem.contentY = 0
        extra.forceActiveFocus()
    }
    function finish() {
        const values = []
        for (let i = 0; i < checks.count; ++i) {
            const choice = checks.itemAt(i)
            if (choice.checked) values.push(choice.text)
        }
        if (extra.text.trim()) values.push(extra.text.trim())
        submit(values)
    }
    ColumnLayout {
        id: form
        x: 10; y: 8; width: parent.width - 20
        Label { text: panel.question; textFormat: Text.PlainText; color: panel.colors.text; wrapMode: Text.Wrap; Layout.fillWidth: true }
        ScrollView {
            id: scroll
            visible: checks.count > 0
            clip: true
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(144, choices.implicitHeight)
            contentWidth: availableWidth
            Column {
                id: choices
                width: scroll.availableWidth
                Repeater {
                    id: checks
                    model: panel.options
                    CheckBox {
                        required property string modelData
                        width: choices.width
                        text: modelData
                        palette.windowText: panel.colors.text
                        palette.highlight: panel.colors.accent
                        contentItem: Text {
                            leftPadding: parent.indicator.width + parent.spacing
                            text: parent.text; textFormat: Text.PlainText
                            color: panel.colors.text; wrapMode: Text.Wrap
                        }
                    }
                }
            }
        }
        AppTextField {
            id: extra
            objectName: "extra"
            Layout.fillWidth: true
            placeholderText: panel.labels.extra
            color: panel.colors.text
            palette.base: panel.colors.bg1
            onAccepted: panel.finish()
        }
        RowLayout {
            Layout.alignment: Qt.AlignRight
            ActionButton { colors: panel.colors; text: panel.labels.cancel; onClicked: panel.cancel() }
            ActionButton { colors: panel.colors; text: panel.labels.ok; primary: true; onClicked: panel.finish() }
        }
    }
}
