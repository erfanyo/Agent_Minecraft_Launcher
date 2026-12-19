import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

Rectangle {
    id: page
    required property var colors
    required property string heading
    required property string latest
    required property string hint
    required property var categories
    property bool showHint: true
    signal chosen(int route)
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    radius: 14
    color: colors.wallpaper_panel
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: page.width > 480 ? 20 : 10
        spacing: 8
        Text {
            Layout.fillWidth: true; text: page.heading
            color: page.colors.text; font.pixelSize: 23; font.weight: Font.DemiBold
            elide: Text.ElideRight
        }
        Text {
            Layout.fillWidth: true; text: page.latest
            color: page.colors.text; font.pixelSize: 14; wrapMode: Text.WordWrap
        }
        Text {
            Layout.fillWidth: true; text: page.hint; visible: page.showHint
            color: page.colors.muted; font.pixelSize: 12; wrapMode: Text.WordWrap
        }
        GridView {
            id: grid
            Layout.fillHeight: true; Layout.fillWidth: true; Layout.topMargin: 6
            clip: true
            model: page.categories
            cellWidth: width / Math.max(1, Math.min(4, Math.floor(width / 208)))
            cellHeight: 92
            ScrollBar.vertical: ScrollBar {}
            delegate: ActionButton {
                required property int index
                arrowIndex: index; arrowView: grid
                arrowColumns: Math.max(1, Math.round(grid.width / grid.cellWidth))
                required property var modelData
                colors: page.colors
                width: grid.cellWidth - 6; height: grid.cellHeight - 6
                text: modelData.label
                Accessible.name: text
                Accessible.description: modelData.description
                onClicked: page.chosen(modelData.route)
                background: Rectangle {
                    radius: 10
                    color: parent.hovered ? Qt.alpha(page.colors.accent, 0.17) : Qt.alpha(page.colors.accent, 0.075)
                    border.color: parent.visualFocus ? page.colors.accent : Qt.alpha(page.colors.btn_border, 0.9)
                }
                contentItem: RowLayout {
                    LayoutMirroring.enabled: false
                    layoutDirection: Qt.LeftToRight
                    spacing: 10
                    Image { source: modelData.iconUrl; Layout.preferredWidth: 24; Layout.preferredHeight: 24 }
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 4
                        Text {
                            Layout.fillWidth: true; text: modelData.label; color: page.colors.text
                            font.pixelSize: 15; font.weight: Font.DemiBold; elide: Text.ElideRight
                        }
                        Text {
                            Layout.fillWidth: true; text: modelData.description; color: page.colors.muted
                            font.pixelSize: 12; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight
                        }
                    }
                }
            }
        }
    }
}
