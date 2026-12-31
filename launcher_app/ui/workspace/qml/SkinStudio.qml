import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Dialogs as Dialogs

Flickable {
    id: page
    required property var colors
    required property var config
    palette.window: colors.bg1
    palette.base: colors.bg1
    palette.button: colors.btn_bg
    palette.buttonText: colors.text
    palette.text: colors.text
    palette.windowText: colors.text
    palette.highlight: colors.accent_bg
    palette.highlightedText: "white"
    palette.accent: colors.accent
    property string statusText: config.labels.hint
    property string notice: ""
    property var thumbnails: []
    signal action(string key)
    signal desktopColor(color value)
    Shortcut { sequence: StandardKey.Undo; onActivated: page.action("undo") }
    Shortcut { sequence: StandardKey.Redo; onActivated: page.action("redo") }
    Shortcut { sequences: ["Esc"]; onActivated: page.action("back") }
    function pickDesktopColor() { colorDialog.open() }
    Dialogs.ColorDialog { id: colorDialog; onAccepted: page.desktopColor(selectedColor) }
    ScrollBar.vertical: ScrollBar {}
    ScrollBar.horizontal: ScrollBar {}
    boundsBehavior: Flickable.StopAtBounds
    clip: true
    contentWidth: Math.max(width, tools.implicitWidth + 24, 960)
    contentHeight: Math.max(height, Math.max(420, regions.implicitHeight + 106) + tools.implicitHeight + (guide.visible ? guide.implicitHeight : 0) + actions.implicitHeight + footer.implicitHeight + 46)
    component Action: Button {
        id: actionBtn
        required property string key
        objectName: key
        text: page.config.labels[key]
        implicitHeight: 34
        leftPadding: 12
        rightPadding: 12
        palette.buttonText: page.colors.text
        contentItem: Text {
            text: actionBtn.text
            font.pixelSize: 13
            color: actionBtn.highlighted ? "#ffffff" : page.colors.text
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }
        background: Rectangle {
            radius: 8
            color: actionBtn.highlighted ? page.colors.accent_bg
                  : actionBtn.down ? Qt.alpha(page.colors.accent, 0.22)
                  : actionBtn.hovered ? Qt.alpha(page.colors.accent, 0.14) : Qt.alpha(page.colors.btn_bg, 0.92)
            border.width: 1
            border.color: actionBtn.highlighted ? page.colors.accent : Qt.alpha(page.colors.btn_border, 0.75)
            Behavior on color { ColorAnimation { duration: page.colors.motion === false ? 0 : 120 } }
        }
        Keys.onReturnPressed: clicked()
        onClicked: page.action(key)
    }
    Rectangle {
        z: -1
        width: page.contentWidth
        height: page.contentHeight
        readonly property color base: page.colors.bg1
        color: Qt.rgba(base.r, base.g, base.b, 1)
    }
    component StudioSplit: SplitView {
        background: Rectangle { color: page.colors.panel_bg; radius: 9 }
        handle: Rectangle {
            implicitWidth: 6
            color: SplitHandle.pressed ? page.colors.accent : SplitHandle.hovered ? page.colors.muted : page.colors.panel_border
        }
    }
    ColumnLayout {
        id: body
        x: 8; y: 8
        width: page.contentWidth - 16
        height: page.contentHeight - 16
        SkinToolbar { id: tools; objectName: "tools"; colors: page.colors; labels: page.config.tools; Layout.fillWidth: true }
        SkinGuide {
            id: guide; objectName: "guide"; colors: page.colors; steps: page.config.steps; labels: page.config.guide
            Layout.fillWidth: true; visible: page.config.firstVisit
        }
        StudioSplit {
            Layout.fillWidth: true; Layout.fillHeight: true
            Layout.minimumHeight: Math.max(420, regions.implicitHeight + 106)
            ColumnLayout {
                SplitView.preferredWidth: 138; SplitView.minimumWidth: 124
                Action {
                    key: "swatch"
                    Layout.fillWidth: true
                    contentItem: Row {
                        spacing: 6
                        Rectangle {
                            width: 16; height: 16; radius: 3
                            anchors.verticalCenter: parent.verticalCenter
                            color: palettePanel.selectedColor
                            border.color: page.colors.panel_border
                        }
                        Label { text: page.config.labels.swatch; color: page.colors.text; anchors.verticalCenter: parent.verticalCenter }
                    }
                }
                SkinPalette { id: palettePanel; objectName: "palette"; colors: page.colors; Layout.fillWidth: true; Layout.preferredHeight: 174 }
                Action { key: "dropper"; highlighted: tools.tool === "pick"; Layout.fillWidth: true }
                Action { key: "screen"; Layout.fillWidth: true }
                Item { Layout.fillHeight: true }
            }
            Item {
                id: primary; objectName: "primary"; SplitView.minimumWidth: 200; SplitView.fillWidth: true
                Item { objectName: "modelSlot"; anchors.fill: parent; visible: tools.paintMode === "model" }
                Item {
                    objectName: "atlasSlot"
                    parent: tools.paintMode === "model" ? secondary : primary
                    anchors.fill: parent
                    enabled: tools.paintMode !== "model"
                }
            }
            ColumnLayout {
                SplitView.preferredWidth: Math.max(174, regions.implicitWidth)
                SplitView.minimumWidth: regions.implicitWidth
                SkinRegionControls {
                    id: regions; objectName: "regions"; colors: page.colors; labels: page.config.regions
                    parts: page.config.parts; editable: parts.map(() => true); shown: parts.map(() => true)
                    Layout.fillWidth: true
                }
                Item { objectName: "overviewSlot"; Layout.preferredWidth: 100; Layout.preferredHeight: 100; Layout.alignment: Qt.AlignHCenter }
                Item { Layout.fillHeight: true }
            }
            ColumnLayout {
                SplitView.preferredWidth: 320; SplitView.minimumWidth: Math.max(240, options.implicitWidth)
                SkinPreviewControls { id: options; objectName: "options"; colors: page.colors; labels: page.config.preview; lookupAnchor: lookupBtn; Layout.fillWidth: true }
                StudioSplit {
                    Layout.fillWidth: true; Layout.fillHeight: true
                    Item { objectName: "previewSlot"; SplitView.fillWidth: true }
                    Item { objectName: "comparisonSlot"; visible: options.sourceIndex === 2; SplitView.preferredWidth: parent ? parent.width / 2 : 100 }
                }
                Item { id: secondary; objectName: "secondary"; visible: tools.paintMode === "model"; Layout.fillWidth: true; Layout.fillHeight: true }
                Row {
                    Repeater {
                        model: page.thumbnails
                        Image { required property string modelData; width: 76; height: 76; source: modelData; fillMode: Image.PreserveAspectFit }
                    }
                }
            }
        }
        Flow {
            id: actions
            Layout.fillWidth: true; Layout.preferredHeight: implicitHeight; spacing: 4
            SkinImport {
                objectName: "import"; colors: page.colors; labels: page.config.importLabels
                presets: page.config.presets; defaultExport: page.config.defaultExport
            }
            Action { id: lookupBtn; key: "lookup" }
            Action { key: "copy"; enabled: options.sourceIndex > 0 }
            Action { key: "backPreview"; enabled: options.sourceIndex > 0 }
            Action { key: "references" }
            Action { key: "clearRefs"; enabled: page.thumbnails.length > 0 }
        }
        RowLayout {
            id: footer
            Layout.fillWidth: true
            Label { text: page.notice || page.statusText; color: page.colors.text; wrapMode: Text.Wrap; Layout.fillWidth: true }
            Action { key: "replay" }
            Action { key: "exportPng" }
            Action { key: "publish" }
            Item { Layout.preferredWidth: 48 }
        }
    }
}
