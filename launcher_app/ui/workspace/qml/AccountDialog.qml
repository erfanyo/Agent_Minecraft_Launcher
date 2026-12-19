import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: page
    required property var colors
    required property var labels
    property string instruction
    property string hint
    property string code
    property string urlText
    property string nickname
    property bool editing: false
    property bool accepted: false
    signal dismiss()
    signal copyRequested(bool code)
    signal openUrl()
    color: colors.bg1
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 16
        Label { text: page.instruction; Layout.fillWidth: true; wrapMode: Text.Wrap; color: page.colors.text }
        AppTextField {
            visible: page.editing; Layout.fillWidth: true; text: page.nickname
            onTextEdited: page.nickname = text
            onAccepted: { page.accepted = true; page.dismiss() }
            Component.onCompleted: if (visible) { forceActiveFocus(); selectAll() }
        }
        Repeater {
            model: page.editing ? [] : [page.code,page.urlText]
            TextEdit { required property string modelData; required property int index; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; readOnly: true; selectByMouse: true; textFormat: TextEdit.PlainText; wrapMode: TextEdit.WrapAnywhere; font.pixelSize: index === 0 ? 26 : 15; color: page.colors.text; text: modelData }
        }
        RowLayout {
            visible: !page.editing
            ActionButton { colors: page.colors; text: page.labels.copy || ""; enabled: !!page.code; onClicked: page.copyRequested(true) }
            ActionButton { colors: page.colors; text: page.labels.copyUrl || ""; enabled: !!page.urlText; onClicked: page.copyRequested(false) }
            ActionButton { colors: page.colors; text: page.labels.open || ""; enabled: !!page.urlText; onClicked: page.openUrl() }
        }
        Label { visible: !!text; Layout.fillWidth: true; text: page.hint; wrapMode: Text.Wrap; color: page.colors.muted }
        Item { Layout.fillHeight: true }
        RowLayout {
            Layout.alignment: Qt.AlignRight
            ActionButton { colors: page.colors; text: page.labels.cancel; onClicked: page.dismiss() }
            ActionButton { visible: page.editing; colors: page.colors; text: page.labels.ok || ""; onClicked: { page.accepted = true; page.dismiss() } }
        }
    }
    Shortcut { sequence: "Escape"; onActivated: page.dismiss() }
}
