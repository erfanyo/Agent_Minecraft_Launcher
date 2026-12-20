import QtQuick
import QtQuick.Controls.Basic

Item {
    id: shell
    objectName: "workspaceShell"
    required property var colors
    property int activeIndex: -1
    property var pageItems: []
    property bool sidePanelVisible: false
    property int sidePanelWidth: 360
    property string dropOverlayText: ""
    property bool resizeEnabled: false
    property string pluginNoticeText: ""
    property string pluginNoticeEnableLabel: "启用插件"
    property string pluginNoticeLaterLabel: "暂不启用"
    property string noticeText: ""
    property string noticeKind: "information"
    property bool noticeVisible: false
    property var skinRevealItem: null
    property point skinRevealCenter: Qt.point(0, 0)
    property real skinRevealRadius: 0
    property bool skinRevealActive: false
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

        ShaderEffect {
            id: skinReveal
            objectName: "skinReveal"
            anchors.fill: parent
            z: 100
            visible: shell.skinRevealActive
            property variant source: skinRevealTexture
            property point center: shell.skinRevealCenter
            property real radius: shell.skinRevealRadius
            property real targetWidth: Math.max(1, width)
            property real targetHeight: Math.max(1, height)
            fragmentShader: "
                varying highp vec2 qt_TexCoord0;
                uniform highp sampler2D source;
                uniform highp vec2 center;
                uniform highp float radius;
                uniform highp float targetWidth;
                uniform highp float targetHeight;
                void main() {
                    highp vec2 point = qt_TexCoord0 * vec2(targetWidth, targetHeight);
                    highp float distanceToCenter = distance(point, center);
                    highp float alpha = 1.0 - smoothstep(radius - 1.0, radius + 1.0, distanceToCenter);
                    gl_FragColor = texture2D(source, qt_TexCoord0) * alpha;
                }
            "
        }
        ShaderEffectSource {
            id: skinRevealTexture
            objectName: "skinRevealTexture"
            sourceItem: shell.skinRevealItem
            width: shell.skinRevealItem ? shell.skinRevealItem.width : 1
            height: shell.skinRevealItem ? shell.skinRevealItem.height : 1
            hideSource: shell.skinRevealActive
            live: true
            visible: shell.skinRevealActive
            z: -100
        }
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
            onPressed: shell.resizeStart("tl")
            onPositionChanged: if (pressed) shell.resizeMove()
            onReleased: shell.resizeEnd()
        }
        MouseArea {
            x: shell.width - 30; y: 0; width: 30; height: 22
            cursorShape: Qt.SizeBDiagCursor
            onPressed: shell.resizeStart("tr")
            onPositionChanged: if (pressed) shell.resizeMove()
            onReleased: shell.resizeEnd()
        }
        MouseArea {
            x: 0; y: shell.height - 30; width: 30; height: 30
            cursorShape: Qt.SizeBDiagCursor
            onPressed: shell.resizeStart("bl")
            onPositionChanged: if (pressed) shell.resizeMove()
            onReleased: shell.resizeEnd()
        }
        MouseArea {
            x: shell.width - 30; y: shell.height - 30; width: 30; height: 30
            cursorShape: Qt.SizeFDiagCursor
            onPressed: shell.resizeStart("br")
            onPositionChanged: if (pressed) shell.resizeMove()
            onReleased: shell.resizeEnd()
        }
        MouseArea {
            x: 30; y: 0; width: Math.max(0, shell.width - 60); height: 4
            cursorShape: Qt.SizeVerCursor
            onPressed: shell.resizeStart("t")
            onPositionChanged: if (pressed) shell.resizeMove()
            onReleased: shell.resizeEnd()
        }
        MouseArea {
            x: 30; y: shell.height - 9; width: Math.max(0, shell.width - 60); height: 9
            cursorShape: Qt.SizeVerCursor
            onPressed: shell.resizeStart("b")
            onPositionChanged: if (pressed) shell.resizeMove()
            onReleased: shell.resizeEnd()
        }
        MouseArea {
            x: 0; y: 36; width: 9; height: Math.max(0, shell.height - 66)
            cursorShape: Qt.SizeHorCursor
            onPressed: shell.resizeStart("l")
            onPositionChanged: if (pressed) shell.resizeMove()
            onReleased: shell.resizeEnd()
        }
        MouseArea {
            x: shell.width - 9; y: 36; width: 9; height: Math.max(0, shell.height - 66)
            cursorShape: Qt.SizeHorCursor
            onPressed: shell.resizeStart("r")
            onPositionChanged: if (pressed) shell.resizeMove()
            onReleased: shell.resizeEnd()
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
        return item
    }

    function setSidePanel(visible, width) {
        if (width !== undefined) sidePanelWidth = width
        sidePanelVisible = visible
    }

    function syncPageColors() {
        for (const item of pageItems) {
            if (!item) continue
            try {
                if (item.colors !== undefined) item.colors = shell.colors
            } catch (error) {
                // A page may opt out of the shared palette property.
            }
        }
    }

    onColorsChanged: syncPageColors()
}
