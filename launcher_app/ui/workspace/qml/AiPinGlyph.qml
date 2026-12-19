import QtQuick

Canvas {
    id: glyph
    required property color strokeColor

    onStrokeColorChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onPaint: {
        const ctx = getContext("2d")
        ctx.reset()
        ctx.clearRect(0, 0, width, height)
        ctx.save()
        ctx.scale(width / 32, height / 36)
        ctx.strokeStyle = glyph.strokeColor
        ctx.lineWidth = 2
        ctx.lineCap = "round"
        ctx.lineJoin = "round"
        ctx.beginPath()
        ctx.moveTo(16, 32)
        ctx.bezierCurveTo(13, 26, 7, 21, 7, 16)
        ctx.bezierCurveTo(7, 4, 25, 4, 25, 16)
        ctx.bezierCurveTo(25, 21, 19, 26, 16, 32)
        ctx.stroke()
        ctx.beginPath()
        ctx.arc(16, 15, 3, 0, Math.PI * 2)
        ctx.stroke()
        ctx.restore()
    }
}
