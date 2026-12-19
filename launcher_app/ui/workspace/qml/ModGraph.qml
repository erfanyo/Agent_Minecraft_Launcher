import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
Rectangle {
    id: page
    required property var colors
    required property real graphWidth
    required property real graphHeight
    property var nodes: []
    property var edges: []
    property string summary
    property string message
    property bool optional
    property bool focusOnly
    property bool embedded
    signal find(string query)
    signal pick(string key)
    signal center(real x, real y)
    signal back()
    color: colors.bg1
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 12
        Text { text: page.summary; color: page.colors.text }
        Flow {
            Layout.fillWidth: true; Layout.preferredHeight: implicitHeight; spacing: 5
            ActionButton { colors: page.colors; text: "返回 Mod 列表"; visible: page.embedded; onClicked: page.back() }
            AppTextField { placeholderText: "按名称或 Mod ID 搜索"; onAccepted: page.find(text) }
            ActionButton { colors: page.colors; text: "适应"; onClicked: canvas.fit() }
            ActionButton { colors: page.colors; text: "＋"; onClicked: canvas.zoomAt(1.2,canvas.width/2,canvas.height/2) }
            ActionButton { colors: page.colors; text: "－"; onClicked: canvas.zoomAt(1/1.2,canvas.width/2,canvas.height/2) }
            ActionButton { colors: page.colors; text: "显示可选依赖"; selected: page.optional; onClicked: page.optional = !page.optional }
            ActionButton { colors: page.colors; text: "专注模式"; selected: page.focusOnly; onClicked: page.focusOnly = !page.focusOnly }
            ActionButton { colors: page.colors; text: "取消高亮"; onClicked: page.pick("") }
        }
        Canvas {
            id: canvas; objectName: "modGraphCanvas"; Layout.fillWidth: true; Layout.fillHeight: true; clip: true
            property real zoom: 1
            property real dx: 0
            property real dy: 0
            function fit(preferReadable) {
                let fitted = Math.min(width/page.graphWidth,height/page.graphHeight)
                zoom = Math.max(preferReadable === true ? .75 : .01, fitted)
                dx=(width-page.graphWidth*zoom)/2; dy=(height-page.graphHeight*zoom)/2; requestPaint()
            }
            onWidthChanged: fit(true)
            onHeightChanged: fit(true)
            function zoomAt(f,x,y) {
                let next=Math.max(.01,Math.min(8,zoom*f))
                dx=x-(x-dx)*next/zoom; dy=y-(y-dy)*next/zoom; zoom=next; requestPaint()
            }
            function panBy(x,y) {
                dx+=x; dy+=y; requestPaint()
            }
            Connections {
                target: page
                function onNodesChanged() { canvas.requestPaint() }
                function onEdgesChanged() { canvas.requestPaint() }
                function onCenter(x,y) { canvas.zoom=Math.min(8,Math.max(1,canvas.zoom*1.28)); canvas.dx=canvas.width/2-x*canvas.zoom; canvas.dy=canvas.height/2-y*canvas.zoom; canvas.requestPaint() }
            }
            onPaint: {
                let c=getContext("2d"); c.reset(); c.fillStyle="#1e2430"; c.fillRect(0,0,width,height)
                c.translate(dx,dy); c.scale(zoom,zoom)
                for(let e of page.edges) {
                    c.globalAlpha=e.alpha; c.strokeStyle=e.color; c.lineWidth=2; c.setLineDash(e.dash?[5,4]:[])
                    c.beginPath(); c.moveTo(e.x,e.y); c.lineTo(e.tx,e.ty); c.stroke()
                    let angle=Math.atan2(e.ty-e.y,e.tx-e.x), x=(e.tx+e.x)/2,y=(e.ty+e.y)/2
                    c.setLineDash([]); c.beginPath(); c.moveTo(x-9*Math.cos(angle-.5),y-9*Math.sin(angle-.5)); c.lineTo(x,y); c.lineTo(x-9*Math.cos(angle+.5),y-9*Math.sin(angle+.5)); c.stroke()
                }
                c.font="13px sans-serif"; c.textAlign="center"; c.textBaseline="middle"
                for(let n of page.nodes) {
                    c.globalAlpha=n.alpha; c.fillStyle=n.color; c.fillRect(n.x-n.w/2,n.y-n.h/2,n.w,n.h)
                    c.fillStyle="#101620"
                    for(let i=0;i<n.lines.length;i++) c.fillText(n.lines[i],n.x,n.y+(i-(n.lines.length-1)/2)*15)
                }
            }
            WheelHandler {
                objectName: "modGraphTouchpadWheel"
                acceptedDevices: PointerDevice.TouchPad
                onWheel: event => {
                    let x=event.pixelDelta.x, y=event.pixelDelta.y
                    if (x===0 && y===0) { x=event.angleDelta.x/3; y=event.angleDelta.y/3 }
                    canvas.panBy(x,y)
                }
            }
            WheelHandler {
                objectName: "modGraphMouseWheel"
                acceptedDevices: PointerDevice.Mouse
                onWheel: event=>canvas.zoomAt(event.angleDelta.y>0?1.15:1/1.15,event.x,event.y)
            }
            PinchHandler {
                id: trackpadPinch
                objectName: "modGraphPinch"
                acceptedDevices: PointerDevice.TouchPad | PointerDevice.TouchScreen
                target: null
                rotationAxis.enabled: false
                onScaleChanged: delta=>{if(delta>0)canvas.zoomAt(delta,centroid.position.x,centroid.position.y)}
                onTranslationChanged: delta=>canvas.panBy(delta.x,delta.y)
            }
            MouseArea {
                anchors.fill: parent; property real lastX; property real lastY; property real movement
                onPressed: m=>{lastX=m.x;lastY=m.y;movement=0}
                onPositionChanged: m=>{if(pressed){canvas.panBy(m.x-lastX,m.y-lastY);movement+=Math.abs(m.x-lastX)+Math.abs(m.y-lastY);lastX=m.x;lastY=m.y}}
                onClicked: m=>{if(movement<5){let x=(m.x-canvas.dx)/canvas.zoom,y=(m.y-canvas.dy)/canvas.zoom;let n=page.nodes.find(v=>Math.abs(x-v.x)<=v.w/2&&Math.abs(y-v.y)<=v.h/2);page.pick(n?n.key:"")}}
            }
        }
        Text { Layout.fillWidth: true; text: page.message || "蓝色为已装，灰色为禁用，红色为缺失。实线为必需依赖，红色虚线为冲突。"; color: page.colors.text; wrapMode: Text.Wrap; textFormat: Text.PlainText }
    }
}
