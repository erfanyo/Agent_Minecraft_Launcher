import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

SettingsPage {
    id: page
    required property var labels
    required property var groups
    required property var enabledPlugins
    required property bool thirdParty
    property bool confirming
    signal thirdPartyRequested(bool enabled, string phrase)
    signal toggledPlugin(string identity, bool enabled)
    signal settingsRequested(string identity)
    signal restartRequested()
    component Hint: Label { Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText; color: page.colors.muted }
    Hint { text: labels.hint }
    ActionButton { colors: page.colors; text: labels.restart; tipText: labels.restartHint; onClicked: page.restartRequested() }
    SettingsPage.PreferenceSwitch {
        id: gate
        colors: page.colors; text: labels.thirdParty; checked: page.thirdParty
        Accessible.name: labels.allow
        onToggled: {
            if (checked) { checked = false; phrase.clear(); page.confirming = true; phrase.forceActiveFocus() }
            else page.thirdPartyRequested(false, "")
            checked = Qt.binding(() => page.thirdParty)
        }
    }
    Hint { visible: page.confirming; text: page.labels.warning + page.labels.phrase }
    AppTextField {
        id: phrase; visible: page.confirming; Layout.fillWidth: true
        Accessible.name: labels.allow; selectByMouse: true
    }
    RowLayout {
        visible: page.confirming
        ActionButton {
            colors: page.colors; text: page.labels.ok; enabled: phrase.text.trim() === page.labels.phrase
            onClicked: { page.thirdPartyRequested(true, phrase.text); page.confirming = false; phrase.clear() }
        }
        ActionButton { colors: page.colors; text: page.labels.cancel; onClicked: { page.confirming = false; phrase.clear() } }
    }
    Repeater {
        model: page.groups
        ColumnLayout {
            id: group
            required property var modelData
            property bool expanded: true
            Layout.fillWidth: true
            ActionButton { colors: page.colors; text: (group.expanded ? "▾ " : "▸ ") + group.modelData.label; onClicked: group.expanded = !group.expanded }
            Repeater {
                model: group.modelData.plugins
                ColumnLayout {
                    id: entry
                    required property var modelData
                    Layout.fillWidth: true
                    property real animH: group.expanded ? implicitHeight : 0
                    Layout.preferredHeight: animH
                    visible: animH > 0.5
                    clip: true
                    opacity: group.expanded ? 1 : 0
                    Behavior on animH { NumberAnimation { duration: page.colors.motion === false ? 0 : 170; easing.type: Easing.OutCubic } }
                    Behavior on opacity { NumberAnimation { duration: page.colors.motion === false ? 0 : 150 } }
                    RowLayout {
                        Layout.fillWidth: true
                        SettingsPage.PreferenceSwitch {
                            colors: page.colors; text: entry.modelData.name
                            checked: !!page.enabledPlugins[entry.modelData.id]
                            Accessible.name: entry.modelData.accessibleName
                            AppToolTip {
                                visible: parent.hovered && entry.modelData.tip.length > 0
                                text: entry.modelData.tip
                            }
                            onToggled: page.toggledPlugin(entry.modelData.id, checked)
                        }
                        ActionButton { visible: entry.modelData.settings; colors: page.colors; text: "⚙"; Accessible.name: page.labels.settings; onClicked: page.settingsRequested(entry.modelData.id) }
                    }
                    Hint { visible: text.length > 0; text: entry.modelData.description }
                    Hint { visible: text.length > 0; text: entry.modelData.warning; color: page.colors.danger }
                }
            }
        }
    }
    Hint { visible: page.groups.every(g => g.plugins.length === 0); text: labels.empty }
}
