import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: page
    required property var colors
    required property var labels
    required property string launcherStatus
    required property string bridgeStatus
    required property string downloadText
    property bool available
    property bool busy
    property bool hasBridge
    property bool ready
    property string message
    signal dismiss()
    signal download()
    signal releasePage()
    signal applyUpdate()
    color: colors.bg1
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    Keys.onEscapePressed: if (!page.ready) dismiss()
    focus: true
    component TextLine: Text {
        Layout.fillWidth: true; color: page.colors.text
        font.pixelSize: 14; textFormat: Text.PlainText; wrapMode: Text.Wrap
    }
    ScrollView {
        id: view
        anchors.fill: parent; padding: 16
        contentWidth: availableWidth
        ColumnLayout {
            width: view.availableWidth; spacing: 10
            TextLine { text: page.labels.launcher; font.bold: true; font.pixelSize: 18 }
            TextLine { text: page.launcherStatus }
            ActionButton { colors: page.colors; visible: page.available && !page.ready; enabled: !page.busy; primary: true; text: page.downloadText; onClicked: page.download() }
            TextLine { text: page.labels.bridge; font.bold: true; font.pixelSize: 18 }
            TextLine { text: page.bridgeStatus }
            ActionButton { colors: page.colors; visible: page.hasBridge; text: page.labels.release; onClicked: page.releasePage() }
            TextLine { visible: text.length > 0; text: page.message }
            ActionButton { colors: page.colors; primary: page.ready; text: page.ready ? page.labels.ok : page.labels.close; onClicked: page.ready ? page.applyUpdate() : page.dismiss() }
        }
    }
}
