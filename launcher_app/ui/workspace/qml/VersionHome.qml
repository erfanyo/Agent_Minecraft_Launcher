import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: page
    objectName: "versionHome"
    required property var colors
    required property var accountLabels
    required property var storageLabels
    required property var serverLabels
    required property string emptyText
    property var sections: []
    property int section: 0
    property bool storageRemovePending: false
    property string storageRemovePrompt: ""
    property bool launchConfirmPending: false
    property string launchConfirmPrompt: ""
    property bool instanceConfirmPending: false
    property string instanceConfirmPrompt: ""
    property bool serverConfirmPending: false
    property string serverConfirmPrompt: ""
    property string serverConfirmLabel: ""
    property bool setupConfirmPending: false
    property string setupConfirmPrompt: ""
    property bool renamePending: false
    property string renamePrompt: ""
    property string renameValue: ""
    property string renamePlaceholder: ""
    property bool cloudLinkPending: false
    property string cloudLinkPrompt: ""
    property string cloudLinkValue: ""
    property string cloudLinkPlaceholder: ""
    property bool packImportTextPending: false
    property string packImportPrompt: ""
    property string packImportTextValue: ""
    property bool packImportChoicePending: false
    property string packImportChoicePrompt: ""
    property var packImportChoices: []
    property bool serverPromptTextPending: false
    property string serverPrompt: ""
    property string serverTextValue: ""
    property bool serverPromptChoicePending: false
    property string serverChoicePrompt: ""
    property var serverChoices: []
    property bool importReviewPending: false
    property string importReviewMessage: ""
    property bool smartSourceChoicePending: false
    property string smartSourceChoicePrompt: ""
    property var smartSourceChoices: []
    property bool systemConfirmPending: false
    property string systemConfirmPrompt: ""
    property string systemConfirmConfirmLabel: ""
    property string systemConfirmCancelLabel: ""
    property string systemConfirmOptionText: ""
    property bool systemConfirmSingleAction: false
    property bool systemChoicePending: false
    property string systemChoicePrompt: ""
    property var systemChoiceChoices: []
    property var launchLabels: ({})
    signal sectionPicked(int index)
    signal storageRemoveConfirmed()
    signal launchConfirmed()
    signal instanceConfirmConfirmed()
    signal serverConfirmConfirmed()
    signal setupConfirmConfirmed()
    signal instanceRenameConfirmed(string name)
    signal cloudLinkConfirmed(string text)
    signal packImportTextConfirmed(string value)
    signal packImportChoiceChosen(string key)
    signal serverPromptTextConfirmed(string value)
    signal serverPromptChoiceChosen(string key)
    signal importReviewConfirmed()
    signal smartSourceChoiceChosen(string key)
    signal systemConfirmDecided(bool accepted, bool optionChecked)
    signal systemChoiceChosen(string key)

    readonly property real railWidth: Math.max(250, Math.min(360, width * 0.3))

    onSectionChanged: sectionPicked(section)

    RowLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 14

        Rectangle {
            Layout.preferredWidth: page.railWidth
            Layout.fillHeight: true
            color: page.colors.wallpaper_panel
            radius: 12
            border.width: 1
            border.color: Qt.alpha(page.colors.btn_border, 0.8)

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 12

                AccountCard {
                    id: account
                    objectName: "account_card"
                    Layout.fillWidth: true
                    Layout.preferredHeight: 190
                    z: account.offlineEditorVisible ? 20 : 0
                    colors: page.colors
                    labels: page.accountLabels
                }
                SelectionCard {
                    id: selection
                    objectName: "instance_card"
                    Layout.fillWidth: true
                    Layout.preferredHeight: 100
                    colors: page.colors
                }
                Item { Layout.fillHeight: true }
                HomeAction {
                    id: detailsAction
                    objectName: "details_action"
                    Layout.fillWidth: true
                    Layout.preferredHeight: 44
                    colors: page.colors
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    HomeAction {
                        id: importAction
                        objectName: "import_action"
                        Layout.fillWidth: true
                        Layout.preferredHeight: 44
                        colors: page.colors
                    }
                    HomeAction {
                        id: configAction
                        objectName: "config_action"
                        Layout.fillWidth: true
                        Layout.preferredHeight: 44
                        colors: page.colors
                    }
                }
                InlineConfirm {
                    objectName: "launchConfirm"
                    visible: page.launchConfirmPending
                    colors: page.colors
                    prompt: page.launchConfirmPrompt
                    confirmText: (page.launchLabels && page.launchLabels.continueLabel) || "继续启动"
                    cancelText: (page.launchLabels && page.launchLabels.cancelLabel) || "取消"
                    confirmObjectName: "launchConfirmStart"
                    cancelObjectName: "launchConfirmCancel"
                    primary: true
                    onConfirmed: {
                        page.launchConfirmPending = false
                        page.launchConfirmed()
                    }
                    onCancelled: page.launchConfirmPending = false
                }
                HomeAction {
                    id: launchAction
                    objectName: "launch_action"
                    Layout.fillWidth: true
                    Layout.preferredHeight: 56
                    colors: page.colors
                    primary: true
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 10

            StorageSelector {
                id: storage
                objectName: "storage_selector"
                Layout.fillWidth: true
                Layout.preferredHeight: 38
                colors: page.colors
                labels: page.storageLabels
                sections: page.sections
                section: page.section
                onSectionRequested: index => page.section = index
            }
            InlineConfirm {
                objectName: "instanceConfirm"
                visible: page.instanceConfirmPending
                colors: page.colors
                prompt: page.instanceConfirmPrompt
                confirmText: (page.launchLabels && page.launchLabels.deleteLabel) || "删除"
                cancelText: (page.launchLabels && page.launchLabels.cancelLabel) || "取消"
                confirmObjectName: "instanceConfirmDelete"
                cancelObjectName: "instanceConfirmCancel"
                onConfirmed: {
                    page.instanceConfirmPending = false
                    page.instanceConfirmConfirmed()
                }
                onCancelled: page.instanceConfirmPending = false
            }
            InlineTextInput {
                objectName: "instanceRename"
                visible: page.renamePending
                colors: page.colors
                prompt: page.renamePrompt
                value: page.renameValue
                placeholder: page.renamePlaceholder
                confirmText: (page.launchLabels && page.launchLabels.renameConfirm) || "确定"
                cancelText: (page.launchLabels && page.launchLabels.cancelLabel) || "取消"
                confirmObjectName: "instanceRenameConfirm"
                cancelObjectName: "instanceRenameCancel"
                onConfirmed: value => {
                    page.renamePending = false
                    page.instanceRenameConfirmed(value)
                }
                onCancelled: page.renamePending = false
            }
            InlineTextInput {
                objectName: "cloudLinkInput"
                visible: page.cloudLinkPending
                colors: page.colors
                prompt: page.cloudLinkPrompt
                value: page.cloudLinkValue
                placeholder: page.cloudLinkPlaceholder
                confirmText: (page.launchLabels && page.launchLabels.renameConfirm) || "确定"
                cancelText: (page.launchLabels && page.launchLabels.cancelLabel) || "取消"
                confirmObjectName: "cloudLinkConfirm"
                cancelObjectName: "cloudLinkCancel"
                onConfirmed: value => {
                    page.cloudLinkPending = false
                    page.cloudLinkConfirmed(value)
                }
                onCancelled: page.cloudLinkPending = false
            }
            InlineTextInput {
                objectName: "packImportTextInput"
                visible: page.packImportTextPending
                colors: page.colors
                prompt: page.packImportPrompt
                value: page.packImportTextValue
                confirmText: (page.launchLabels && page.launchLabels.renameConfirm) || "确定"
                cancelText: (page.launchLabels && page.launchLabels.cancelLabel) || "取消"
                confirmObjectName: "packImportTextConfirm"
                cancelObjectName: "packImportTextCancel"
                onConfirmed: value => {
                    page.packImportTextPending = false
                    page.packImportTextConfirmed(value)
                }
                onCancelled: page.packImportTextPending = false
            }
            InlineChoice {
                objectName: "packImportChoiceInput"
                visible: page.packImportChoicePending
                colors: page.colors
                prompt: page.packImportChoicePrompt
                options: page.packImportChoices
                choiceObjectPrefix: "packImportChoiceOption"
                cancelText: (page.launchLabels && page.launchLabels.cancelLabel) || "取消"
                cancelObjectName: "packImportChoiceCancel"
                onChosen: key => {
                    page.packImportChoicePending = false
                    page.packImportChoiceChosen(key)
                }
                onCancelled: {
                    page.packImportChoicePending = false
                    page.packImportChoiceChosen("")
                }
            }
            InlineTextInput {
                objectName: "serverPromptTextInput"
                visible: page.serverPromptTextPending
                colors: page.colors
                prompt: page.serverPrompt
                value: page.serverTextValue
                confirmText: (page.launchLabels && page.launchLabels.renameConfirm) || "确定"
                cancelText: (page.launchLabels && page.launchLabels.cancelLabel) || "取消"
                confirmObjectName: "serverPromptTextConfirm"
                cancelObjectName: "serverPromptTextCancel"
                onConfirmed: value => {
                    page.serverPromptTextPending = false
                    page.serverPromptTextConfirmed(value)
                }
                onCancelled: page.serverPromptTextPending = false
            }
            InlineChoice {
                objectName: "serverPromptChoiceInput"
                visible: page.serverPromptChoicePending
                colors: page.colors
                prompt: page.serverChoicePrompt
                options: page.serverChoices
                choiceObjectPrefix: "serverPromptChoiceOption"
                cancelText: (page.launchLabels && page.launchLabels.cancelLabel) || "取消"
                cancelObjectName: "serverPromptChoiceCancel"
                onChosen: key => {
                    page.serverPromptChoicePending = false
                    page.serverPromptChoiceChosen(key)
                }
                onCancelled: {
                    page.serverPromptChoicePending = false
                    page.serverPromptChoiceChosen("")
                }
            }
            InlineConfirm {
                objectName: "serverConfirm"
                visible: page.serverConfirmPending
                colors: page.colors
                prompt: page.serverConfirmPrompt
                confirmText: page.serverConfirmLabel || ((page.launchLabels && page.launchLabels.forceStopLabel) || "强制结束")
                cancelText: (page.launchLabels && page.launchLabels.cancelLabel) || "取消"
                confirmObjectName: "serverConfirmForceStop"
                cancelObjectName: "serverConfirmCancel"
                onConfirmed: {
                    page.serverConfirmPending = false
                    page.serverConfirmConfirmed()
                }
                onCancelled: page.serverConfirmPending = false
            }
            InlineConfirm {
                objectName: "setupConfirm"
                visible: page.setupConfirmPending
                colors: page.colors
                prompt: page.setupConfirmPrompt
                confirmText: (page.launchLabels && page.launchLabels.continueLabel) || "继续"
                cancelText: (page.launchLabels && page.launchLabels.cancelLabel) || "取消"
                confirmObjectName: "setupConfirmStart"
                cancelObjectName: "setupConfirmCancel"
                primary: true
                onConfirmed: {
                    page.setupConfirmPending = false
                    page.setupConfirmConfirmed()
                }
                onCancelled: page.setupConfirmPending = false
            }
            InlineConfirm {
                objectName: "importReviewConfirm"
                visible: page.importReviewPending
                colors: page.colors
                prompt: page.importReviewMessage
                confirmText: (page.launchLabels && page.launchLabels.importConfirm) || "确认导入"
                cancelText: (page.launchLabels && page.launchLabels.cancelLabel) || "取消"
                confirmObjectName: "importReviewConfirmYes"
                cancelObjectName: "importReviewConfirmCancel"
                primary: true
                onConfirmed: {
                    page.importReviewPending = false
                    page.importReviewConfirmed()
                }
                onCancelled: page.importReviewPending = false
            }
            InlineChoice {
                objectName: "smartSourceChoiceInput"
                visible: page.smartSourceChoicePending
                colors: page.colors
                prompt: page.smartSourceChoicePrompt
                options: page.smartSourceChoices
                choiceObjectPrefix: "smartSourceChoiceOption"
                cancelText: (page.launchLabels && page.launchLabels.cancelLabel) || "取消"
                cancelObjectName: "smartSourceChoiceCancel"
                onChosen: key => {
                    page.smartSourceChoicePending = false
                    page.smartSourceChoiceChosen(key)
                }
                onCancelled: {
                    page.smartSourceChoicePending = false
                    page.smartSourceChoiceChosen("")
                }
            }
            InlineConfirm {
                objectName: "systemConfirm"
                visible: page.systemConfirmPending
                colors: page.colors
                prompt: page.systemConfirmPrompt
                confirmText: page.systemConfirmConfirmLabel || "确认"
                cancelText: page.systemConfirmCancelLabel || "取消"
                optionText: page.systemConfirmOptionText
                singleAction: page.systemConfirmSingleAction
                confirmObjectName: "systemConfirmYes"
                cancelObjectName: "systemConfirmCancel"
                onVisibleChanged: if (visible) resetOption()
                onConfirmed: optionChecked => {
                    page.systemConfirmPending = false
                    page.systemConfirmDecided(true, optionChecked)
                }
                onCancelled: {
                    page.systemConfirmPending = false
                    page.systemConfirmDecided(false, false)
                }
            }
            InlineChoice {
                objectName: "systemChoiceInput"
                visible: page.systemChoicePending
                colors: page.colors
                prompt: page.systemChoicePrompt
                options: page.systemChoiceChoices
                choiceObjectPrefix: "systemChoiceOption"
                cancelText: (page.launchLabels && page.launchLabels.cancelLabel) || "取消"
                cancelObjectName: "systemChoiceCancel"
                onChosen: key => {
                    page.systemChoicePending = false
                    page.systemChoiceChosen(key)
                }
                onCancelled: {
                    page.systemChoicePending = false
                    page.systemChoiceChosen("")
                }
            }
            InlineConfirm {
                objectName: "storageRemoveConfirm"
                visible: page.storageRemovePending
                colors: page.colors
                prompt: page.storageRemovePrompt
                confirmText: (page.storageLabels && page.storageLabels.removeConfirm) || "移除"
                cancelText: (page.storageLabels && page.storageLabels.removeCancel) || "取消"
                confirmObjectName: "storageRemoveConfirmButton"
                cancelObjectName: "storageRemoveCancelButton"
                onConfirmed: {
                    page.storageRemovePending = false
                    page.storageRemoveConfirmed()
                }
                onCancelled: page.storageRemovePending = false
            }
            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true
                InstanceLibrary {
                    id: library
                    objectName: "instance_library"
                    anchors.fill: parent
                    visible: page.section === 0
                    opacity: visible ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: page.colors.motion === false ? 0 : 170; easing.type: Easing.OutCubic } }
                    colors: page.colors
                    emptyText: page.emptyText
                }
                Item {
                    id: serverHost
                    objectName: "serverHost"
                    anchors.fill: parent
                    visible: page.section === 1
                    opacity: visible ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: page.colors.motion === false ? 0 : 170; easing.type: Easing.OutCubic } }
                    ServerWorkspace {
                        objectName: "server_workspace"
                        anchors.fill: parent
                        visible: page.section === 1
                        colors: page.colors
                        labels: page.serverLabels
                    }
                }
            }
        }
    }
}
