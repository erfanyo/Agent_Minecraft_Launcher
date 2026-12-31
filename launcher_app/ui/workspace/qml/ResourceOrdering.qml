import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

RowLayout {
    id: filters
    ResourceBackdrop { surface: filters; colors: filters.colors; visible: filters.showBackdrop }
    required property var colors
    property bool showBackdrop: true
    required property var labels
    required property var sources
    required property var orders
    property alias sourceIndex: source.currentIndex
    property alias sortIndex: sort.currentIndex
    signal clearFilters()
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    component Picker: AppComboBox {
        palette.text: filters.colors.text
        palette.buttonText: filters.colors.text
        palette.button: filters.colors.bg1
        palette.base: filters.colors.bg1
        palette.window: filters.colors.content_panel
        palette.windowText: filters.colors.text
        textRole: "label"
        Layout.fillWidth: true
    }
    Label { text: filters.labels.source; color: filters.colors.muted }
    Picker { id: source; model: filters.sources }
    Label { text: filters.labels.sort; color: filters.colors.muted }
    Picker { id: sort; model: filters.orders }
    ActionButton { colors: filters.colors; text: filters.labels.clear; onClicked: filters.clearFilters() }
}
