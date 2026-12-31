import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

SettingsPage {
    id: page
    required property var labels
    required property var jvmLabels
    required property var stats
    required property bool automatic
    required property int memory
    required property bool isolated
    required property string directory
    required property string jvmArguments
    signal edited()
    signal budgetChanged()
    signal browse()
    signal useDefault()
    component Heading: Label { Layout.fillWidth: true; font.pixelSize: 18; font.bold: true; wrapMode: Text.Wrap }
    Heading { text: labels.budget }
    SettingsPage.PreferenceSwitch {
        colors: page.colors; checked: page.automatic; text: labels.auto
        AppToolTip {
            visible: parent.hovered
            text: page.labels.autoHint
        }
        onToggled: { page.automatic = checked; page.budgetChanged(); page.edited() }
    }
    RowLayout {
        Label { text: labels.manual; color: page.colors.text }
        AppSpinBox {
            id: amount
            from: 1; to: 64; editable: true
            enabled: !page.automatic; value: page.memory
            onValueModified: { page.memory = value; page.budgetChanged(); page.edited() }
        }
        Label { text: "GB"; color: page.colors.muted }
    }
    MemoryBudget { Layout.fillWidth: true; colors: page.colors; stats: page.stats }
    Heading { text: labels.jvm }
    JvmOptions {
        Layout.fillWidth: true; colors: page.colors; labels: page.jvmLabels
        jvmArguments: page.jvmArguments
        onEdited: { page.jvmArguments = jvmArguments; page.edited() }
    }
    Heading { text: labels.storage }
    SettingsPage.PreferenceSwitch {
        colors: page.colors; checked: page.isolated; text: labels.isolate
        onToggled: { page.isolated = checked; page.edited() }
    }
    Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: labels.isolateHint; color: page.colors.muted }
    AppTextField {
        Layout.fillWidth: true; text: page.directory; selectByMouse: true
        Accessible.name: labels.directory
        onEditingFinished: if (page.directory !== text) { page.directory = text; page.edited() }
    }
    RowLayout {
        ActionButton { colors: page.colors; text: labels.browse; onClicked: page.browse() }
        ActionButton { colors: page.colors; text: labels.useDefault; onClicked: page.useDefault() }
    }
    Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: labels.hint; color: page.colors.muted }
}
