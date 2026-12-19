import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: page
    required property var colors
    required property var labels
    required property string initialBreadcrumb
    required property string initialStatus
    required property string initialSaved
    property string shareUrl
    property string passcode
    property string breadcrumb: initialBreadcrumb
    property string statusText: initialStatus
    property string savedText: initialSaved
    property var rows: []
    property int selectedIndex: -1
    property bool busy: false
    property bool listingValid: false
    property bool canBack: false
    property bool canPrevious: false
    property bool canNext: false
    property bool canBrowser: false
    property bool canConnect: false
    property bool canDownload: false
    property bool canCancelTask: false
    property bool canOpenOriginal: false
    property bool canImport: false
    property bool progressIndeterminate: false
    property int progressValue: 0
    signal dismiss()
    signal openShare(string url, string password)
    signal goBack()
    signal previousPage()
    signal nextPage()
    signal enterRow(int index)
    signal downloadSelected()
    signal cancelTask()
    signal openBrowser()
    signal connectCredentials()
    signal chooseLocal()
    signal openOriginal()
    signal importOriginal()
    color: colors.panel_bg
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    Keys.onEscapePressed: dismiss()
    focus: true

    component ShareField: AppTextField {
        color: page.colors.text
        placeholderTextColor: page.colors.muted
        selectionColor: page.colors.accent
        selectedTextColor: page.colors.text
        selectByMouse: true
        enabled: !page.busy
        background: Rectangle {
            color: page.colors.bg1
            border.color: parent.activeFocus ? page.colors.accent : page.colors.panel_border
            radius: 6
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 9
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: sourceColumn.implicitHeight + 20
            color: page.colors.content_panel
            border.color: page.colors.panel_border
            radius: 8
            Column {
                id: sourceColumn
                anchors.fill: parent
                anchors.margins: 10
                spacing: 7
                Label { text: page.labels.section; color: page.colors.text; font.bold: true }
                ShareField {
                    width: parent.width
                    text: page.shareUrl
                    placeholderText: page.labels.urlPlaceholder
                    onTextEdited: page.shareUrl = text
                    onAccepted: if (!page.busy) page.openShare(page.shareUrl, page.passcode)
                }
                RowLayout {
                    width: parent.width
                    spacing: 7
                    ShareField {
                        Layout.fillWidth: true
                        text: page.passcode
                        placeholderText: page.labels.passcodePlaceholder
                        onTextEdited: page.passcode = text
                        onAccepted: if (!page.busy) page.openShare(page.shareUrl, page.passcode)
                    }
                    ActionButton {
                        colors: page.colors
                        text: page.labels.load
                        primary: true
                        enabled: !page.busy
                        onClicked: page.openShare(page.shareUrl, page.passcode)
                    }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 4
            ActionButton { colors: page.colors; text: page.labels.back; enabled: page.canBack; onClicked: page.goBack() }
            Label {
                Layout.fillWidth: true
                text: page.breadcrumb
                color: page.colors.muted
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
            }
            ActionButton { colors: page.colors; text: page.labels.previous; enabled: page.canPrevious; onClicked: page.previousPage() }
            ActionButton { colors: page.colors; text: page.labels.next; enabled: page.canNext; onClicked: page.nextPage() }
        }
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 180
            color: page.colors.bg1
            border.color: page.colors.panel_border
            radius: 8
            clip: true
            Item {
                id: header
                width: parent.width
                height: 32
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 12
                    anchors.rightMargin: 12
                    spacing: 8
                    Label { Layout.fillWidth: true; text: page.labels.name; color: page.colors.muted }
                    Label { Layout.preferredWidth: 82; text: page.labels.size; color: page.colors.muted }
                    Label { Layout.preferredWidth: 128; text: page.labels.hint; color: page.colors.muted }
                }
            }
            ListView {
                id: files
                objectName: "cloudFileList"
                anchors.top: header.bottom
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                anchors.margins: 4
                anchors.topMargin: 0
                model: page.rows
                currentIndex: page.selectedIndex
                enabled: page.listingValid && !page.busy
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar {}
                delegate: Rectangle {
                    required property var modelData
                    required property int index
                    width: files.width
                    height: 46
                    radius: 6
                    color: page.selectedIndex === index ? page.colors.accent_bg : "transparent"
                    MouseArea {
                        anchors.fill: parent
                        onClicked: page.selectedIndex = index
                        onDoubleClicked: if (modelData.directory) page.enterRow(index)
                    }
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 8
                        anchors.rightMargin: 8
                        spacing: 8
                        Label {
                            Layout.fillWidth: true
                            text: modelData.name
                            color: page.colors.text
                            font.bold: modelData.directory
                            elide: Text.ElideMiddle
                            textFormat: Text.PlainText
                        }
                        Label {
                            Layout.preferredWidth: 82
                            text: modelData.sizeLabel
                            color: page.selectedIndex === index ? page.colors.text : page.colors.muted
                            elide: Text.ElideRight
                            textFormat: Text.PlainText
                        }
                        Label {
                            Layout.preferredWidth: 128
                            text: modelData.hint
                            color: page.selectedIndex === index ? page.colors.text
                                  : modelData.archive ? page.colors.accent : page.colors.muted
                            elide: Text.ElideRight
                            textFormat: Text.PlainText
                        }
                    }
                }
                Label {
                    anchors.centerIn: parent
                    width: parent.width - 24
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap
                    visible: files.count === 0
                    text: page.labels.empty
                    color: page.colors.muted
                }
            }
        }
        Label {
            Layout.fillWidth: true
            text: page.statusText
            color: page.colors.muted
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
        }
        ProgressBar {
            Layout.fillWidth: true
            visible: page.busy || page.progressValue > 0
            indeterminate: page.progressIndeterminate
            from: 0
            to: 100
            value: page.progressValue
            palette.highlight: page.colors.accent
        }
        Label {
            Layout.fillWidth: true
            text: page.savedText
            color: page.colors.text
            wrapMode: Text.WrapAnywhere
            textFormat: Text.PlainText
        }
        Flow {
            Layout.fillWidth: true
            Layout.preferredHeight: implicitHeight
            spacing: 4
            ActionButton { colors: page.colors; text: page.labels.browser; enabled: page.canBrowser; onClicked: page.openBrowser() }
            ActionButton { colors: page.colors; text: page.labels.connect; enabled: page.canConnect; onClicked: page.connectCredentials() }
            ActionButton { colors: page.colors; text: page.labels.download; primary: true; enabled: page.canDownload; onClicked: page.downloadSelected() }
            ActionButton { colors: page.colors; text: page.labels.cancel; enabled: page.canCancelTask; onClicked: page.cancelTask() }
        }
        Flow {
            Layout.fillWidth: true
            Layout.preferredHeight: implicitHeight
            spacing: 4
            ActionButton { colors: page.colors; text: page.labels.choose; enabled: !page.busy; onClicked: page.chooseLocal() }
            ActionButton { colors: page.colors; text: page.labels.folder; enabled: page.canOpenOriginal; onClicked: page.openOriginal() }
            ActionButton { colors: page.colors; text: page.labels.install; enabled: page.canImport; onClicked: page.importOriginal() }
            ActionButton { colors: page.colors; text: page.labels.close; onClicked: page.dismiss() }
        }
    }
}
