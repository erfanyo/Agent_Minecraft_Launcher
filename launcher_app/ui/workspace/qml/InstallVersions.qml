import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: page
    required property var colors
    required property var labels
    property var rows: []
    signal choose(int row)
    signal toggle(int row)
    function hit(x, y) {
        const p = view.contentItem.mapFromItem(page, x, y)
        return view.indexAt(p.x, p.y)
    }
    function bounds(i) {
        view.forceLayout()
        view.positionViewAtIndex(i, ListView.Contain)
        view.forceLayout()
        const item = view.itemAtIndex(i)
        return item ? item.mapToItem(page, 0, 0, item.width, item.height) : Qt.rect(0, 0, 0, 0)
    }
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true

    Label {
        Layout.fillWidth: true
        text: page.labels.title
        font.bold: true
        font.pixelSize: 20
        color: page.colors.text
        elide: Text.ElideRight
    }
    Label {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        text: page.labels.hint
        color: page.colors.muted
        font.pixelSize: 13
    }

    Rectangle {
        Layout.fillWidth: true
        Layout.fillHeight: true
        radius: 10
        color: page.colors.wallpaper_panel
        border.width: 1
        border.color: Qt.alpha(page.colors.btn_border, 0.8)
        clip: true

        ListView {
            id: view
            anchors.fill: parent
            anchors.margins: 6
            clip: true
            model: page.rows
            spacing: 2
            reuseItems: true
            activeFocusOnTab: true
            Keys.onReturnPressed: if (currentIndex >= 0) page.choose(currentIndex)
            Keys.onEnterPressed: if (currentIndex >= 0) page.choose(currentIndex)
            Keys.onRightPressed: if (currentIndex >= 0 && model[currentIndex].group && !model[currentIndex].open) page.toggle(currentIndex)
            Keys.onLeftPressed: if (currentIndex >= 0 && model[currentIndex].group && model[currentIndex].open) page.toggle(currentIndex)
            ScrollBar.vertical: ScrollBar {}

            delegate: Item {
                id: rowItem
                required property int index
                required property var modelData
                width: view.width - 4
                height: modelData.group ? 42 : 34

                readonly property color accent: page.colors.accent
                Rectangle {
                    anchors.fill: parent
                    radius: 8
                    color: modelData.selected ? Qt.alpha(page.colors.accent, 0.20)
                           : (rowMouse.containsMouse ? Qt.alpha(page.colors.accent, 0.08)
                           : (modelData.group ? Qt.alpha(page.colors.bg1, 0.55) : "transparent"))
                    border.width: modelData.selected ? 1 : 0
                    border.color: page.colors.accent
                    Behavior on color { ColorAnimation { duration: page.colors.motion === false ? 0 : 140 } }
                }

                MouseArea {
                    id: rowMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    acceptedButtons: Qt.LeftButton
                    propagateComposedEvents: true
                    onClicked: function(mouse) {
                        if (modelData.group && mouse.x < 36)
                            page.toggle(index)
                        else
                            page.choose(index)
                    }
                }

                // Expand/collapse chevron for group rows (smooth rotation)
                Item {
                    visible: modelData.group
                    x: 8
                    anchors.verticalCenter: parent.verticalCenter
                    width: 20
                    height: 20
                    property real angle: modelData.open ? 90 : 0
                    Canvas {
                        anchors.fill: parent
                        property real a: parent.angle
                        onAChanged: requestPaint()
                        Behavior on a { NumberAnimation { duration: page.colors.motion === false ? 0 : 160; easing.type: Easing.OutCubic } }
                        onPaint: {
                            const ctx = getContext("2d")
                            ctx.reset()
                            ctx.clearRect(0, 0, width, height)
                            ctx.save()
                            ctx.translate(width / 2, height / 2)
                            ctx.rotate(a * Math.PI / 180)
                            ctx.beginPath()
                            ctx.moveTo(-3, -4.5)
                            ctx.lineTo(4, 0)
                            ctx.lineTo(-3, 4.5)
                            ctx.closePath()
                            ctx.fillStyle = String(page.colors.accent)
                            ctx.fill()
                            ctx.restore()
                        }
                    }
                }

                Label {
                    x: modelData.group ? 36 : (36 + modelData.depth * 18 + 12)
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - x - rightLabel.width - 22
                    text: modelData.label
                    color: page.colors.text
                    font.pixelSize: modelData.group ? 14 : 13
                    font.bold: modelData.group === true
                    elide: Text.ElideRight
                }

                Rectangle {
                    visible: !modelData.group
                    x: 36 + (modelData.depth - 1) * 18 + 5
                    anchors.verticalCenter: parent.verticalCenter
                    width: 4
                    height: 4
                    radius: 2
                    color: page.colors.muted
                    opacity: 0.7
                }

                Label {
                    id: rightLabel
                    anchors.right: parent.right
                    anchors.rightMargin: 12
                    anchors.verticalCenter: parent.verticalCenter
                    text: modelData.group ? (modelData.chosenVersion ? modelData.chosenVersion + " ✓" : (modelData.recommended ? "推荐 " + modelData.recommended : "")) : modelData.month
                    color: modelData.group ? page.colors.accent : page.colors.muted
                    font.pixelSize: 12
                }
            }
        }
    }
}
