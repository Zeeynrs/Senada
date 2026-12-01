import QtQuick

Canvas {
    id: grid
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onPaint: {
        const ctx = getContext("2d")
        ctx.reset()
        ctx.clearRect(0, 0, width, height)
        const step = Math.max(16, Math.round(height * 0.032))
        const rim = ctx.createLinearGradient(0, 0, width, 0)
        rim.addColorStop(0, "#0e9176")
        rim.addColorStop(0.18, "#165d60")
        rim.addColorStop(0.43, "#192c63")
        rim.addColorStop(0.66, "#172c5c")
        rim.addColorStop(0.86, "#10656b")
        rim.addColorStop(1, "#11a5ac")
        ctx.fillStyle = rim
        for (let y = step / 2; y < height; y += step) {
            for (let x = step / 2; x < width; x += step) {
                const edge = Math.abs(2 * x / width - 1)
                const light = Math.sin(x * 0.031 + y * 0.027) * Math.cos(y * 0.041 - x * 0.009)
                const strength = Math.max(0.07, Math.min(0.82, 0.32 + 0.34 * edge + 0.23 * light))
                const radius = step * (0.29 + 0.045 * light)
                ctx.globalAlpha = strength * 0.29
                ctx.beginPath()
                ctx.arc(x, y, radius * 1.27, 0, 2 * Math.PI)
                ctx.fill()
                ctx.globalAlpha = strength
                ctx.beginPath()
                ctx.arc(x, y, radius, 0, 2 * Math.PI)
                ctx.fill()
            }
        }
    }
}
