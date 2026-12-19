import QtQuick

Item {
    id: workspace
    required property var colors
    required property string closeLabel
    readonly property int headerHeight: 36
    property alias titles: tabs.titles
    property alias closable: tabs.closable
    property alias activeIndex: tabs.currentIndex
    signal selectTab(int index)
    signal closeTab(int index)
    Rectangle {
        objectName: "taskWorkspaceBacking"
        // Task pages used to sit straight on the shared wallpaper; tinted
        // backing keeps status text and logs readable.
        anchors.fill: parent
        radius: 8
        color: workspace.colors.chat_panel
    }
    TaskTabs {
        id: tabs
        anchors.top: parent.top
        width: parent.width
        height: workspace.headerHeight
        colors: workspace.colors
        closeLabel: workspace.closeLabel
        onSelectTab: index => workspace.selectTab(index)
        onCloseTab: index => workspace.closeTab(index)
    }
    Item {
        id: content
        anchors { top: tabs.bottom; bottom: parent.bottom; left: parent.left; right: parent.right }
        clip: true
    }
    Component {
        id: progressPage
        TaskProgress {
            anchors.fill: parent
            colors: workspace.colors
            visible: false
        }
    }
    property Item createdProgress
    property Item createdDownload
    Component {
        id: downloadPage
        DownloadDetail { anchors.fill: parent; colors: workspace.colors; visible: false }
    }
    function createDownload(labels: var) {
        createdDownload = downloadPage.createObject(content, {labels: labels})
    }
    Component {
        id: recoveryPage
        ImportRecoveryPage {
            anchors.fill: parent
            colors: workspace.colors
            visible: false
        }
    }
    property Item createdRecovery
    function createRecovery(location: string, notice: string, retryLabel: string, ignoreLabel: string) {
        createdRecovery = recoveryPage.createObject(content, {location, notice, retryLabel, ignoreLabel})
    }
    Component {
        id: logPage
        LogPane {
            anchors.fill: parent
            colors: workspace.colors
            visible: false
        }
    }
    property Item createdLog
    function createLog(maximumLines: int) {
        createdLog = logPage.createObject(content, {maximumLines: maximumLines})
    }
    Component {
        id: serverConversionPage
        ServerConversion {
            anchors.fill: parent
            colors: workspace.colors
            visible: false
        }
    }
    property Item createdServerConversion
    function createServerConversion(properties: var) {
        createdServerConversion = serverConversionPage.createObject(content, properties)
    }
    Component {
        id: packExportPage
        PackExport {
            anchors.fill: parent
            colors: workspace.colors
            visible: false
        }
    }
    property Item createdPackExport
    function createPackExport(properties: var) {
        createdPackExport = packExportPage.createObject(content, properties)
    }
    Component {
        id: missingFilesPage
        MissingFiles {
            anchors.fill: parent
            colors: workspace.colors
            visible: false
        }
    }
    property Item createdMissingFiles
    function createMissingFiles(properties: var) {
        createdMissingFiles = missingFilesPage.createObject(content, properties)
    }
    Component {
        id: smartImportPage
        SmartImport {
            anchors.fill: parent
            colors: workspace.colors
            visible: false
        }
    }
    property Item createdSmartImport
    function createSmartImport(properties: var) {
        createdSmartImport = smartImportPage.createObject(content, properties)
    }
    Component {
        id: serverPropertiesPage
        ServerProperties {
            anchors.fill: parent
            colors: workspace.colors
            visible: false
        }
    }
    property Item createdServerProperties
    function createServerProperties(properties: var) {
        createdServerProperties = serverPropertiesPage.createObject(content, properties)
    }
    function createProgress(cancelText: string, initialStatus: string, canCancel: bool) {
        createdProgress = progressPage.createObject(content, {cancelLabel: cancelText, status: initialStatus, cancellable: canCancel})
    }
}
