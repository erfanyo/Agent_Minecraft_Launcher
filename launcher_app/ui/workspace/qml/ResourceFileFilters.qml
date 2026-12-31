import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

GridLayout {
    id: filters
    ResourceBackdrop { surface: filters; colors: filters.colors; visible: filters.showBackdrop }
    required property var colors
    property bool showBackdrop: true
    required property var labels
    property var loaderLabels: [labels.all]
    property var versionLabels: [labels.all]
    property bool hasLoaders: false
    property alias loaderIndex: loader.currentIndex
    property alias versionIndex: version.currentIndex
    signal changed()
    columns: 2
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    component FilterPicker: AppComboBox {
        Layout.fillWidth: true
        palette.text: filters.colors.text
        palette.buttonText: filters.colors.text
        palette.button: filters.colors.bg1
        palette.base: filters.colors.bg1
        palette.window: filters.colors.content_panel
        palette.windowText: filters.colors.text
        popup.objectName: objectName + "Popup"
        popup.popupType: Popup.Window
        popup.height: Math.min(8, count) * 30 + popup.topPadding + popup.bottomPadding
        onActivated: filters.changed()
    }
    Label { text: filters.labels.loader; color: filters.colors.muted }
    FilterPicker { id: loader; enabled: filters.hasLoaders; model: filters.loaderLabels }
    Label { text: filters.labels.version; color: filters.colors.muted }
    FilterPicker { id: version; objectName: "fileVersionPicker"; model: filters.versionLabels }
}
