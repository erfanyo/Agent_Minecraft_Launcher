import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

RowLayout {
    id: filters
    ResourceBackdrop { surface: filters; colors: filters.colors; visible: filters.showBackdrop }
    required property var colors
    property bool showBackdrop: true
    required property var labels
    required property var groups
    required property var loaders
    required property bool loaderEnabled
    property bool tagsAvailable: true
    property string tagCaption
    property var selectedTags: []
    property var versions: [labels.any]
    property alias versionIndex: version.currentIndex
    property alias loaderIndex: loader.currentIndex
    signal changed()
    signal toggleTag(string tag, bool checked)
    signal clearTags()
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    Label { text: filters.labels.tags; color: filters.colors.muted }
    ActionButton {
        id: tags
        Layout.fillWidth: true; text: filters.tagCaption; colors: filters.colors
        enabled: filters.tagsAvailable
        onClicked: panel.opened ? panel.close() : panel.open()
        Popup {
            id: panel
            popupType: Popup.Window
            closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
            y: tags.height + 4
            width: 290; height: Math.min(340, content.implicitHeight + 24)
            topMargin: 4
            bottomMargin: 4
            palette.window: filters.colors.bg1
            palette.windowText: filters.colors.text
            transformOrigin: Item.Top
            background: Rectangle {
                radius: 12
                color: Qt.alpha(filters.colors.bg1, 0.96)
                border.width: 1
                border.color: Qt.alpha(filters.colors.text, 0.22)
            }
            enter: Transition {
                ParallelAnimation {
                    NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 140; easing.type: Easing.OutCubic }
                    NumberAnimation { property: "scale"; from: 0.88; to: 1; duration: 210; easing.type: Easing.OutCubic }
                }
            }
            exit: Transition {
                ParallelAnimation {
                    NumberAnimation { property: "opacity"; from: 1; to: 0; duration: filters.colors.motion === false ? 0 : 120; easing.type: Easing.InCubic }
                    NumberAnimation { property: "scale"; from: 1; to: 0.95; duration: filters.colors.motion === false ? 0 : 120; easing.type: Easing.InCubic }
                }
            }
            contentItem: ScrollView {
                id: scroll
                clip: true; contentWidth: availableWidth
                ColumnLayout {
                    id: content; width: scroll.availableWidth
                    ActionButton { colors: filters.colors; text: filters.labels.clear; onClicked: filters.clearTags() }
                    Repeater {
                        model: filters.groups
                        ColumnLayout {
                            required property var modelData
                            Label { text: parent.modelData.title; color: filters.colors.text; font.bold: true }
                            Repeater {
                                model: parent.modelData.tags
                                CheckBox {
                                    required property string modelData
                                    text: modelData
                                    checked: filters.selectedTags.indexOf(modelData) >= 0
                                    onToggled: filters.toggleTag(modelData, checked)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    component Picker: AppComboBox {
        Layout.fillWidth: true
        palette.text: filters.colors.text
        palette.window: filters.colors.content_panel
        palette.button: filters.colors.bg1
        palette.windowText: filters.colors.text
        palette.buttonText: filters.colors.text
        popup.popupType: Popup.Window
        popup.height: Math.min(count, 8) * 34 + popup.topPadding + popup.bottomPadding
        onActivated: filters.changed()
    }
    Label { text: filters.labels.version; color: filters.colors.muted }
    Picker { id: version; model: filters.versions }
    Label { text: filters.labels.loader; color: filters.colors.muted }
    Picker { id: loader; model: filters.loaders; enabled: filters.loaderEnabled }
}
