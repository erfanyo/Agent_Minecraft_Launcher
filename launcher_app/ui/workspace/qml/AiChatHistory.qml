import QtQuick
import QtQuick.Controls.Basic

Rectangle {
    id: page
    property bool embedded: false
    ResourceBackdrop { visible: !embedded; surface: page; colors: page.colors; tint: "transparent" }
    required property var colors
    required property var labels
    required property var transcriptModel
    property bool showWelcome: false
    property bool focusMode: false
    property string selectedText: ""
    property bool allSelected: false
    property var selectionOwner: null
    property bool changingSelection: false
    readonly property string selection: allSelected ? clipboardProxy.selectedText : selectedText
    signal linkChosen(url address)
    signal quoteRequested()
    signal openRecords()
    signal undoSetting()
    color: colors.chat_panel
    radius: 8

    function selectAll() {
        changingSelection = true
        for (let index = 0; index < view.count; ++index) {
            const item = view.messageAt(index)
            if (item) item.clearSelection()
        }
        selectionOwner = null
        selectedText = ""
        allSelected = true
        clipboardProxy.selectAll()
        changingSelection = false
    }

    function copySelection() {
        if (allSelected) clipboardProxy.copy()
        else if (selectionOwner) selectionOwner.copySelection()
    }

    function updateSelection(message) {
        if (changingSelection) return
        changingSelection = true
        const current = message.currentSelection()
        if (current.length > 0) {
            for (let index = 0; index < view.count; ++index) {
                const item = view.messageAt(index)
                if (item && item !== message) item.clearSelection()
            }
            allSelected = false
            clipboardProxy.deselect()
            selectionOwner = message
            selectedText = current
        } else if (selectionOwner === message) {
            selectionOwner = null
            selectedText = ""
        }
        changingSelection = false
    }

    // 仅作为跨消息“全选 / 复制 / 引用”的剪贴板来源，不参与正文绘制。
    TextEdit {
        id: clipboardProxy
        visible: false
        text: page.transcriptModel ? page.transcriptModel.plainText : ""
        onTextChanged: if (page.allSelected) selectAll()
    }

    Column {
        visible: page.showWelcome
        width: Math.max(0, parent.width - 24)
        anchors.centerIn: parent
        spacing: 6
        Text {
            width: parent.width; text: page.labels.welcome; color: page.colors.text
            horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap
            font.pixelSize: 25; font.bold: true
        }
        Text {
            width: parent.width; text: page.labels.hint; color: page.colors.muted
            horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap
        }
    }

    ListView {
        id: view
        objectName: "transcriptScroll"
        visible: !page.showWelcome
        anchors { top: parent.top; left: parent.left; right: parent.right; bottom: footer.top; margins: 6 }
        clip: true
        model: page.transcriptModel
        spacing: 5
        cacheBuffer: 120
        reuseItems: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {}
        property bool followTail: true
        property bool positioning: false

        function scrollToEnd() {
            // 布局期间可能已排过一次自动滚动；若用户随后向上翻看，迟到任务不得抢回滚动条。
            if (!followTail) return
            positioning = true
            positionViewAtEnd()
            followTail = true
            positioning = false
        }
        function messageAt(index) {
            const children = contentItem.children
            for (let childIndex = 0; childIndex < children.length; ++childIndex) {
                const child = children[childIndex]
                if (child.entryIndex === index && child.plainText !== undefined) return child
            }
            return null
        }
        onCountChanged: if (followTail) Qt.callLater(scrollToEnd)
        onContentHeightChanged: if (followTail) Qt.callLater(scrollToEnd)
        onContentYChanged: {
            if (!positioning && contentHeight > height)
                followTail = contentY + height + 20 >= contentHeight
        }

        delegate: AiChatMessage {
            id: message
            width: ListView.view.width
            colors: page.colors
            labels: page.labels
            focusMode: page.focusMode
            hasSelection: !!page.selection
            onLinkChosen: address => page.linkChosen(address)
            onQuoteRequested: page.quoteRequested()
            onSelectAllRequested: page.selectAll()
            onCopyRequested: page.copySelection()
            onSelectionUpdated: page.updateSelection(message)
        }
    }

    Row {
        id: footer
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: 4
        ActionButton { colors: page.colors; height: 28; visible: page.focusMode && !!page.selection; text: page.labels.quote; onClicked: page.quoteRequested() }
        ActionButton { colors: page.colors; height: 28; text: page.labels.records; onClicked: page.openRecords() }
        ActionButton { colors: page.colors; height: 28; text: page.labels.undoSetting; onClicked: page.undoSetting() }
    }
}
