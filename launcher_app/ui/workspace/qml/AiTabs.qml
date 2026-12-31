import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: bar
    ResourceBackdrop { surface: bar; colors: bar.colors; tint: bar.colors.chat_toolbar }
    required property var colors
    required property var labels
    property bool floating: false
    property bool dockDragEnabled: false
    property int current: 0
    property string dragTip: ""
    property bool touchDrag: false
    property bool focusMode: false
    signal dragStarted(point position)
    signal dragMoved(point position)
    signal dragFinished()
    signal dragCancelled()
    signal attachRequested()

    component NavButton: ActionButton {
        colors: bar.colors
        captionFontSize: 12
        captionHorizontalPadding: 7
        Layout.fillHeight: true
    }

    MouseArea {
        anchors.fill: parent
        enabled: bar.floating || bar.dockDragEnabled
        preventStealing: true
        cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
        onPressed: mouse => {
            bar.touchDrag = mouse.source !== 0
            bar.dragStarted(mapToGlobal(mouse.x, mouse.y))
        }
        onPositionChanged: mouse => { if (pressed) bar.dragMoved(mapToGlobal(mouse.x, mouse.y)) }
        onReleased: bar.dragFinished()
        onCanceled: bar.dragCancelled()
        onDoubleClicked: { bar.dragCancelled(); bar.attachRequested() }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 6
        anchors.rightMargin: 4
        anchors.topMargin: 3
        anchors.bottomMargin: 3
        spacing: 0
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 3
            NavButton {
                objectName: "aiTab"
                text: "AI"
                selected: bar.current !== 2
            }
            NavButton {
                objectName: "tasks"
                text: bar.labels.tasks
                selected: bar.current === 2
                visible: true
            }
            NavButton {
                objectName: "mode"
                text: bar.labels.mode
                visible: !bar.focusMode
            }
            Text {
                objectName: "dragHandle"
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: bar.floating || bar.dockDragEnabled ? 20 : 0
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                text: bar.floating || bar.dockDragEnabled ? "⠿" : ""
                color: bar.colors.muted
                MouseArea {
                    id: grip
                    anchors.fill: parent
                    enabled: bar.floating || bar.dockDragEnabled
                    preventStealing: true
                    cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                    AppToolTip {
                        visible: bar.floating && parent.containsMouse && bar.dragTip.length > 0
                        text: bar.dragTip
                    }
                    onPressed: mouse => {
                        bar.touchDrag = mouse.source !== 0
                        bar.dragStarted(mapToGlobal(mouse.x, mouse.y))
                    }
                    onPositionChanged: mouse => { if (pressed) bar.dragMoved(mapToGlobal(mouse.x, mouse.y)) }
                    onReleased: bar.dragFinished()
                    onCanceled: bar.dragCancelled()
                    onDoubleClicked: { bar.dragCancelled(); bar.attachRequested() }
                }
            }
            ActionButton {
                objectName: "focusReturn"
                Layout.fillHeight: true
                colors: bar.colors
                captionFontSize: 12
                captionHorizontalPadding: 10
                visible: bar.focusMode
                text: bar.labels.back
            }
            WindowControls {
                objectName: "windowActions"
                visible: !bar.focusMode
                actions: ["close"]
                colors: bar.colors
                labels: bar.labels
                trafficLights: false
                buttonSize: 24
            }
        }
        RowLayout {
            id: aiSubNav
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 2
            visible: bar.current !== 2
            NavButton { objectName: "chat"; text: bar.labels.chat; selected: bar.current === 0 || bar.current === 5 }
            NavButton { objectName: "windowArchive"; text: bar.labels.archive; selected: bar.current === 1 }
            NavButton {
                objectName: "skills"
                text: bar.labels.skills
                selected: bar.current === 3
                tipText: bar.labels.skillsTip
            }
            Item { Layout.fillWidth: true }
        }
    }
}
