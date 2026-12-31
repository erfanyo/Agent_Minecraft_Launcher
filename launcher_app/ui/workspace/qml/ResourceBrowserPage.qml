import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: page
    objectName: "resourceBrowserPage"
    required property var colors
    required property var config
    required property var entries
    property bool listBusy: false
    property bool loadFailed: false
    property int resultCount: 0
    signal targetPopupClosed()

    // State holder updated by Python; rendered in the scrolling list header above.
    ResourceNotice {
        id: status
        objectName: "resource_status"
        visible: false
        width: 0
        height: 0
        colors: page.colors
        caption: page.config.statusCaption
        retryText: page.config.retryText
    }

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
                    statusText: status.caption !== page.config.statusCaption ? status.caption : ""
                    statusBusy: status.busy
                    statusRetryVisible: status.retryVisible
                    statusRetryText: page.config.retryText
                    onStatusRetry: status.retry()
                }

                // Empty-list states: skeleton cards while loading (so a weak network
                // never shows a blank panel) and a clear retry card on first-load failure.
                Item {
                    id: listStateOverlay
                    objectName: "resource_list_state_overlay"
                    anchors.fill: parent
                    visible: !page.config.favoriteMode && page.resultCount === 0 && (page.listBusy || page.loadFailed)
                    enabled: page.loadFailed && !page.listBusy

                    Column {
                        id: skeletonColumn
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: 6
                        spacing: 4
                        visible: page.listBusy
                        property color boneColor: page.colors.text
                        opacity: 0.55
                        SequentialAnimation on opacity {
                            running: listStateOverlay.visible && skeletonColumn.visible && page.colors.motion !== false
                            loops: Animation.Infinite
                            NumberAnimation { to: 0.95; duration: 700; easing.type: Easing.InOutSine }
                            NumberAnimation { to: 0.45; duration: 700; easing.type: Easing.InOutSine }
                        }
                        Repeater {
                            model: 5
                            Rectangle {
                                width: skeletonColumn.width
                                height: 76
                                radius: 8
                                color: "transparent"
                                Rectangle {
                                    id: thumbBone
                                    x: 10; y: 14
                                    width: 44; height: 44; radius: 8
                                    color: Qt.alpha(skeletonColumn.boneColor, 0.13)
                                }
                                Rectangle {
                                    x: 66; y: 20
                                    width: Math.max(40, parent.width * 0.45); height: 12; radius: 6
                                    color: Qt.alpha(skeletonColumn.boneColor, 0.15)
                                }
                                Rectangle {
                                    x: 66; y: 42
                                    width: Math.max(40, parent.width * 0.72); height: 10; radius: 5
                                    color: Qt.alpha(skeletonColumn.boneColor, 0.10)
                                }
                            }
                        }
                    }

                    Rectangle {
                        id: loadingPill
                        visible: page.listBusy
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.bottom: parent.bottom
                        anchors.bottomMargin: 22
                        width: Math.min(parent.width - 32, loadingRow.implicitWidth + 28)
                        height: 40
                        radius: 20
                        color: page.colors.content_panel
                        border.width: 1
                        border.color: Qt.alpha(page.colors.btn_border, 0.8)
                        Row {
                            id: loadingRow
                            anchors.centerIn: parent
                            spacing: 10
                            BusyIndicator {
                                width: 22; height: 22
                                anchors.verticalCenter: parent.verticalCenter
                                running: listStateOverlay.visible && loadingPill.visible
                            }
                            Label {
                                anchors.verticalCenter: parent.verticalCenter
                                text: page.config.loadingText
                                color: page.colors.text
                                font.pixelSize: 13
                            }
                        }
                    }

                    ColumnLayout {
                        visible: page.loadFailed && !page.listBusy
                        anchors.centerIn: parent
                        width: Math.min(parent.width - 48, 380)
                        spacing: 14
                        Label {
                            Layout.fillWidth: true
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                            text: page.config.loadFailedTitle
                            color: page.colors.text
                            font.pixelSize: 16
                            font.bold: true
                        }
                        Label {
                            Layout.fillWidth: true
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                            text: page.config.loadFailedText
                            color: page.colors.muted
                            font.pixelSize: 13
                        }
                        ActionButton {
                            id: retryButton
                            objectName: "resource_overlay_retry"
                            Layout.alignment: Qt.AlignHCenter
                            Layout.preferredWidth: 140
                            colors: page.colors
                            primary: true
                            text: page.config.retryText
                            onClicked: status.retry()
                        }
                    }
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
