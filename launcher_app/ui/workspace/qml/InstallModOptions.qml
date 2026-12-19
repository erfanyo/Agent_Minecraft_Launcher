import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

SettingsPage {
    id: page
    required property string caption
    property alias install: installSwitch.checked
    property string hint
    property var mods: []
    signal selected(string slug, int index)
    SettingsPage.PreferenceSwitch {
        id: installSwitch
        colors: page.colors; text: page.caption
    }
    Label {
        Layout.fillWidth: true; visible: text.length > 0
        color: page.colors.muted; text: page.hint; wrapMode: Text.Wrap
    }
    Repeater {
        model: page.mods
        delegate: ColumnLayout {
            required property var modelData
            Layout.fillWidth: true
            Label { text: modelData.slug; color: page.colors.text; font.bold: true }
            AppComboBox {
                Layout.fillWidth: true
                enabled: modelData.versions.length > 0
                model: enabled ? modelData.versions : [modelData.status]
                currentIndex: Math.max(0, modelData.index)
                popup.popupType: Popup.Window
                popup.height: Math.min(8, count) * 30 + popup.topPadding + popup.bottomPadding
                onActivated: index => page.selected(modelData.slug, index)
            }
        }
    }
}
