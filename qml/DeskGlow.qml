import QtQuick
import QtQuick.Particles
import QtQuick.Shapes

// The glowing frame of the Desktop full view (DeskPlayer.qml), always on the move: each edge of
// the window glows in the colour of the cover and breathes at its own pace, like a fire that is
// never quite still; two bright lights run round the frame the opposite ways, cross and part;
// and sparks drift off it like embers. The sparks need a GPU; with the software renderer the
// light and the runners are drawn without them.
Item {
    id: glow
    property color tint: "#ff8a3d"
    property bool running: true
    property bool vivid: false
    readonly property real depth: Math.max(60, Math.min(width, height) * 0.1)
    readonly property color bright: Qt.rgba(Math.min(1, tint.r * 1.2 + 0.18), Math.min(1, tint.g * 1.2 + 0.12),
                                            Math.min(1, tint.b * 1.2 + 0.05), 1)

    // a band of light along one edge, breathing on its own
    component Edge: Rectangle {
        id: edge
        property bool across: true   // along the top or the bottom (else a side)
        property bool flip: false    // bright at the end instead of the start
        property color tint
        property bool running: true
        property int pace: 3000      // one breath in, in ms (each edge its own, so they drift apart)
        property real low: 0.35
        property real high: 0.95
        opacity: low
        SequentialAnimation on opacity {
            running: edge.running
            loops: Animation.Infinite
            NumberAnimation { to: edge.high; duration: edge.pace; easing.type: Easing.InOutSine }
            NumberAnimation { to: edge.low; duration: edge.pace * 1.3; easing.type: Easing.InOutSine }
        }
        // strong at the window's edge, gone a band's depth in
        gradient: Gradient {
            orientation: edge.across ? Gradient.Vertical : Gradient.Horizontal
            GradientStop { position: 0; color: Qt.rgba(edge.tint.r, edge.tint.g, edge.tint.b, edge.flip ? 0 : 0.8) }
            GradientStop { position: edge.flip ? 0.75 : 0.25; color: Qt.rgba(edge.tint.r, edge.tint.g, edge.tint.b, 0.22) }
            GradientStop { position: 1; color: Qt.rgba(edge.tint.r, edge.tint.g, edge.tint.b, edge.flip ? 0.8 : 0) }
        }
    }
    // sparks along one edge
    component Embers: Emitter {
        property var sys
        property real length: 0
        system: sys
        emitRate: Math.max(3, length / 80)
        lifeSpan: 2600
        lifeSpanVariation: 1200
        size: 7
        sizeVariation: 5
        endSize: 2
    }

    // ---- the light at the edges ----
    Edge { tint: glow.tint; running: glow.running; pace: 2600; y: 0; width: parent.width; height: glow.depth }
    Edge { tint: glow.tint; running: glow.running; pace: 3400; low: 0.3; y: parent.height - height
           width: parent.width; height: glow.depth; flip: true }
    Edge { tint: glow.tint; running: glow.running; pace: 3000; high: 0.85; x: 0
           width: glow.depth * 0.8; height: parent.height; across: false }
    Edge { tint: glow.tint; running: glow.running; pace: 3800; low: 0.4; x: parent.width - width
           width: glow.depth * 0.8; height: parent.height; across: false; flip: true }
    component HotRim: Rectangle {
        id: rim
        property bool horizontal: true
        property bool reverse: false
        readonly property color pale: Qt.lighter(glow.tint, 1.67)
        visible: glow.vivid
        gradient: Gradient {
            orientation: rim.horizontal ? Gradient.Vertical : Gradient.Horizontal
            GradientStop { position: rim.reverse ? 1 : 0; color: "#fff6eb" }
            GradientStop { position: rim.reverse ? 0.82 : 0.18; color: rim.pale }
            GradientStop { position: rim.reverse ? 0.55 : 0.45; color: Qt.rgba(glow.tint.r, glow.tint.g, glow.tint.b, 0.38) }
            GradientStop { position: rim.reverse ? 0 : 1; color: "transparent" }
        }
    }
    readonly property real rimDepth: Math.max(13, Math.min(35, height * 0.038))
    HotRim { width: parent.width; height: glow.rimDepth; anchors.top: parent.top }
    HotRim { width: parent.width; height: glow.rimDepth; anchors.bottom: parent.bottom; reverse: true }
    HotRim { width: glow.rimDepth; height: parent.height; anchors.left: parent.left; horizontal: false }
    HotRim { width: glow.rimDepth; height: parent.height; anchors.right: parent.right; horizontal: false; reverse: true }
    // a thin bright line right at the edge
    Rectangle {
        anchors.fill: parent
        color: "transparent"
        border.width: 2
        border.color: Qt.rgba(glow.bright.r, glow.bright.g, glow.bright.b, 0.75)
    }

    // ---- two lights running round the frame, the opposite ways ----
    // where a point `t` (0..1) of the way round is on the frame, from the top left corner clockwise
    function along(t) {
        const w = width, h = height, total = 2 * (w + h)
        let d = ((t % 1) + 1) % 1 * total
        if (d < w) return Qt.point(d, 0)
        d -= w
        if (d < h) return Qt.point(w, d)
        d -= h
        if (d < w) return Qt.point(w - d, h)
        d -= w
        return Qt.point(0, h - d)
    }
    component Runner: Item {
        id: runner
        property real t: 0            // how far round the frame
        property real size: 220
        property color tint
        property point at
        x: at.x - width / 2
        y: at.y - height / 2
        width: size
        height: size
        // a soft round glow, bright in the middle and gone at the rim
        Shape {
            anchors.fill: parent
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeColor: "transparent"
                fillGradient: RadialGradient {
                    centerX: runner.size / 2; centerY: runner.size / 2; centerRadius: runner.size / 2
                    focalX: centerX; focalY: centerY
                    GradientStop { position: 0; color: Qt.rgba(runner.tint.r, runner.tint.g, runner.tint.b, 0.95) }
                    GradientStop { position: 0.18; color: Qt.rgba(runner.tint.r, runner.tint.g, runner.tint.b, 0.6) }
                    GradientStop { position: 0.5; color: Qt.rgba(runner.tint.r, runner.tint.g, runner.tint.b, 0.18) }
                    GradientStop { position: 1; color: Qt.rgba(runner.tint.r, runner.tint.g, runner.tint.b, 0) }
                }
                PathAngleArc {
                    centerX: runner.size / 2; centerY: runner.size / 2
                    radiusX: runner.size / 2; radiusY: runner.size / 2
                    startAngle: 0; sweepAngle: 360
                }
            }
        }
    }
    Runner {
        id: runnerA
        tint: glow.bright
        size: glow.depth * 2.6
        at: glow.along(t)
        NumberAnimation on t {
            running: glow.running
            loops: Animation.Infinite
            from: 0; to: 1
            duration: 14000
        }
    }
    Runner {
        id: runnerB
        tint: glow.tint
        size: glow.depth * 2.1
        at: glow.along(t)
        NumberAnimation on t {
            running: glow.running
            loops: Animation.Infinite
            from: 1.5; to: 0.5   // the other way round, starting across the frame
            duration: 19000
        }
    }

    // ---- the sparks ----
    Loader {
        anchors.fill: parent
        active: glow.running && GraphicsInfo.api !== GraphicsInfo.Software
        sourceComponent: Item {
            ParticleSystem { id: sparks }
            ImageParticle {
                system: sparks
                source: "qrc:///particleresources/glowdot.png"
                color: Qt.lighter(glow.tint, 1.3)
                colorVariation: 0.15
                alpha: 0.85
                entryEffect: ImageParticle.Fade
            }
            // along each edge, drifting into the window
            Embers { sys: sparks; x: 0; y: 0; width: parent.width; height: 8; length: width
                     velocity: AngleDirection { angle: 90; angleVariation: 35; magnitude: 26; magnitudeVariation: 18 } }
            Embers { sys: sparks; x: 0; y: parent.height - 8; width: parent.width; height: 8; length: width
                     velocity: AngleDirection { angle: 270; angleVariation: 35; magnitude: 30; magnitudeVariation: 20 } }
            Embers { sys: sparks; x: 0; y: 0; width: 8; height: parent.height; length: height
                     velocity: AngleDirection { angle: 0; angleVariation: 35; magnitude: 24; magnitudeVariation: 16 } }
            Embers { sys: sparks; x: parent.width - 8; y: 0; width: 8; height: parent.height; length: height
                     velocity: AngleDirection { angle: 180; angleVariation: 35; magnitude: 24; magnitudeVariation: 16 } }
            // and a trail behind each runner
            Emitter {
                system: sparks
                x: runnerA.at.x - 20; y: runnerA.at.y - 20; width: 40; height: 40
                emitRate: 26; lifeSpan: 1800; lifeSpanVariation: 600
                size: 8; sizeVariation: 5; endSize: 2
                velocity: AngleDirection { angleVariation: 180; magnitude: 30; magnitudeVariation: 20 }
            }
            Emitter {
                system: sparks
                x: runnerB.at.x - 20; y: runnerB.at.y - 20; width: 40; height: 40
                emitRate: 20; lifeSpan: 1800; lifeSpanVariation: 600
                size: 7; sizeVariation: 5; endSize: 2
                velocity: AngleDirection { angleVariation: 180; magnitude: 30; magnitudeVariation: 20 }
            }
        }
    }
}
