import QtQuick
import QtQuick.Shapes

Item {
    id: ball
    required property var colors
    property int activeTasks: 0
    property int confirmations: 0
    property bool persistentFailure: false
    property bool failed: false
    property bool completed: false
    property bool waiting: true
    property bool pressed: false
    property real progress: 0
    property bool keyboardFocus: false
    property bool interactive: false
    property string tip: ""
    signal clicked()
    signal dragFinished(real relativeX, real relativeY)
    readonly property bool counting: !persistentFailure && (activeTasks > 0 || confirmations > 0)
    readonly property bool spinning: counting && confirmations === 0
    readonly property color ink: persistentFailure || (!counting && failed) ? colors.danger
        : !counting && completed ? colors.success : colors.accent
    readonly property string symbol: persistentFailure ? "×" : counting
        ? (confirmations ? "?" : String(activeTasks)) : failed ? "×" : completed ? "✓" : waiting ? "•••" : "↓"
    HoverHandler { id: hover }
    MouseArea {
        id: mouse
        anchors.fill: parent
        enabled: ball.interactive
        drag.target: ball
        drag.minimumX: 0
        drag.minimumY: 0
        drag.maximumX: Math.max(0, ball.parent ? ball.parent.width - ball.width : 0)
        drag.maximumY: Math.max(0, ball.parent ? ball.parent.height - ball.height : 0)
        onPressed: ball.pressed = true
        onReleased: {
            ball.pressed = false
            const parentItem = ball.parent
            const maxX = Math.max(1, parentItem ? parentItem.width - ball.width : 1)
            const maxY = Math.max(1, parentItem ? parentItem.height - ball.height : 1)
            ball.dragFinished(ball.x / maxX, ball.y / maxY)
        }
        onClicked: ball.clicked()
    }
    Rectangle {
        anchors.fill: parent
        anchors.margins: 3
        radius: width / 2
        color: Qt.alpha(ball.pressed ? ball.colors.btn_bg_pressed : ball.colors.btn_bg, ball.pressed ? 0.96 : 1)
        border.width: 2
        border.color: ball.keyboardFocus ? ball.colors.accent : ball.colors.btn_border
        Rectangle {
            anchors.fill: parent
            radius: parent.radius
            color: ball.colors.accent
            opacity: hover.hovered ? 0.10 : 0
            Behavior on opacity { NumberAnimation { duration: ball.colors.motion ? 120 : 0 } }
        }
    }
    Shape {
        anchors.fill: parent
        visible: ball.spinning || (!ball.counting && !ball.persistentFailure && !ball.waiting && ball.progress > 0)
        property real spinAngle: 0
        rotation: ball.spinning ? spinAngle : 0
        NumberAnimation on spinAngle {
            running: ball.spinning && ball.colors.motion && ball.visible
            from: 0; to: -360; duration: 1800; loops: Animation.Infinite
        }
        ShapePath {
            strokeColor: ball.ink
            strokeWidth: 3
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            PathAngleArc {
                centerX: ball.width / 2; centerY: ball.height / 2
                radiusX: centerX - 4; radiusY: centerY - 4
                startAngle: -90
                sweepAngle: ball.spinning ? 110 : 360 * ball.progress
            }
        }
    }
    Text {
        anchors.centerIn: parent
        text: ball.symbol
        color: ball.ink
        font.pixelSize: ball.counting ? 17 : ball.symbol === "•••" ? 14 : 24
        font.weight: Font.DemiBold
    }
}
