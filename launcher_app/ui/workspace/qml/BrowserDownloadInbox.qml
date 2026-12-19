import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: page
    required property var colors
    required property var labels
    required property bool automatic
    property string assistance
    property string location
    property string status
    property var rows: []
    property int selectedIndex: -1
    signal dismiss()
    signal chooseFolder()
    signal openFolder()
    signal installSelected()
    color: colors.panel_bg
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 9
        Label {
            Layout.fillWidth: true
            text: page.labels.hint
            color: page.colors.text
            wrapMode: Text.Wrap
        }
        Label {
            Layout.fillWidth: true
            visible: page.assistance.length > 0
            text: page.assistance
            color: page.colors.accent
            wrapMode: Text.Wrap
        }
        Label {
            Layout.fillWidth: true
            text: page.location
            color: page.colors.muted
            wrapMode: Text.WrapAnywhere
            textFormat: Text.PlainText
        }
        Flow {
            Layout.fillWidth: true
            Layout.preferredHeight: implicitHeight
            spacing: 6
            ActionButton { colors: page.colors; text: page.labels.choose; onClicked: page.chooseFolder() }
            ActionButton { colors: page.colors; text: page.labels.open; onClicked: page.openFolder() }
        }
        Label {
            Layout.fillWidth: true
            text: page.status
            color: page.colors.muted
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
        }
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 130
            color: page.colors.bg1
            border.color: page.colors.panel_border
            radius: 8
            clip: true
            ListView {
                id: files
                objectName: "browserArchiveList"
                anchors.fill: parent
                anchors.margins: 4
                model: page.rows
                currentIndex: page.selectedIndex
                clip: true
                ScrollBar.vertical: ScrollBar {}
                delegate: Rectangle {
                    required property var modelData
                    required property int index
                    width: files.width
                    height: 52
                    radius: 6
                    color: page.selectedIndex === index ? page.colors.accent_bg : "transparent"
                    MouseArea {
                        anchors.fill: parent
                        onClicked: page.selectedIndex = index
                        onDoubleClicked: page.installSelected()
                    }
                    Column {
                        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 10 }
                        spacing: 3
                        Text {
                            width: parent.width
                            text: modelData.name
                            color: page.colors.text
                            elide: Text.ElideMiddle
                            textFormat: Text.PlainText
                        }
                        Text {
                            text: modelData.sizeLabel
                            color: page.colors.muted
                            textFormat: Text.PlainText
                        }
                    }
                }
                Label {
                    anchors.centerIn: parent
                    visible: page.rows.length === 0
                    text: page.labels.empty
                    color: page.colors.muted
                }
            }
        }
        Flow {
            Layout.fillWidth: true
            Layout.preferredHeight: implicitHeight
            spacing: 6
            layoutDirection: Qt.RightToLeft
            ActionButton {
                colors: page.colors
                text: page.labels.install
                primary: true
                enabled: page.selectedIndex >= 0 && page.selectedIndex < page.rows.length
                onClicked: page.installSelected()
            }
            ActionButton { colors: page.colors; text: page.labels.close; onClicked: page.dismiss() }
        }
    }
}
