import QtQuick
import QtQuick.Controls.Basic

Item {
    id: shell
    objectName: "workspaceShell"
    required property var colors
    property int activeIndex: -1
    property var pageItems: []
    property var sidePageItems: []
    property bool sidePanelVisible: false
    property int sidePanelWidth: 360
    property string dropOverlayText: ""
    property bool resizeEnabled: false
    signal resizeStartRequested(string edge)
    signal resizeMoveRequested()
    signal resizeEndRequested()
    property string pluginNoticeText: ""
    property string pluginNoticeEnableLabel: "启用插件"
    property string pluginNoticeLaterLabel: "暂不启用"
    property string noticeText: ""
    property string noticeKind: "information"
    property bool noticeVisible: false
    property string skinRevealImage: ""
    property point skinRevealCenter: Qt.point(0, 0)
    property real skinRevealRadius: 0
    property bool skinRevealOpening: true
    property bool skinRevealActive: false
    property bool skinRevealShotReady: skinRevealShot.status === Image.Ready
    signal pluginNoticeEnable()
    signal pluginNoticeLater()

    Loader {
        id: titleLoader
        objectName: "workspaceTitleLoader"
        width: shell.width
        height: 40
        visible: false
    }

    Item {
        id: pageArea
        objectName: "workspacePageArea"
        anchors.left: parent.left
        anchors.right: shell.sidePanelVisible ? sidePanel.left : parent.right
        anchors.bottom: parent.bottom
        anchors.top: titleLoader.visible ? titleLoader.bottom : parent.top

    }

    Item {
        id: sidePanel
        objectName: "workspaceSidePanel"
        anchors.top: titleLoader.visible ? titleLoader.bottom : parent.top
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        width: shell.sidePanelWidth
        visible: shell.sidePanelVisible
    }

    Item {
        id: overlayLayer
        objectName: "workspaceOverlay"
        anchors.fill: parent
        z: 1000

        Rectangle {
            id: dropOverlay
            objectName: "dropOverlay"
            anchors.fill: parent
            visible: false
            color: "#e6ffffff"
            Text {
                anchors.centerIn: parent
                width: Math.max(1, parent.width - 40)
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
                color: "#222222"
                font.pixelSize: 17
                font.bold: true
                text: shell.dropOverlayText
            }
        }

        StatusBall {
            id: statusBall
            objectName: "statusBall"
            width: 46
            height: 46
            visible: false
            interactive: true
            colors: shell.colors
        }

        StatusBubble {
            id: statusBubble
            objectName: "statusBubble"
            visible: false
            colors: shell.colors
        }

        AiPinHighlight {
            id: pinHighlight
            objectName: "pinHighlight"
            visible: false
            colors: shell.colors
            z: 2100
        }

        AiDragPin {
            id: dragPin
            objectName: "dragPin"
            width: 32
            height: 36
            visible: false
            colors: shell.colors
            z: 2200
        }

        Item {
            id: pinMarkerLayer
            objectName: "pinMarkerLayer"
            anchors.fill: parent
            z: 2300
        }

        Rectangle {
            objectName: "workspaceNotice"
            visible: shell.noticeVisible && shell.noticeText.length > 0
            width: Math.min(parent.width - 32, 520)
            height: noticeLabel.implicitHeight + 20
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 28
            radius: 9
            color: shell.colors.bg1
            border.width: 1
            border.color: shell.noticeKind === "warning" ? shell.colors.danger : shell.colors.btn_border
            z: 6000
            Text {
                id: noticeLabel
                anchors.fill: parent
                anchors.margins: 10
                text: shell.noticeText
                textFormat: Text.PlainText
                color: shell.colors.text
                wrapMode: Text.Wrap
                verticalAlignment: Text.AlignVCenter
            }
        }
        Timer {
            id: noticeTimer
            interval: 4500
            repeat: false
            onTriggered: shell.noticeVisible = false
        }

        Rectangle {
            id: pluginNotice
            objectName: "pluginNotice"
            anchors.fill: parent
            visible: false
            color: "#66000000"
            z: 5000
            Rectangle {
                width: Math.min(520, parent.width - 40)
                height: noticeColumn.implicitHeight + 32
                anchors.centerIn: parent
                color: shell.colors.bg1
                radius: 10
                border.color: shell.colors.btn_border
                border.width: 1
                Column {
                    id: noticeColumn
                    anchors.fill: parent
                    anchors.margins: 16
                    spacing: 12
                    Text {
                        width: parent.width
                        wrapMode: Text.Wrap
                        textFormat: Text.PlainText
                        color: shell.colors.text
                        text: shell.pluginNoticeText
                    }
                    Row {
                        anchors.right: parent.right
                        spacing: 8
                        Button {
                            objectName: "pluginNoticeLaterButton"
                            text: shell.pluginNoticeLaterLabel
                            onClicked: shell.pluginNoticeLater()
                        }
                        Button {
                            objectName: "pluginNoticeEnableButton"
                            text: shell.pluginNoticeEnableLabel
                            onClicked: shell.pluginNoticeEnable()
                        }
                    }
                }
            }
        }
    }

    Item {
        id: resizeLayer
        objectName: "workspaceResizeLayer"
        anchors.fill: parent
        visible: shell.resizeEnabled
        z: 3000

        MouseArea {
            x: 0; y: 0; width: 30; height: 22
            cursorShape: Qt.SizeFDiagCursor
            onPressed: shell.resizeStartRequested("tl")
            onPositionChanged: if (pressed) shell.resizeMoveRequested()
            onReleased: shell.resizeEndRequested()
        }
        MouseArea {
            x: shell.width - 30; y: 0; width: 30; height: 22
            cursorShape: Qt.SizeBDiagCursor
            onPressed: shell.resizeStartRequested("tr")
            onPositionChanged: if (pressed) shell.resizeMoveRequested()
            onReleased: shell.resizeEndRequested()
        }
        MouseArea {
            x: 0; y: shell.height - 30; width: 30; height: 30
            cursorShape: Qt.SizeBDiagCursor
            onPressed: shell.resizeStartRequested("bl")
            onPositionChanged: if (pressed) shell.resizeMoveRequested()
            onReleased: shell.resizeEndRequested()
        }
        MouseArea {
            x: shell.width - 30; y: shell.height - 30; width: 30; height: 30
            cursorShape: Qt.SizeFDiagCursor
            onPressed: shell.resizeStartRequested("br")
            onPositionChanged: if (pressed) shell.resizeMoveRequested()
            onReleased: shell.resizeEndRequested()
        }
        MouseArea {
            x: 30; y: 0; width: Math.max(0, shell.width - 60); height: 4
            cursorShape: Qt.SizeVerCursor
            onPressed: shell.resizeStartRequested("t")
            onPositionChanged: if (pressed) shell.resizeMoveRequested()
            onReleased: shell.resizeEndRequested()
        }
        MouseArea {
            x: 30; y: shell.height - 9; width: Math.max(0, shell.width - 60); height: 9
            cursorShape: Qt.SizeVerCursor
            onPressed: shell.resizeStartRequested("b")
            onPositionChanged: if (pressed) shell.resizeMoveRequested()
            onReleased: shell.resizeEndRequested()
        }
        MouseArea {
            x: 0; y: 36; width: 9; height: Math.max(0, shell.height - 66)
            cursorShape: Qt.SizeHorCursor
            onPressed: shell.resizeStartRequested("l")
            onPositionChanged: if (pressed) shell.resizeMoveRequested()
            onReleased: shell.resizeEndRequested()
        }
        MouseArea {
            x: shell.width - 9; y: 36; width: 9; height: Math.max(0, shell.height - 66)
            cursorShape: Qt.SizeHorCursor
            onPressed: shell.resizeStartRequested("r")
            onPositionChanged: if (pressed) shell.resizeMoveRequested()
            onReleased: shell.resizeEndRequested()
        }
    }

    function createPage(urlString, props, fill) {
        const component = Qt.createComponent(urlString)
        if (component.status === Component.Error) {
            console.warn("工作区页加载失败:", urlString, component.errorString())
            return null
        }
        const item = component.createObject(pageArea, props || {})
        if (!item) {
            console.warn("工作区页创建失败:", urlString)
            return null
        }
        if (fill === false) {
            item.width = pageArea.width
        } else {
            item.anchors.fill = pageArea
        }
        item.visible = false
        pageItems.push(item)
        return item
    }

    function createInlinePage(source, name, props) {
        const item = Qt.createQmlObject(source, pageArea, (name || "plugin") + ".qml")
        if (!item) {
            console.warn("工作区内联页创建失败:", name || "plugin")
            return null
        }
        item.anchors.fill = pageArea
        if (props) {
            for (const key in props) {
                try { item[key] = props[key] } catch (error) {}
            }
        }
        if (item.colors !== undefined) {
            try { item.colors = shell.colors } catch (error) {}
        }
        item.visible = false
        pageItems.push(item)
        return item
    }

    function showPage(item) {
        for (const candidate of pageItems) {
            if (candidate) candidate.visible = (candidate === item)
        }
    }

    function showDropOverlay(text) {
        if (text !== undefined) shell.dropOverlayText = text
        dropOverlay.visible = true
    }

    function hideDropOverlay() {
        dropOverlay.visible = false
    }

    function showNotice(text, kind) {
        noticeText = String(text)
        noticeKind = kind || "information"
        noticeVisible = true
        noticeTimer.restart()
    }

    function createPinMarker() {
        const component = Qt.createComponent("AiPinMarker.qml")
        if (component.status === Component.Error) {
            console.warn("AI 图钉标记加载失败:", component.errorString())
            return null
        }
        return component.createObject(pinMarkerLayer, {
            "colors": shell.colors, "width": 22, "height": 24
        })
    }

    function showPluginNotice(text, enableLabel, laterLabel) {
        pluginNoticeText = text
        pluginNoticeEnableLabel = enableLabel
        pluginNoticeLaterLabel = laterLabel
        pluginNotice.visible = true
    }

    function hidePluginNotice() {
        pluginNotice.visible = false
    }

    function attachTitle(props) {
        titleLoader.setSource(Qt.resolvedUrl("WorkspaceTitle.qml"), props || {})
        titleLoader.visible = titleLoader.item !== null
        return titleLoader.item
    }

    function createSidePage(urlString, props) {
        const component = Qt.createComponent(urlString)
        if (component.status === Component.Error) {
            console.warn("侧栏页加载失败:", urlString, component.errorString())
            return null
        }
        const item = component.createObject(sidePanel, props || {})
        if (!item) {
            console.warn("侧栏页创建失败:", urlString)
            return null
        }
        item.anchors.fill = sidePanel
        sidePageItems.push(item)
        return item
    }

    function setSidePanel(visible, width) {
        if (width !== undefined) sidePanelWidth = width
        sidePanelVisible = visible
    }

    function syncPageColors() {
        for (const item of pageItems.concat(sidePageItems)) {
            if (!item) continue
            try {
                if (item.colors !== undefined) item.colors = shell.colors
            } catch (error) {
                // A page may opt out of the shared palette property.
            }
        }
        const title = titleLoader.item
        if (title && title.colors !== undefined) {
            try { title.colors = shell.colors } catch (error) {}
        }
    }

    onColorsChanged: syncPageColors()

    Canvas {
        id: skinRevealCanvas
        objectName: "skinReveal"
        anchors.fill: parent
        z: 2500
        visible: shell.skinRevealActive
        property real radius: shell.skinRevealRadius
        property point center: shell.skinRevealCenter
        property bool opening: shell.skinRevealOpening
        onRadiusChanged: requestPaint()
        onOpeningChanged: requestPaint()
        onVisibleChanged: if (visible) requestPaint()
        onPaint: {
            const ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            if (skinRevealShot.status !== Image.Ready) {
                // Never let the switched page peek through before the screenshot
                // finishes decoding; fill with the panel backdrop until Ready.
                ctx.fillStyle = shell.colors.panel_bg || shell.colors.bg1 || "#2b2f38"
                ctx.fillRect(0, 0, width, height)
                return
            }
            ctx.save()
            if (opening) {
                // The old page is a full-window screenshot. Cut a growing
                // circular hole in it to reveal the new skin page underneath.
                ctx.drawImage(skinRevealShot, 0, 0, width, height)
                ctx.globalCompositeOperation = "destination-out"
                ctx.beginPath()
                ctx.arc(center.x, center.y, Math.max(0, radius), 0, Math.PI * 2)
                ctx.fillStyle = "#000000"
                ctx.fill()
                ctx.globalCompositeOperation = "source-over"
            } else {
                // Closing: keep only a shrinking circular screenshot of the
                // skin page above the restored previous page.
                ctx.beginPath()
                ctx.arc(center.x, center.y, Math.max(0, radius), 0, Math.PI * 2)
                ctx.clip()
                ctx.drawImage(skinRevealShot, 0, 0, width, height)
            }
            ctx.restore()
        }
    }
    Image {
        id: skinRevealShot
        objectName: "skinRevealShot"
        visible: false
        asynchronous: false
        cache: false
        source: shell.skinRevealImage
        onStatusChanged: if (status === Image.Ready) skinRevealCanvas.requestPaint()
    }
}
