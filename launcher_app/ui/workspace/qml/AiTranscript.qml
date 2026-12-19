import QtQuick
import QtQuick.Layouts

ChatBackdrop {
    id: page
    showTasks: currentPage === 2
    required property var labels
    required property var composerLabels
    required property var transcriptModel
    property bool windowChrome: false
    property var windowLabels: ({})
    headerHeight: windowChrome ? (currentPage === 2 ? 30 : 58) : 0
    property bool focusedLayout: false
    required property var archiveLabels
    required property var skillsLabels
    required property var connectionLabels
    required property var screenshotLabels
    property int currentPage: 0
    signal currentChanged(int index)
    function currentIndex(): int { return currentPage }
    function setCurrentIndex(index: int) {
        if (index >= 0 && index <= 5) currentPage = index
    }
    onCurrentPageChanged: currentChanged(currentPage)
    AiTabs {
        objectName: "windowTabs"
        x: 0
        y: 0
        width: page.width
        height: page.headerHeight
        visible: page.windowChrome
        colors: page.colors
        labels: page.windowLabels
        z: 5
    }
    StackLayout {
        visible: !page.showTasks
        anchors.fill: parent
        anchors.leftMargin: page.focusedLayout ? Math.max(12, (page.width - 980) / 2) : 8
        anchors.rightMargin: anchors.leftMargin
        anchors.topMargin: page.pageTop + (page.focusedLayout ? 10 : 4)
        anchors.bottomMargin: page.focusedLayout ? 14 : 4
        // Tasks live in ChatBackdrop outside this stack; later pages use compact indexes.
        currentIndex: page.currentPage === 3 ? 2 : page.currentPage === 4 ? 3
                      : page.currentPage === 5 ? 4 : page.currentPage
        ColumnLayout {
            spacing: 6
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: tools.implicitHeight
                visible: tools.implicitHeight > 0
                color: page.colors.chat_toolbar
                AiTools {
                    id: tools
                    objectName: "transcriptTools"
                    anchors.fill: parent
                    embedded: true
                    colors: page.colors
                    actions: []
                }
            }
            AiChatHistory {
                objectName: "transcript"
                Layout.fillWidth: true
                Layout.fillHeight: true
                embedded: true
                colors: page.colors
                labels: page.labels
                transcriptModel: page.transcriptModel
            }
            AiPins {
                objectName: "contextPins"
                Layout.fillWidth: true
                visible: false
                colors: page.colors
                pinText: page.labels.pin
                pinTip: page.labels.pinTip
                detailText: page.labels.pinDetail
                hint: page.labels.pinHint
            }
            AiInputArea {
                objectName: "inputArea"
                visible: false
                Layout.fillWidth: true
                Layout.fillHeight: false
                Layout.preferredHeight: 100 + extraHeight
                // AiComposer uses fillHeight internally. Without an outer maximum,
                // it consumes the whole ColumnLayout and leaves the transcript 5px high.
                Layout.maximumHeight: 100 + extraHeight
                colors: page.colors
                labels: page.composerLabels
            }
        }
        AiArchive {
            objectName: "archive"
            colors: page.colors
            labels: page.archiveLabels
        }
        AiSkills {
            objectName: "skillsMcp"
            embedded: true
            colors: page.colors
            labels: page.skillsLabels
            groups: []
            mcpClients: []
        }
        AIConnection {
            objectName: "aiConnection"
            dialogMode: true
            colors: page.colors
            labels: page.connectionLabels
            providers: []
            provider: ""
            baseUrlText: ""
            keyText: ""
            modelName: ""
        }
        AiScreenshots {
            objectName: "recentScreenshots"
            colors: page.colors
            labels: page.screenshotLabels
        }
    }
}
