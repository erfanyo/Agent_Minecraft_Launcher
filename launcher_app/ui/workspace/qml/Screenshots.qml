import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: gallery
    required property var colors
    required property var labels
    property var images: []
    property int index: 0
    property bool shared: false
    property bool failed: false
    property bool hasFolder: false
    readonly property string currentUrl: images[index]?.url ?? ""
    signal refreshRequested()
    signal folderRequested()
    color: colors.panel_bg
    radius: 12
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 8
        RowLayout {
            Layout.fillWidth: true
            Label {
                Layout.fillWidth: true
                text: gallery.shared ? gallery.labels.shared : ""
                color: gallery.colors.muted
                elide: Text.ElideRight
            }
            ActionButton {
                colors: gallery.colors
                text: gallery.labels.refresh
                onClicked: gallery.refreshRequested()
            }
            ActionButton {
                colors: gallery.colors
                text: gallery.labels.folder
                enabled: gallery.hasFolder
                onClicked: gallery.folderRequested()
            }
        }
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Image {
                id: preview
                objectName: "screenshotPreview"
                readonly property bool ready: status === Image.Ready
                anchors.fill: parent
                source: gallery.currentUrl
                asynchronous: true
                cache: false
                sourceSize.width: Math.max(1, Math.ceil(width * Screen.devicePixelRatio))
                sourceSize.height: Math.max(1, Math.ceil(height * Screen.devicePixelRatio))
                fillMode: Image.PreserveAspectFit
            }
            Label {
                anchors.centerIn: parent
                visible: !gallery.images.length || preview.status === Image.Error
                color: gallery.colors.text
                text: gallery.failed || preview.status === Image.Error ? gallery.labels.failed : gallery.labels.empty
            }
        }
        Label {
            Layout.fillWidth: true
            visible: gallery.images.length > 0
            color: gallery.colors.text
            text: (gallery.index + 1) + " / " + gallery.images.length + "    " + (gallery.images[gallery.index]?.name ?? "")
            textFormat: Text.PlainText
            elide: Text.ElideMiddle
        }
        ListView {
            id: strip
            Layout.fillWidth: true
            Layout.preferredHeight: 70
            visible: gallery.images.length > 1
            orientation: ListView.Horizontal
            clip: true
            spacing: 6
            model: gallery.images
            currentIndex: gallery.index
            delegate: ActionButton {
                objectName: "screenshotThumbnail" + index
                required property int index
                required property var modelData
                width: 96; height: 66
                colors: gallery.colors
                horizontalList: true; arrowView: strip; arrowIndex: index
                Accessible.name: modelData.name
                onClicked: gallery.index = index
                contentItem: Image {
                    source: modelData.url
                    asynchronous: true
                    sourceSize: Qt.size(160, 100)
                    fillMode: Image.PreserveAspectFit
                }
                padding: 4
                background: Rectangle {
                    radius: 6
                    color: gallery.colors.btn_bg
                    border.width: parent.visualFocus || gallery.index === parent.index ? 2 : 0
                    border.color: gallery.colors.accent
                }
            }
        }
    }
}
