import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: root
    required property var colors
    required property var labels
    property bool expanded: false
    property string summaryText: ""
    property string detailText: ""
    property string usageText: ""
    property string basisText: ""
    property var samples: []
    property bool stopAiVisible: false
    property bool reliefVisible: false
    property bool exitVisible: false
    property bool controlsEnabled: true
    property bool ignoreChecked: false
    property bool exitChecked: false
    property string reliefHint: ""
    readonly property string expandText: expanded ? labels.collapseDetails : labels.expandDetails
    signal expandToggled(bool expanded)
    signal collapseRequested()
    signal moveRequested()
    signal actionRequested(string action)
    signal exitToggled(bool checked)
    implicitHeight: headerRow.implicitHeight + summaryLabel.implicitHeight
                    + detailLabel.implicitHeight + actionFlow.implicitHeight
                    + (expanded ? details.implicitHeight + layout.spacing : 0)
                    + layout.spacing * 3 + 16

    Rectangle {
        anchors.fill: parent
        z: -1
        radius: 12
        color: root.colors.wallpaper_panel
        border.width: 1
        border.color: root.colors.panel_border
    }

    component CompanionCheckBox: CheckBox {
        id: checkBox
        Layout.fillWidth: true
        spacing: 8
        contentItem: Text {
            text: checkBox.text
            font: checkBox.font
            color: root.colors.text
            leftPadding: checkBox.indicator.width + checkBox.spacing
            wrapMode: Text.Wrap
            verticalAlignment: Text.AlignVCenter
            textFormat: Text.PlainText
        }
        indicator: Rectangle {
            implicitWidth: 18
            implicitHeight: 18
            x: checkBox.leftPadding
            y: checkBox.topPadding + 3
            radius: 4
            color: checkBox.checked ? root.colors.accent_bg : "transparent"
            border.color: checkBox.checked ? root.colors.accent : root.colors.btn_border
            Text {
                anchors.centerIn: parent
                visible: checkBox.checked
                text: "✓"
                color: "white"
                font.bold: true
            }
        }
    }

    ColumnLayout {
        id: layout
        anchors.fill: parent
        anchors.margins: 12
        anchors.topMargin: 8
        anchors.bottomMargin: 8
        spacing: 6

        RowLayout {
            id: headerRow
            Layout.fillWidth: true
            spacing: 4
            DragHandler {
                target: null
                onActiveChanged: if (active) root.moveRequested()
            }
            Label {
                Layout.fillWidth: true
                text: root.labels.title
                color: root.colors.text
                font.bold: true
                elide: Text.ElideRight
                textFormat: Text.PlainText
            }
            ActionButton {
                objectName: "memoryExpandButton"
                colors: root.colors
                text: root.expandText
                onClicked: root.expandToggled(!root.expanded)
            }
            ActionButton {
                objectName: "memoryCollapseButton"
                colors: root.colors
                text: root.labels.collapse
                onClicked: root.collapseRequested()
            }
        }

        Label {
            id: summaryLabel
            Layout.fillWidth: true
            text: root.summaryText
            color: root.colors.text
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
        }
        Label {
            id: detailLabel
            Layout.fillWidth: true
            text: root.detailText
            color: root.colors.text
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
        }

        Flow {
            id: actionFlow
            Layout.fillWidth: true
            Layout.preferredHeight: implicitHeight
            spacing: 4
            ActionButton {
                objectName: "memoryStopAiButton"
                colors: root.colors
                text: root.labels.stopAi
                visible: root.stopAiVisible
                enabled: root.controlsEnabled
                onClicked: root.actionRequested("stop-ai")
            }
            ActionButton {
                objectName: "memoryRefreshButton"
                colors: root.colors
                text: root.labels.refresh
                enabled: root.controlsEnabled
                onClicked: root.actionRequested("refresh")
            }
            ActionButton {
                objectName: "memoryReliefButton"
                colors: root.colors
                text: root.labels.relief
                visible: root.reliefVisible
                enabled: root.controlsEnabled
                ToolTip.text: root.reliefHint
                ToolTip.visible: hovered && !!root.reliefHint
                onClicked: root.actionRequested("relief")
            }
            ActionButton {
                objectName: "memoryDismissButton"
                colors: root.colors
                text: root.labels.dismiss
                enabled: root.controlsEnabled
                onClicked: root.actionRequested("dismiss")
            }
        }

        ColumnLayout {
            id: details
            Layout.fillWidth: true
            visible: root.expanded
            clip: true
            spacing: 6
            implicitHeight: usageLabel.implicitHeight + ignoreCheck.implicitHeight
                            + basisLabel.implicitHeight + trend.implicitHeight + spacing * 3
                            + (exitCheck.visible ? exitCheck.implicitHeight + spacing : 0)
            Label {
                id: usageLabel
                Layout.fillWidth: true
                text: root.usageText
                color: root.colors.text
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
            }
            CompanionCheckBox {
                id: exitCheck
                objectName: "memoryExitCheck"
                visible: root.exitVisible
                text: root.labels.exitWhenReady
                checked: root.exitChecked
                onToggled: {
                    root.exitChecked = checked
                    root.exitToggled(checked)
                }
            }
            CompanionCheckBox {
                id: ignoreCheck
                objectName: "memoryIgnoreCheck"
                text: root.labels.ignoreFuture
                checked: root.ignoreChecked
                onToggled: root.ignoreChecked = checked
            }
            Label {
                id: basisLabel
                Layout.fillWidth: true
                text: root.basisText
                color: root.colors.muted
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
            }
            Canvas {
                id: trend
                Layout.fillWidth: true
                Layout.preferredHeight: 64
                implicitHeight: 64
                Connections {
                    target: root
                    function onSamplesChanged() { trend.requestPaint() }
                }
                onWidthChanged: requestPaint()
                onHeightChanged: requestPaint()
                onPaint: {
                    const ctx = getContext("2d")
                    ctx.reset()
                    ctx.clearRect(0, 0, width, height)
                    const values = root.samples || []
                    const valid = values.filter(value => value !== null && value !== undefined && Number.isFinite(value))
                    ctx.font = "12px sans-serif"
                    if (!valid.length) {
                        ctx.fillStyle = root.colors.muted
                        ctx.textAlign = "center"
                        ctx.textBaseline = "middle"
                        ctx.fillText(root.labels.waitingSamples, width / 2, height / 2)
                        return
                    }
                    const low = Math.min.apply(null, valid)
                    const high = Math.max.apply(null, valid)
                    ctx.fillStyle = root.colors.muted
                    ctx.textAlign = "left"
                    ctx.textBaseline = "alphabetic"
                    ctx.fillText(root.labels.trendTitle + " · " + low.toFixed(1) + "–" + high.toFixed(1) + " GB", 4, 14)
                    ctx.strokeStyle = root.colors.accent
                    ctx.lineWidth = 2
                    ctx.lineJoin = "round"
                    ctx.lineCap = "round"
                    let connected = false
                    ctx.beginPath()
                    for (let index = 0; index < values.length; ++index) {
                        const value = values[index]
                        if (value === null || value === undefined || !Number.isFinite(value)) {
                            connected = false
                            continue
                        }
                        const x = 4 + index / 59 * Math.max(1, width - 8)
                        const y = 56 - (value - low) / Math.max(0.25, high - low) * 32
                        if (connected)
                            ctx.lineTo(x, y)
                        else
                            ctx.moveTo(x, y)
                        connected = true
                    }
                    ctx.stroke()
                }
            }
        }
    }
}
