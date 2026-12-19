import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: page
    required property var colors
    required property var pages
    required property var labels
    property url logo
    property bool intro: false
    property bool accepted: false
    property int selected: 0
    signal dismiss()
    color: colors.bg1
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 16; spacing: 10
        RowLayout {
            visible: page.intro
            Image { source: page.logo; Layout.preferredWidth: 64; Layout.preferredHeight: 64; smooth: false }
            Label { Layout.fillWidth: true; text: page.pages[0].title; color: page.colors.text; wrapMode: Text.Wrap; font.bold: true; font.pixelSize: 18 }
        }
        RowLayout {
            Layout.fillWidth: true; Layout.fillHeight: true
            ListView {
                Layout.preferredWidth: Math.min(200,page.width*0.3); Layout.fillHeight: true; visible: !page.intro; clip: true
                model: page.pages
                delegate: ActionButton { required property var modelData; required property int index; width: ListView.view.width; text: modelData.title; colors: page.colors; selected: index === page.selected; alignStart: true; onClicked: page.selected = index }
            }
            ScrollView {
                id: view
                Layout.fillWidth: true; Layout.fillHeight: true; contentWidth: availableWidth; clip: true
                TextEdit { width: view.availableWidth; text: page.pages[page.selected].body; textFormat: TextEdit.RichText; wrapMode: TextEdit.Wrap; readOnly: true; selectByMouse: true; color: page.colors.text }
            }
        }
        Label { Layout.fillWidth: true; text: page.labels.tip; wrapMode: Text.Wrap; color: page.colors.muted }
        RowLayout {
            Layout.alignment: Qt.AlignRight
            ActionButton { colors: page.colors; text: page.labels.close; onClicked: page.dismiss() }
            ActionButton { visible: page.intro; colors: page.colors; text: page.labels.start || ""; primary: true; onClicked: { page.accepted=true; page.dismiss() } }
        }
    }
    onSelectedChanged: view.contentItem.contentY = 0
    Shortcut { sequence: "Escape"; onActivated: page.dismiss() }
}
