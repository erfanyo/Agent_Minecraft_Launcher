import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

Item {
    id: page
    required property var colors
    required property var labels
    property var rows: []
    property string status
    signal openFile(int index)
    signal openAll()
    signal chooseFolder()
    signal scan()
    signal finish()
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    Rectangle {
        anchors.fill: parent
        color: page.colors.panel_bg
        radius: 12
    }
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 12
        Label { Layout.fillWidth: true; text: page.status; textFormat: Text.PlainText; wrapMode: Text.Wrap; color: page.colors.text }
        Label { text: page.labels.count.replace("%1", page.rows.length); color: page.colors.muted }
        ListView {
            Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 8
            model: page.rows
            ScrollBar.vertical: ScrollBar {}
            delegate: ColumnLayout {
                required property int index
                required property var modelData
                width: ListView.view.width - 14
                Label { Layout.fillWidth: true; text: modelData.filename || page.labels.unknown; font.bold: true; textFormat: Text.PlainText; wrapMode: Text.WrapAnywhere; color: page.colors.text }
                Label { Layout.fillWidth: true; text: modelData.error; textFormat: Text.PlainText; wrapMode: Text.Wrap; color: page.colors.muted }
                ActionButton { colors: page.colors; text: page.labels.link; onClicked: page.openFile(index) }
            }
        }
        Flow {
            Layout.fillWidth: true; spacing: 6
            ActionButton { colors: page.colors; text: page.labels.all; enabled: page.rows.length > 0; onClicked: page.openAll() }
            ActionButton { colors: page.colors; text: page.labels.folder; onClicked: page.chooseFolder() }
            ActionButton { colors: page.colors; text: page.labels.check; enabled: page.rows.length > 0; onClicked: page.scan() }
            ActionButton { colors: page.colors; text: page.labels.finish; enabled: !page.rows.length; primary: true; onClicked: page.finish() }
        }
    }
}
