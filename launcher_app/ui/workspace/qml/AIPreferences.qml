import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

SettingsPage {
    id: page
    required property var labels
    required property var strategies
    required property var permissions
    required property string strategy
    required property string permission
    required property bool vision
    required property bool inGame
    required property int quota
    required property int cooldown
    required property string quotaExempt
    required property bool translationEnabled
    required property var translationModels
    required property string translationKey
    required property bool cloudToolLog
    required property bool autoCleanup
    required property int retentionDays
    required property int retentionMb
    required property string webDomains
    property bool explainLimits: false
    property bool cleanupRunning: false
    property string cleanupStatus: ""
    property bool permissionConfirmPending: false
    property string permissionConfirmMessage: ""
    signal edited()
    signal permissionRequested(string value)
    signal permissionConfirmed()
    signal translationModelsRequested()
    signal cleanupRequested()

    component Heading: Label {
        Layout.fillWidth: true
        font.pixelSize: 18; font.bold: true; wrapMode: Text.Wrap
    }
    component NumberField: AppSpinBox {
        editable: true; implicitWidth: 150
        palette.text: page.colors.text; palette.base: page.colors.bg1
        palette.button: page.colors.bg1; palette.buttonText: page.colors.text
    }
    component Hint: Label {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: page.colors.muted
    }

    Heading { text: page.labels.strategy }
    KeyPicker {
        id: strategyPicker; objectName: "strategyPicker"
        Layout.fillWidth: true; model: page.strategies; selectedKey: page.strategy
        onActivated: if (currentValue !== page.strategy) { page.strategy = currentValue; page.edited() }
    }
    Hint { text: page.labels.strategyHint }

    Heading { text: page.labels.common }
    Label { text: page.labels.permission }
    KeyPicker {
        id: permissionPicker; objectName: "permissionPicker"
        Layout.fillWidth: true; model: page.permissions; selectedKey: page.permission
        onActivated: page.permissionRequested(currentValue)
        AppToolTip {
            visible: parent.hovered
            text: page.labels.permissionHint
        }
    }
    InlineConfirm {
        objectName: "permissionConfirm"
        visible: page.permissionConfirmPending
        colors: page.colors
        prompt: page.permissionConfirmMessage
        confirmText: page.labels.permissionConfirm
        cancelText: page.labels.permissionCancel
        confirmObjectName: "permissionConfirmYes"
        cancelObjectName: "permissionConfirmCancel"
        onConfirmed: {
            page.permissionConfirmPending = false
            page.permissionConfirmed()
        }
        onCancelled: {
            page.permissionConfirmPending = false
            permissionPicker.currentIndex = Math.max(0,
                permissionPicker.model.findIndex(item => item.key === page.permission))
        }
    }
    SettingsPage.PreferenceSwitch {
        id: visionSwitch; objectName: "vision"
        colors: page.colors; checked: page.vision; text: page.labels.vision
        AppToolTip {
            visible: parent.hovered
            text: page.labels.visionHint
        }
        onToggled: { page.vision = checked; page.edited() }
    }
    Hint { text: page.labels.visionHint }

    Heading { text: page.labels.game }
    SettingsPage.PreferenceSwitch {
        id: gameSwitch; objectName: "inGame"
        colors: page.colors; checked: page.inGame; text: page.labels.inGame
        onToggled: { page.inGame = checked; page.edited() }
    }
    Hint { text: page.labels.inGameHint }
    ActionButton {
        colors: page.colors; alignStart: true; Layout.fillWidth: true
        text: page.explainLimits ? page.labels.hideDetails : page.labels.details
        onClicked: page.explainLimits = !page.explainLimits
    }
    Hint {
        visible: page.explainLimits
        text: page.labels.explanation
    }
    GridLayout {
        Layout.fillWidth: true; columns: page.width < 560 ? 1 : 2; columnSpacing: 18; rowSpacing: 6
        ColumnLayout {
            Layout.fillWidth: true
            Label { Layout.fillWidth: true; text: page.labels.quota; wrapMode: Text.Wrap }
            NumberField {
                id: quotaInput; objectName: "dailyQuota"; Layout.fillWidth: true
                from: 0; to: 100000; value: page.quota
                onValueModified: { page.quota = value; page.edited() }
            }
        }
        ColumnLayout {
            Layout.fillWidth: true
            Label { Layout.fillWidth: true; text: page.labels.cooldown; wrapMode: Text.Wrap }
            NumberField {
                id: cooldownInput; objectName: "cooldown"; Layout.fillWidth: true
                from: 0; to: 3600; value: page.cooldown
                onValueModified: { page.cooldown = value; page.edited() }
            }
        }
    }
    AppTextField {
        id: exemptInput; objectName: "quotaExempt"; Layout.fillWidth: true
        text: page.quotaExempt; placeholderText: page.labels.exempt; selectByMouse: true
        onTextEdited: { page.quotaExempt = text; page.edited() }
    }

    Heading { text: page.labels.translation }
    SettingsPage.PreferenceSwitch {
        objectName: "modTranslate"; colors: page.colors
        checked: page.translationEnabled; text: page.labels.modTranslate
        onToggled: { page.translationEnabled = checked; page.edited() }
    }
    Hint { text: page.labels.modTranslateHint }
    Label { text: page.labels.translationModel }
    KeyPicker {
        id: translationPicker; objectName: "translationModel"
        Layout.fillWidth: true; model: page.translationModels; selectedKey: page.translationKey
        enabled: page.translationEnabled
        popup.onAboutToShow: page.translationModelsRequested()
        onActivated: if (currentValue !== page.translationKey) {
            page.translationKey = currentValue; page.edited()
        }
    }

    Heading { text: page.labels.logs }
    SettingsPage.PreferenceSwitch {
        objectName: "cloudToolLog"; colors: page.colors
        checked: page.cloudToolLog; text: page.labels.cloudToolLog
        onToggled: { page.cloudToolLog = checked; page.edited() }
    }
    Hint { text: page.labels.cloudToolLogHint }
    SettingsPage.PreferenceSwitch {
        objectName: "autoCleanup"; colors: page.colors
        checked: page.autoCleanup; text: page.labels.autoCleanup
        onToggled: { page.autoCleanup = checked; page.edited() }
    }
    GridLayout {
        Layout.fillWidth: true; columns: page.width < 560 ? 1 : 2; columnSpacing: 18; rowSpacing: 6
        ColumnLayout {
            Layout.fillWidth: true
            Label { text: page.labels.retentionDays }
            NumberField {
                objectName: "retentionDays"; Layout.fillWidth: true
                from: 1; to: 3650; value: page.retentionDays
                onValueModified: { page.retentionDays = value; page.edited() }
            }
        }
        ColumnLayout {
            Layout.fillWidth: true
            Label { text: page.labels.retentionMb }
            NumberField {
                objectName: "retentionMb"; Layout.fillWidth: true
                from: 1; to: 102400; value: page.retentionMb
                onValueModified: { page.retentionMb = value; page.edited() }
            }
        }
    }
    Hint { text: page.labels.retentionHint }
    ActionButton {
        objectName: "cleanupRuns"; colors: page.colors; alignStart: true; Layout.fillWidth: true
        text: page.cleanupRunning ? page.labels.cleaning : page.labels.cleanup
        enabled: !page.cleanupRunning
        onClicked: page.cleanupRequested()
    }
    Hint { objectName: "cleanupStatus"; visible: !!text; text: page.cleanupStatus }

    Heading { text: page.labels.web }
    Label { text: page.labels.webDomains }
    AppTextField {
        objectName: "webDomains"; Layout.fillWidth: true
        text: page.webDomains; placeholderText: "bilibili.com,b23.tv"; selectByMouse: true
        onTextEdited: { page.webDomains = text; page.edited() }
    }
    Hint { text: page.labels.webHint }

    Heading { text: page.labels.guide }
    Hint { text: page.labels.guideText }
}
