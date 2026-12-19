import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: panel
    required property var colors
    required property var labels
    required property var parts
    required property var editable
    required property var shown
    property int atlasZoom: 100
    property int previewZoom: 100
    signal partChosen(bool display, int index, bool enabled)
    signal columnChosen(bool display)
    signal gridChosen(bool enabled)
    signal guidesChosen(bool enabled)
    signal identifyRequested()
    signal atlasZoomChosen(int percent)
    signal previewZoomChosen(int percent)
    spacing: 2

    component Header: ToolButton {
        implicitHeight: 28
        required property bool displayColumn
        palette.button: panel.colors.btn_bg
        text: displayColumn ? panel.labels.show : panel.labels.edit
        palette.buttonText: panel.colors.text
        Layout.preferredWidth: Math.max(implicitWidth, 48)
        onClicked: panel.columnChosen(displayColumn)
    }
    RowLayout {
        Layout.fillWidth: true
        Item { Layout.fillWidth: true }
        Header { id: edit; displayColumn: false }
        Header { id: show; displayColumn: true }
    }
    Repeater {
        model: panel.parts
        RowLayout {
            required property int index
            required property string modelData
            id: partRow
            Layout.fillWidth: true
            Label { text: partRow.modelData; color: panel.colors.text; Layout.fillWidth: true }
            component PartSwitch: SettingsPage.PreferenceSwitch {
                Layout.fillWidth: false
                colors: panel.colors
                implicitHeight: 25
                required property bool displayColumn
                objectName: (displayColumn ? "showPart" : "editPart") + partRow.index
                Layout.preferredWidth: displayColumn ? show.width : edit.width
                checked: (displayColumn ? panel.shown : panel.editable)[partRow.index]
                Accessible.name: (displayColumn ? panel.labels.show : panel.labels.edit) + " · " + partRow.modelData
                onToggled: panel.partChosen(displayColumn, partRow.index, checked)
            }
            PartSwitch { displayColumn: false }
            PartSwitch { displayColumn: true }
        }
    }
    SettingsPage.PreferenceSwitch {
        Layout.fillWidth: false
        colors: panel.colors
        implicitHeight: 26
        text: panel.labels.grid
        palette.windowText: panel.colors.text
        onToggled: panel.gridChosen(checked)
    }
    SettingsPage.PreferenceSwitch {
        Layout.fillWidth: false
        colors: panel.colors
        implicitHeight: 26
        text: panel.labels.guides
        palette.windowText: panel.colors.text
        checked: true
        onToggled: panel.guidesChosen(checked)
    }
    Button {
        implicitHeight: 28
        text: panel.labels.identify
        Layout.fillWidth: true
        palette.button: panel.colors.btn_bg
        palette.buttonText: panel.colors.text
        onClicked: panel.identifyRequested()
    }
    Label { text: panel.labels.atlas + "  " + panel.atlasZoom + "%"; color: panel.colors.text }
    Slider {
        implicitHeight: 22
        objectName: "atlasSlider"
        Accessible.name: panel.labels.atlas
        Layout.fillWidth: true
        from: 100; to: 800; stepSize: 1; value: panel.atlasZoom
        onMoved: panel.atlasZoomChosen(Math.round(value))
    }
    Label { text: panel.labels.preview + "  " + panel.previewZoom + "%"; color: panel.colors.text }
    Slider {
        implicitHeight: 22
        objectName: "previewSlider"
        Accessible.name: panel.labels.preview
        Layout.fillWidth: true
        from: 40; to: 600; stepSize: 1; value: panel.previewZoom
        onMoved: panel.previewZoomChosen(Math.round(value))
    }
}
