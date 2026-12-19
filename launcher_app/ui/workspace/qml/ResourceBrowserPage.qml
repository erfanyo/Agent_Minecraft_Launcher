import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: page
    objectName: "resourceBrowserPage"
    required property var colors
    required property var config
    required property var entries
    signal targetPopupClosed()

    ColumnLayout {
        anchors.fill: parent
        spacing: 12

        Item {
            Layout.fillWidth: true
            Layout.preferredHeight: 0
            visible: false
            ResourceNotice {
                id: modpackHint
                objectName: "resource_modpack_hint"
                anchors.fill: parent
                colors: page.colors
                caption: page.config.modpackHint
            }
        }
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: headerColumn.implicitHeight + 20
            visible: !page.config.favoriteMode
            radius: 12
            color: page.colors.wallpaper_panel
            border.width: 1
            border.color: Qt.alpha(page.colors.btn_border, 0.8)
            ColumnLayout {
                id: headerColumn
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: 10
                spacing: 8
                Item {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 38
                    ResourceSearch {
                        id: search
                        objectName: "resource_search"
                        anchors.fill: parent
                        showBackdrop: false
                        colors: page.colors
                        hint: page.config.searchHint
                        caption: page.config.searchCaption
                    }
                }
                Item {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 40
                    ResourceOrdering {
                        id: ordering
                        objectName: "resource_ordering"
                        anchors.fill: parent
                        showBackdrop: false
                        colors: page.colors
                        labels: page.config.orderingLabels
                        sources: page.config.sources
                        orders: page.config.orders
                    }
                }
                Item {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 40
                    ResourceConstraints {
                        id: constraints
                        objectName: "resource_constraints"
                        anchors.fill: parent
                        showBackdrop: false
                        colors: page.colors
                        labels: page.config.constraintLabels
                        groups: page.config.groups
                        loaders: page.config.loaders
                        loaderEnabled: page.config.loaderEnabled
                    }
                }
            }
        }
        Item {
            Layout.fillWidth: true
            Layout.preferredHeight: 0
            visible: false
            ResourceNotice {
                id: status
                objectName: "resource_status"
                anchors.fill: parent
                colors: page.colors
                caption: page.config.statusCaption
                retryText: page.config.retryText
            }
        }
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 12
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                color: page.colors.wallpaper_panel
                radius: 12
                border.width: 1
                border.color: Qt.alpha(page.colors.btn_border, 0.8)
                ResourceResults {
                    id: results
                    objectName: "resource_results"
                    anchors.fill: parent
                    showBackdrop: false
                    colors: page.colors
                    entries: page.entries
                }
            }
            Rectangle {
                Layout.preferredWidth: Math.min(430, Math.max(280, page.width * 0.42))
                Layout.fillHeight: true
                color: page.colors.wallpaper_panel
                radius: 12
                border.width: 1
                border.color: Qt.alpha(page.colors.btn_border, 0.8)
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 12
                    spacing: 8
                    Item {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        ResourceDescription {
                            id: description
                            objectName: "resource_description"
                            anchors.fill: parent
                            showBackdrop: false
                            colors: page.colors
                            labels: page.config.descriptionLabels
                        }
                    }
                    Item {
                        id: downloadSection
                        objectName: "resource_download_section"
                        Layout.fillWidth: true
                        Layout.preferredHeight: downloadColumn.implicitHeight
                        visible: false
                        ColumnLayout {
                            id: downloadColumn
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.top: parent.top
                            spacing: 8
                            Item {
                                Layout.fillWidth: true
                                Layout.preferredHeight: fileFilters.implicitHeight
                                ResourceFileFilters {
                                    id: fileFilters
                                    objectName: "resource_file_filters"
                                    anchors.fill: parent
                                    showBackdrop: false
                                    colors: page.colors
                                    labels: page.config.fileFiltersLabels
                                }
                            }
                            Item {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 40
                                ResourceFileChoice {
                                    id: fileChoice
                                    objectName: "resource_file_choice"
                                    anchors.fill: parent
                                    showBackdrop: false
                                    colors: page.colors
                                }
                            }
                            ActionButton {
                                id: targetButton
                                objectName: "resource_target_button"
                                Layout.fillWidth: true
                                Layout.preferredHeight: 38
                                colors: page.colors
                                text: page.config.targetText
                            }
                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8
                                ResourceFavorite {
                                    id: favorite
                                    objectName: "resource_favorite"
                                    Layout.preferredWidth: 44
                                    Layout.preferredHeight: 38
                                    colors: page.colors
                                    hint: page.config.favoriteHint
                                    versionLabel: page.config.favoriteVersionLabel
                                }
                                ActionButton {
                                    id: downloadButton
                                    objectName: "resource_download_button"
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 38
                                    colors: page.colors
                                    primary: true
                                    text: page.config.downloadText
                                }
                            }
                            Item {
                                Layout.fillWidth: true
                                Layout.preferredHeight: downloadWarning.visible
                                    ? downloadWarning.implicitHeight : 0
                                ResourceNotice {
                                    id: downloadWarning
                                    objectName: "resource_download_warning"
                                    anchors.fill: parent
                                    visible: false
                                    showBackdrop: false
                                    warning: true
                                    colors: page.colors
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    Popup {
        id: targetPopup
        objectName: "resourceTargetPopup"
        width: 380
        height: 100
        padding: 0
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        background: Rectangle {
            color: page.colors.bg1
            border.color: page.colors.btn_border
            border.width: 1
            radius: 8
        }
        ResourceTargets {
            id: targetTargets
            objectName: "resourceTargets"
            anchors.fill: parent
            colors: page.colors
            folderLabel: page.config.targetNoneLabel
        }
        onClosed: page.targetPopupClosed()
    }
}
