import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

Rectangle {
    id: page
    required property var colors
    required property string document
    required property string introduction
    required property var labels
    property bool agreement: false
    readonly property bool reachedEnd: body.text.length > 0 && view.height > 0
        && body.implicitHeight > 0 && view.atYEnd
    signal confirmed()
    signal dismiss()
    signal openSource()
    color: colors.panel_bg
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    Keys.onEscapePressed: dismiss()
    focus: true

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        Label {
            Layout.fillWidth: true
            visible: text.length > 0
            text: page.introduction
            color: page.colors.text
            wrapMode: Text.Wrap
        }
        Flickable {
            id: view
            objectName: "documentViewport"
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentHeight: body.implicitHeight
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}
            TextEdit {
                id: body
                width: view.width - 16
                text: page.document
                color: page.colors.text
                readOnly: true
                selectByMouse: true
                textFormat: TextEdit.PlainText
                wrapMode: TextEdit.Wrap
            }
            Keys.onPressed: event => {
                if (event.key === Qt.Key_PageDown || event.key === Qt.Key_PageUp) {
                    const delta = event.key === Qt.Key_PageDown ? height : -height
                    contentY = Math.max(0, Math.min(contentHeight - height, contentY + delta))
                    event.accepted = true
                }
            }
            activeFocusOnTab: true
        }
        Label {
            visible: page.agreement
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: page.colors.muted
            text: page.agreement ? (page.reachedEnd ? page.labels.ready : page.labels.read) : ""
        }
        Flow {
            Layout.fillWidth: true
            Layout.preferredHeight: implicitHeight
            spacing: 6
            ActionButton {
                visible: page.agreement
                colors: page.colors
                text: page.labels.source || ""
                onClicked: page.openSource()
            }
            ActionButton { colors: page.colors; text: page.labels.close; onClicked: page.dismiss() }
            ActionButton {
                visible: page.agreement
                enabled: page.reachedEnd
                primary: true
                colors: page.colors
                text: page.labels.accept || ""
                onClicked: if (page.reachedEnd) page.confirmed()
            }
        }
    }
}
