import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Dialogs

SettingsPage {
    id: page
    required property var labels
    required property var jvmLabels
    required property var stats
    required property var javaChoices
    required property string javaPath
    required property int memory
    required property string initialArgs
    required property bool inheritArgs
    property alias editor: jvm
    property string javaHint
    property string notice
    property bool confirmPending: false
    property string confirmText: ""
    signal save()
    signal confirmSave()
    required property url browseFolder
    signal javaChosen(url file)
    signal manage()
    signal inspectJava()
    component Heading: Label { Layout.fillWidth: true; font.bold: true; font.pixelSize: 18; wrapMode: Text.Wrap }
    component Hint: Label { Layout.fillWidth: true; color: page.colors.muted; wrapMode: Text.Wrap; textFormat: Text.PlainText }
    Heading { text: labels.memory }
    RowLayout {
        AppSpinBox { from: 0; to: 64; value: page.memory; onValueModified: page.memory = value; Accessible.name: page.labels.memory }
        Label { text: page.memory === 0 ? page.labels.follow : "GB" }
    }
    Hint { text: labels.memoryHint }
    MemoryBudget { Layout.fillWidth: true; colors: page.colors; stats: page.stats }
    Heading { text: labels.jvm }
    JvmOptions {
        id: jvm; objectName: "instanceJvm"; Layout.fillWidth: true
        colors: page.colors; labels: page.jvmLabels; instance: true
        inherited: page.inheritArgs; jvmArguments: page.initialArgs
    }
    Heading { text: labels.java }
    KeyPicker {
        Layout.fillWidth: true; model: page.javaChoices; selectedKey: page.javaPath
        Accessible.name: labels.java
        onActivated: { page.javaPath = currentValue; page.inspectJava() }
    }
    RowLayout {
        Layout.fillWidth: true
        AppTextField {
            Layout.fillWidth: true; text: page.javaPath; placeholderText: labels.autoPath; selectByMouse: true
            onTextEdited: { page.javaPath = text; page.javaHint = "" }
            onEditingFinished: page.inspectJava()
        }
        ActionButton { colors: page.colors; text: labels.browse; onClicked: chooser.open() }
    }
    FileDialog {
        id: chooser
        title: page.labels.chooseJava
        currentFolder: page.browseFolder
        nameFilters: page.labels.filters
        onAccepted: page.javaChosen(selectedFile)
    }
    Hint { text: page.javaHint }
    Flow {
        Layout.fillWidth: true; Layout.preferredHeight: implicitHeight; spacing: 6
        ActionButton { colors: page.colors; text: labels.save; primary: true; onClicked: page.save() }
        ActionButton { colors: page.colors; text: labels.manage; onClicked: page.manage() }
    }
    InlineConfirm {
        objectName: "javaWarningConfirm"
        visible: page.confirmPending
        colors: page.colors
        prompt: page.confirmText
        confirmText: page.labels.confirmSave
        cancelText: page.labels.cancelSave
        confirmObjectName: "javaWarningConfirmYes"
        cancelObjectName: "javaWarningConfirmCancel"
        onConfirmed: {
            page.confirmPending = false
            page.confirmSave()
        }
        onCancelled: page.confirmPending = false
    }
    Hint { text: page.notice; visible: text.length > 0 }
    Hint { text: labels.tip }
}
