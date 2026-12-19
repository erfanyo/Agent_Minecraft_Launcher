import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Dialogs

Page {
    id: page
    required property var colors
    required property var labels
    required property var connection
    required property var images
    required property string guide
    required property url guideBase
    required property string directory
    required property string defaultDirectory
    property url browseFrom
    property string pathInfo
    property int step: 0
    property bool newbie: true
    property bool awaitingConfirmation: false
    property bool aiEdited: false
    signal advance(bool confirmed)
    signal chooseFolder(url location)
    signal dismiss()
    palette.window: colors.bg1
    palette.windowText: colors.text
    palette.base: colors.bg1
    palette.text: colors.text
    palette.buttonText: colors.text
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    background: Rectangle { color: page.colors.bg1 }
    padding: 20
    component Heading: Label { font.bold: true; font.pixelSize: 20; Layout.fillWidth: true; wrapMode: Text.Wrap }
    component Caption: Label { Layout.fillWidth: true; wrapMode: Text.Wrap }
    component Choice: AbstractButton {
        id: choice
        required property string caption
        required property url illustration
        required property bool active
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1
        Accessible.name: text + " " + caption
        Keys.onReturnPressed: click()
        contentItem: ColumnLayout {
            Image { id: picture; objectName: "illustration"; Layout.fillWidth: true; Layout.fillHeight: true; source: choice.illustration; fillMode: Image.PreserveAspectFit; mipmap: true
                Label { anchors.centerIn: parent; text: "▧"; visible: picture.status === Image.Error; font.pixelSize: 36 }
            }
            Label { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: choice.text; font.bold: true }
            Caption { horizontalAlignment: Text.AlignHCenter; text: choice.caption }
        }
        padding: 14
        background: Rectangle { radius: 12; color: choice.active ? page.colors.accent_bg : page.colors.btn_bg; border.width: choice.visualFocus ? 3 : 1; border.color: choice.active || choice.visualFocus ? page.colors.accent : page.colors.panel_border }
    }
    StackLayout {
        anchors.fill: parent; currentIndex: page.step
        ColumnLayout {
            Heading { text: page.labels.welcome }
            Caption { text: page.labels.welcomeHint }
            RowLayout {
                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 12
                Choice { objectName: "newbie"; text: page.labels.newbie; caption: page.labels.newbieHint; active: page.newbie; illustration: page.images[0]; onClicked: page.newbie = true }
                Choice { objectName: "veteran"; text: page.labels.veteran; caption: page.labels.veteranHint; active: !page.newbie; illustration: page.images[1]; onClicked: page.newbie = false }
            }
        }
        ColumnLayout {
            RowLayout {
                Label { text: "📁"; font.pixelSize: 22 }
                Heading { text: page.labels.path }
            }
            Caption { text: page.labels.pathHint }
            RowLayout {
                Layout.fillWidth: true
                AppTextField { id: pathInput; Layout.fillWidth: true; text: page.directory; selectByMouse: true; onTextEdited: page.directory = text }
                ActionButton { text: page.labels.browse; colors: page.colors; onClicked: folder.open() }
            }
            ActionButton { text: page.labels.defaultDir; colors: page.colors; onClicked: page.directory = page.defaultDirectory }
            Caption { text: page.pathInfo; textFormat: Text.PlainText }
            RowLayout {
                visible: page.awaitingConfirmation
                ActionButton { colors: page.colors; text: page.labels.change; onClicked: { page.awaitingConfirmation = false; pathInput.forceActiveFocus() } }
                ActionButton { colors: page.colors; text: page.labels.keep; onClicked: page.advance(true) }
            }
            Item { Layout.fillHeight: true }
        }
        ColumnLayout {
            Heading { text: page.labels.ai }
            Caption { text: page.labels.skipHint }
            AIConnection {
                objectName: "connectionForm"; Layout.fillWidth: true; Layout.fillHeight: true
                colors: page.colors; labels: page.connection.labels; providers: page.connection.providers
                provider: page.connection.provider; baseUrlText: page.connection.baseUrlText
                keyText: page.connection.keyText; modelName: page.connection.modelName
                onEdited: page.aiEdited = true
                onSelectProvider: page.aiEdited = true
                Caption { text: page.labels.localHint }
                ActionButton { colors: page.colors; text: page.labels.guide; onClicked: tutorial.visible = !tutorial.visible }
                TextEdit {
                    id: tutorial; visible: false; Layout.fillWidth: true; readOnly: true; selectByMouse: true
                    wrapMode: TextEdit.Wrap; textFormat: TextEdit.MarkdownText; baseUrl: page.guideBase; text: visible ? page.guide : ""
                    color: page.colors.text; onLinkActivated: link => { if (/^https?:\/\//i.test(link)) Qt.openUrlExternally(link) }
                }
            }
        }
    }
    FolderDialog { id: folder; currentFolder: page.browseFrom; onAccepted: page.chooseFolder(selectedFolder) }
    footer: RowLayout {
        spacing: 8; Item { Layout.fillWidth: true }
        ActionButton { colors: page.colors; text: page.labels.back; enabled: page.step > 0; onClicked: { page.awaitingConfirmation = false; page.step-- } }
        ActionButton { colors: page.colors; text: page.step === 2 ? page.labels.finish : page.labels.next; enabled: !page.awaitingConfirmation; onClicked: page.advance(false) }
        Item { implicitWidth: 12 }
    }
}
