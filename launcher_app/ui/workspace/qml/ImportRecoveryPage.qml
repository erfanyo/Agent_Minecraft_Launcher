import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ScrollView {
    id: page
    required property var colors
    required property string location
    required property string notice
    required property string retryLabel
    required property string ignoreLabel
    property string status
    property bool actionable: true
    signal retry()
    signal ignore()
    padding: 12
    clip: true
    contentWidth: availableWidth
    ColumnLayout {
        width: page.availableWidth
        spacing: 8
        Repeater {
            model: [page.notice, page.location, page.status]
            Label {
                required property string modelData
                Layout.fillWidth: true
                text: modelData
                visible: text.length > 0
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
                color: page.colors.text
            }
        }
        ActionButton { colors: page.colors; text: page.retryLabel; enabled: page.actionable; onClicked: page.retry() }
        ActionButton { colors: page.colors; text: page.ignoreLabel; enabled: page.actionable; onClicked: page.ignore() }
    }
}
