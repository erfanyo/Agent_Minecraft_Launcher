import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Dialogs
SettingsPage {
    id: page
    required property bool serverMode
    property var entries: []
    property string format: serverMode ? "server" : "mrpack"
    property string message
    property string output
    property bool includeLauncher
    property bool confirmPending: false
    property string confirmMessage: ""
    signal check(string path, bool checked)
    signal expand(string path)
    signal checkAll(bool checked)
    signal destination(url file)
    signal start()
    signal confirmExport()
    signal cancelExport()

    SettingsPage.PreferenceSwitch {
        visible: !page.serverMode
        colors: page.colors
        text: "带上启动器（两层压缩包）"
        onToggled: page.includeLauncher = checked
    }

    RowLayout {
        visible: !page.serverMode
        Layout.fillWidth: true
        spacing: 12

        Label {
            text: "导出格式"
            color: page.colors.text
            font.pixelSize: 14
            font.weight: Font.Medium
            Layout.alignment: Qt.AlignVCenter
        }

        AppComboBox {
            id: formatCombo
            objectName: "formatComboBox"
            Layout.fillWidth: true
            Layout.minimumWidth: 240
            implicitHeight: 38
            model: ["Modrinth .mrpack", "CurseForge .zip", "扁平 .zip"]
            currentIndex: ["mrpack", "curseforge", "zip"].indexOf(page.format)
            onActivated: page.format = ["mrpack", "curseforge", "zip"][currentIndex]

            contentItem: Text {
                text: formatCombo.displayText
                font.pixelSize: 14
                color: formatCombo.palette.buttonText
                verticalAlignment: Text.AlignVCenter
                leftPadding: 12
                rightPadding: 28
                elide: Text.ElideNone
            }

            delegate: ItemDelegate {
                id: formatOption
                objectName: "formatOptionDelegate"
                required property var modelData
                required property int index
                width: ListView.view.width
                implicitHeight: 42
                leftPadding: 14
                rightPadding: 14
                topPadding: 8
                bottomPadding: 8
                text: String(modelData)
                font.pixelSize: 14
                font.weight: formatCombo.currentIndex === index ? Font.DemiBold : Font.Normal
                palette.text: formatCombo.palette.buttonText
                highlighted: formatCombo.highlightedIndex === index
                hoverEnabled: formatCombo.hoverEnabled
                contentItem: Text {
                    text: formatOption.text
                    font: formatOption.font
                    color: formatOption.palette.text
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideNone
                }
                background: Rectangle {
                    anchors.fill: parent
                    anchors.leftMargin: 3
                    anchors.rightMargin: 3
                    anchors.topMargin: 1
                    anchors.bottomMargin: 1
                    radius: 6
                    color: formatOption.highlighted || formatOption.hovered
                           ? Qt.alpha(formatCombo.palette.highlight, 0.16) : "transparent"
                }
            }

            popup.width: Math.max(formatCombo.width, 360)
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 8

        Label {
            Layout.fillWidth: true
            text: "选择导出文件。存档与日志默认不勾选。"
            color: page.colors.muted
            font.pixelSize: 13
            wrapMode: Text.Wrap
            Layout.alignment: Qt.AlignVCenter
        }
        ActionButton {
            colors: page.colors
            text: "全选"
            implicitHeight: 30
            captionFontSize: 13
            captionHorizontalPadding: 12
            onClicked: page.checkAll(true)
        }
        ActionButton {
            colors: page.colors
            text: "全不选"
            implicitHeight: 30
            captionFontSize: 13
            captionHorizontalPadding: 12
            onClicked: page.checkAll(false)
        }
    }

    Rectangle {
        id: treeCard
        objectName: "packTreeCard"
        Layout.fillWidth: true
        Layout.preferredHeight: Math.max(230, Math.min(360, page.height - 370))
        radius: 10
        color: page.colors.bg1
        border.width: 1
        border.color: page.colors.panel_border
        clip: true

        ListView {
            id: entryList
            objectName: "entryList"
            anchors.fill: parent
            anchors.leftMargin: 6
            anchors.rightMargin: 6
            anchors.topMargin: 4
            anchors.bottomMargin: 4
            clip: true
            spacing: 0
            model: page.entries
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

            delegate: Item {
                id: entryRow
                objectName: "entryDelegate"
                required property var modelData
                required property int index
                width: ListView.view.width
                height: 32
                enabled: modelData.allowed

                // Geometry: root trunk x=5, arrow centers x=31, 57, 83...,
                // item content starts at itemLeft = 22 + depth*26.
                readonly property int itemLeft: 22 + modelData.depth * 26

                HoverHandler { id: rowHover }
                Rectangle {
                    anchors.fill: parent
                    anchors.leftMargin: 2
                    anchors.rightMargin: 2
                    radius: 6
                    color: rowHover.hovered && entryRow.modelData.allowed
                           ? Qt.alpha(page.colors.accent, 0.10) : "transparent"
                    z: 0
                }

                Canvas {
                    id: treeLines
                    objectName: "treeLineCanvas"
                    anchors.fill: parent
                    z: 1
                    property int rowDepth: entryRow.modelData.depth
                    property color lineColor: page.colors.muted
                    onRowDepthChanged: requestPaint()
                    onWidthChanged: requestPaint()
                    onHeightChanged: requestPaint()
                    onLineColorChanged: requestPaint()

                    onPaint: {
                        const ctx = getContext("2d")
                        ctx.reset()
                        ctx.clearRect(0, 0, width, height)
                        ctx.strokeStyle = lineColor
                        ctx.globalAlpha = 0.62
                        ctx.lineWidth = 1
                        ctx.setLineDash([2, 2])
                        // Vertical dashed trunks: root trunk plus every ancestor
                        // branch line, so deeper levels get one more vertical line.
                        for (let i = 0; i <= rowDepth; ++i) {
                            const vx = Math.round(5 + i * 26) + 0.5
                            ctx.beginPath()
                            ctx.moveTo(vx, 0)
                            ctx.lineTo(vx, height)
                            ctx.stroke()
                        }
                        // Short horizontal dashed branch from the parent trunk
                        // to this row, showing it belongs under that directory.
                        const parentX = Math.round(5 + rowDepth * 26) + 0.5
                        const branchEnd = 20 + rowDepth * 26
                        const hy = Math.round(height / 2) + 0.5
                        ctx.beginPath()
                        ctx.moveTo(parentX, hy)
                        ctx.lineTo(branchEnd, hy)
                        ctx.stroke()
                        ctx.setLineDash([])
                    }
                }

                RowLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    height: parent.height
                    spacing: 4
                    z: 2

                    Item {
                        Layout.preferredWidth: entryRow.itemLeft
                        Layout.preferredHeight: 1
                    }

                    Item {
                        id: arrowBox
                        objectName: "expandArrow"
                        Layout.preferredWidth: 18
                        Layout.preferredHeight: 18
                        Layout.alignment: Qt.AlignVCenter
                        property bool folder: entryRow.modelData.folder
                        property real angle: entryRow.modelData.open ? 90 : 0

                        Canvas {
                            id: arrowCanvas
                            anchors.fill: parent
                            property real angle: arrowBox.angle
                            property bool folder: arrowBox.folder
                            onAngleChanged: requestPaint()
                            onFolderChanged: requestPaint()
                            Behavior on angle {
                                NumberAnimation {
                                    duration: page.colors.motion === false ? 0 : 160
                                    easing.type: Easing.OutCubic
                                }
                            }
                            onPaint: {
                                const ctx = getContext("2d")
                                ctx.reset()
                                ctx.clearRect(0, 0, width, height)
                                if (!folder) {
                                    ctx.fillStyle = String(page.colors.muted)
                                    ctx.globalAlpha = 0.75
                                    ctx.beginPath()
                                    ctx.arc(width / 2, height / 2, 1.8, 0, Math.PI * 2)
                                    ctx.fill()
                                    return
                                }
                                ctx.save()
                                ctx.translate(width / 2, height / 2)
                                ctx.rotate(angle * Math.PI / 180)
                                ctx.beginPath()
                                ctx.moveTo(-3.2, -5)
                                ctx.lineTo(4.8, 0)
                                ctx.lineTo(-3.2, 5)
                                ctx.closePath()
                                ctx.fillStyle = String(arrowHover.hovered ? page.colors.accent : page.colors.text)
                                ctx.fill()
                                ctx.restore()
                            }
                            HoverHandler { id: arrowHover }
                        }

                        TapHandler {
                            enabled: entryRow.modelData.folder
                            cursorShape: Qt.PointingHandCursor
                            onTapped: page.expand(entryRow.modelData.path)
                        }
                    }

                    Label {
                        objectName: "entryLabel"
                        Layout.fillWidth: true
                        Layout.leftMargin: 4
                        text: entryRow.modelData.label
                        color: entryRow.modelData.allowed ? page.colors.text : page.colors.muted
                        font.pixelSize: 13
                        font.weight: entryRow.modelData.folder ? Font.DemiBold : Font.Normal
                        elide: Text.ElideMiddle
                        verticalAlignment: Text.AlignVCenter

                        TapHandler {
                            enabled: entryRow.modelData.allowed
                            cursorShape: Qt.PointingHandCursor
                            onTapped: page.check(entryRow.modelData.path, !entryRow.modelData.checked)
                        }
                    }

                    CheckBox {
                        id: entryCheck
                        objectName: "entryCheckBox"
                        Layout.preferredWidth: 28
                        Layout.preferredHeight: 28
                        Layout.rightMargin: 6
                        text: ""
                        contentItem: Item {}
                        checked: entryRow.modelData.checked
                        enabled: entryRow.modelData.allowed
                        onClicked: page.check(entryRow.modelData.path, checked)

                        indicator: Rectangle {
                            x: (entryCheck.width - width) / 2
                            y: (entryCheck.height - height) / 2
                            width: 18
                            height: 18
                            radius: 4
                            color: entryCheck.checked ? page.colors.accent_bg : page.colors.bg1
                            border.width: 1
                            border.color: entryCheck.checked ? page.colors.accent : page.colors.muted
                            opacity: entryCheck.enabled ? 1 : 0.5

                            Canvas {
                                anchors.fill: parent
                                property bool isChecked: entryCheck.checked
                                onIsCheckedChanged: requestPaint()
                                onPaint: {
                                    if (!isChecked)
                                        return
                                    const ctx = getContext("2d")
                                    ctx.reset()
                                    ctx.strokeStyle = "#ffffff"
                                    ctx.lineWidth = 2
                                    ctx.lineCap = "round"
                                    ctx.lineJoin = "round"
                                    ctx.beginPath()
                                    ctx.moveTo(4.5, 9.5)
                                    ctx.lineTo(8, 13)
                                    ctx.lineTo(13.5, 5.5)
                                    ctx.stroke()
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 8
        AppTextField {
            Layout.fillWidth: true
            placeholderText: "导出到…"
            text: page.output
            onTextEdited: page.output = text
        }
        ActionButton { colors: page.colors; text: "浏览…"; onClicked: chooser.open() }
    }

    FileDialog {
        id: chooser
        fileMode: FileDialog.SaveFile
        defaultSuffix: page.format === "mrpack" ? "mrpack" : "zip"
        nameFilters: ["整合包 (*." + defaultSuffix + ")"]
        onAccepted: page.destination(selectedFile)
    }

    Label {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
        color: page.colors.text
        text: page.message
    }

    InlineConfirm {
        objectName: "exportConfirm"
        visible: page.confirmPending
        colors: page.colors
        prompt: page.confirmMessage
        confirmText: "继续导出"
        cancelText: "取消"
        confirmObjectName: "exportConfirmYes"
        cancelObjectName: "exportConfirmCancel"
        onConfirmed: {
            page.confirmPending = false
            page.confirmExport()
        }
        onCancelled: {
            page.confirmPending = false
            page.cancelExport()
        }
    }

    RowLayout {
        Layout.fillWidth: true
        Item { Layout.fillWidth: true }
        ActionButton { colors: page.colors; text: "开始导出"; primary: true; onClicked: page.start() }
    }
}
