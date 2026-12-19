import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Dialogs
SettingsPage {
    id: page
    required property bool serverMode
    property var entries: []
    property string format: serverMode ? "server" : "mrpack"
    property string message
    property string output
    property bool includeLauncher
    property bool confirmPending: false
    property string confirmMessage: ""
    signal check(string path, bool checked)
    signal expand(string path)
    signal checkAll(bool checked)
    signal destination(url file)
    signal start()
    signal confirmExport()
    signal cancelExport()
    SettingsPage.PreferenceSwitch { visible: !page.serverMode; colors: page.colors; text: "带上启动器（两层压缩包）"; onToggled: page.includeLauncher = checked }
    AppComboBox {
        visible: !page.serverMode
        model: ["Modrinth .mrpack", "CurseForge .zip", "扁平 .zip"]
        currentIndex: ["mrpack", "curseforge", "zip"].indexOf(page.format)
        onActivated: page.format = ["mrpack", "curseforge", "zip"][currentIndex]
    }
    Label { Layout.fillWidth: true; text: "选择导出文件。存档与日志默认不勾选。"; wrapMode: Text.Wrap }
    ListView {
        Layout.fillWidth: true
        Layout.preferredHeight: Math.max(120, Math.min(280, page.height - 400))
        clip: true
        model: page.entries
        ScrollBar.vertical: ScrollBar {}
        delegate: RowLayout {
            required property var modelData
            width: ListView.view.width; height: 33; enabled: modelData.allowed
            Item { Layout.preferredWidth: modelData.depth * 14 }
            ToolButton { text: modelData.folder ? (modelData.open ? "▾" : "▸") : ""; enabled: modelData.folder; onClicked: page.expand(modelData.path) }
            CheckBox { Layout.fillWidth: true; text: modelData.label; checked: modelData.checked; onToggled: page.check(modelData.path,checked) }
        }
    }
    RowLayout {
        ActionButton { colors: page.colors; text: "全选"; onClicked: page.checkAll(true) }
        ActionButton { colors: page.colors; text: "全不选"; onClicked: page.checkAll(false) }
    }
    RowLayout {
        AppTextField { Layout.fillWidth: true; placeholderText: "导出到…"; text: page.output; onTextEdited: page.output = text }
        ActionButton { colors: page.colors; text: "浏览…"; onClicked: chooser.open() }
    }
    FileDialog { id: chooser; fileMode: FileDialog.SaveFile; defaultSuffix: page.format === "mrpack" ? "mrpack" : "zip"; nameFilters: ["整合包 (*."+defaultSuffix+")"]; onAccepted: page.destination(selectedFile) }
    Label { Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText; text: page.message }
    InlineConfirm {
        objectName: "exportConfirm"
        visible: page.confirmPending
        colors: page.colors
        prompt: page.confirmMessage
        confirmText: "继续导出"
        cancelText: "取消"
        confirmObjectName: "exportConfirmYes"
        cancelObjectName: "exportConfirmCancel"
        onConfirmed: {
            page.confirmPending = false
            page.confirmExport()
        }
        onCancelled: {
            page.confirmPending = false
            page.cancelExport()
        }
    }
    ActionButton { colors: page.colors; text: "开始导出"; primary: true; onClicked: page.start() }
}
