import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

SettingsPage {
    id: page
    required property var labels
    property bool busy
    property string statusText
    property var installations: []
    property int selected: -1
    signal prepare(int major)
    signal scan()
    signal browse()
    signal openFolder()
    Label { Layout.fillWidth: true; text: labels.title; font.pixelSize: 19; font.bold: true }
    Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: labels.help; color: page.colors.muted }
    Repeater {
        model: page.installations
        ActionButton {
            required property int index
            required property var modelData
            Layout.fillWidth: true
            text: "Java " + modelData.major + " · " + modelData.source + "\n" + modelData.path
            colors: page.colors; alignStart: true; selected: page.selected === index
            implicitHeight: 54
            onClicked: page.selected = index
        }
    }
    Flow {
        Layout.fillWidth: true; Layout.preferredHeight: implicitHeight; spacing: 6
        ActionButton {
            id: prepare
            colors: page.colors; primary: true; enabled: !page.busy
            text: page.labels.prepare
            onClicked: versions.opened ? versions.close() : versions.open()
            AppMenu {
                id: versions
                y: prepare.height
                closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
                Repeater {
                    model: [8, 17, 21, 25]
                    AppMenuItem {
                        required property int modelData
                        text: "Java " + modelData
                        onTriggered: page.prepare(modelData)
                    }
                }
            }
        }
        ActionButton { colors: page.colors; enabled: !page.busy; text: page.labels.add; onClicked: page.browse() }
        ActionButton { colors: page.colors; enabled: !page.busy; text: page.labels.scan; onClicked: page.scan() }
        ActionButton { colors: page.colors; enabled: !page.busy; text: page.labels.folder; onClicked: page.openFolder() }
    }
    Label { Layout.fillWidth: true; text: statusText; wrapMode: Text.Wrap; textFormat: Text.PlainText; color: page.colors.muted }
}
