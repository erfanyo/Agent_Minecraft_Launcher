import QtQuick
import QtQuick.Layouts

Item {
    id: page
    objectName: "favoritesPage"
    required property var colors
    required property var labels
    required property var types
    required property var config
    required property var entries

    ColumnLayout {
        anchors.fill: parent
        spacing: 12
        Item {
            Layout.fillWidth: true
            Layout.preferredHeight: 38
            Layout.minimumHeight: 38
            Layout.maximumHeight: 38
            ResourceBookmarks {
                id: bar
                objectName: "bookmarks"
                anchors.fill: parent
                colors: page.colors
                labels: page.labels
                types: page.types
            }
        }
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            ResourceBrowserPage {
                id: browser
                objectName: "resource_favorite_browser"
                anchors.fill: parent
                colors: page.colors
                config: page.config
                entries: page.entries
            }
        }
    }
}
