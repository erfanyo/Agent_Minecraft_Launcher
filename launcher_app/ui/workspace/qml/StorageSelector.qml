import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

Rectangle {
    id: bar
    required property var colors
    required property var labels
    property var paths: []
    property bool removable: false
    property var sections: []
    property int section: 0
    signal sectionRequested(int index)
    signal selected(string path)
    signal removeRequested()
    radius: 9
    color: colors.panel_bg
    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 4
        anchors.rightMargin: 4
        spacing: bar.width < 520 ? 3 : 7
        Repeater {
            model: bar.sections
            ActionButton {
                required property int index
                required property string modelData
                colors: bar.colors
                text: modelData
                selected: bar.section === index
                Accessible.checkable: true
                Accessible.checked: selected
                Layout.preferredHeight: 30
                Layout.preferredWidth: Math.min(implicitWidth, bar.width * 0.22)
                leftPadding: 5; rightPadding: 5
                background: Rectangle {
                    radius: 8
                    color: parent.selected ? Qt.alpha(bar.colors.accent, 0.25)
                          : parent.hovered ? Qt.alpha(bar.colors.accent, 0.12) : "transparent"
                    border.width: parent.visualFocus ? 2 : 0
                    border.color: bar.colors.accent
                    Behavior on color { ColorAnimation { duration: bar.colors.motion === false ? 0 : 180; easing.type: Easing.OutCubic } }
                }
                onClicked: bar.sectionRequested(index)
            }
        }
        Text {
            visible: bar.width >= 560
            text: bar.labels.caption
            color: bar.colors.muted
            verticalAlignment: Text.AlignVCenter
        }
        AppComboBox {
            id: picker
            objectName: "game_dir_combo"
            Layout.fillWidth: true
            Layout.minimumWidth: 44
            Layout.preferredHeight: 34
            Accessible.name: bar.labels.caption
            model: bar.paths
            textRole: "label"
            valueRole: "path"
            onModelChanged: currentIndex = 0
            onActivated: {
                const path = currentValue
                currentIndex = 0
                bar.selected(path)
            }
            palette.text: bar.colors.text
            palette.buttonText: bar.colors.text
            palette.window: bar.colors.content_panel
            palette.windowText: bar.colors.text
            palette.base: bar.colors.bg1
            background: Rectangle {
                radius: 8
                color: bar.colors.btn_bg
                border.color: picker.visualFocus || picker.hovered ? bar.colors.accent : bar.colors.btn_border
                antialiasing: true
            }
            contentItem: Text {
                leftPadding: 8; rightPadding: picker.indicator.width + 8
                text: picker.displayText
                color: bar.colors.text
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideMiddle
                textFormat: Text.PlainText
            }
            // The embedded Quick window is only as tall as this toolbar.
            // Size the detached list against the screen instead.
            popup.popupType: Popup.Window
            popup.enter: Transition {
                NumberAnimation { property: "opacity"; from: 0; to: 1; duration: bar.colors.motion ? 140 : 0 }
            }
            popup.exit: Transition {
                NumberAnimation { property: "opacity"; from: 1; to: 0; duration: bar.colors.motion ? 110 : 0 }
            }
            popup.height: Math.min(picker.popup.contentItem.implicitHeight, 360, Screen.desktopAvailableHeight * 0.6)
            delegate: ItemDelegate {
                required property var modelData
                required property int index
                width: picker.width
                implicitHeight: 30
                text: modelData.label
                highlighted: picker.highlightedIndex === index
                contentItem: Text {
                    text: parent.text
                    textFormat: Text.PlainText
                    color: bar.colors.text
                    wrapMode: Text.WrapAnywhere
                }
            }
        }
        ActionButton {
            colors: bar.colors
            text: bar.labels.remove
            Layout.preferredWidth: Math.min(implicitWidth, bar.width * 0.23)
            leftPadding: 5; rightPadding: 5
            enabled: bar.removable
            onClicked: bar.removeRequested()
            background: Rectangle {
                radius: 8
                color: bar.colors.bg1
                border.color: parent.visualFocus || parent.hovered ? bar.colors.accent : bar.colors.btn_border
            }
        }
    }
}
