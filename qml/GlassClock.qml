import QtQuick
import QtQuick.Effects

// The time in large, heavy, rounded figures of frosted glass (the Desktop full view,
// DeskPlayer.qml), like a phone's lock screen: each figure shows what is behind it (the music
// video or the cover, `backdrop`) blurred and a little lighter, under a milky tint with a bright
// rim, over a soft shadow. Without a GPU the figures are plain and nearly white.
// The font is Nunito (qml/fonts, SIL Open Font License, see Nunito-OFL.txt).
Item {
    id: glassClock
    property string text: "0:00"
    property real pixelSize: 180
    property Item backdrop: null
    readonly property bool glass: backdrop !== null && GraphicsInfo.api !== GraphicsInfo.Software
    readonly property real pad: 40   // room around the figures for the blur and the shadow
    readonly property string family: nunito.status === FontLoader.Ready ? nunito.name : ""
    readonly property real longestTimeWidth: timeMetrics.advanceWidth
    implicitWidth: figures.implicitWidth
    implicitHeight: figures.implicitHeight

    FontLoader { id: nunito; source: "fonts/Nunito.ttf" }
    TextMetrics { id: timeMetrics; font: figures.font; text: "00:00" }

    // the figures (an inline component sees nothing of this file: it is given the size and font)
    component Figures: Text {
        property real size: 180
        property string family
        font.family: family
        font.pixelSize: size
        font.weight: Font.Black
        font.features: { "tnum": 1 }
        lineHeightMode: Text.FixedHeight
        lineHeight: Math.round(size * 1.02)
    }

    // the plain figures, which also give the size (shown as they are without the glass)
    Figures {
        id: figures
        objectName: "glassClockFigures"
        text: glassClock.text
        size: glassClock.pixelSize
        family: glassClock.family
        color: Qt.rgba(1, 1, 1, 0.9)
        opacity: glassClock.glass ? 0 : 1
    }

    // ---- the glass ----
    // the figures' shape with room around it, to cut the glass and cast the shadow
    Item {
        id: shape
        x: -glassClock.pad
        y: -glassClock.pad
        width: glassClock.width + glassClock.pad * 2
        height: glassClock.height + glassClock.pad * 2
        visible: false
        layer.enabled: glassClock.glass
        Figures { x: glassClock.pad; y: glassClock.pad; text: glassClock.text; size: glassClock.pixelSize; family: glassClock.family; color: "white" }
    }
    MultiEffect {  // the shadow
        visible: glassClock.glass
        x: shape.x
        y: shape.y + Math.round(glassClock.pixelSize * 0.03)
        width: shape.width
        height: shape.height
        source: shape
        colorization: 1
        colorizationColor: "black"
        blurEnabled: true
        blur: 0.7
        blurMax: 32
        opacity: 0.3
        autoPaddingEnabled: false
    }
    // what is behind the figures, taken from the backdrop where the clock stands
    ShaderEffectSource {
        id: behind
        visible: false
        sourceItem: glassClock.backdrop
        live: true
        readonly property point at: {
            // mapToItem alone does not follow the clock's ancestors moving
            let item = glassClock, moved = 0
            while (item) { moved += item.x + item.y; item = item.parent }
            return glassClock.backdrop ? glassClock.mapToItem(glassClock.backdrop, 0, 0) : Qt.point(0, 0)
        }
        sourceRect: Qt.rect(at.x - glassClock.pad, at.y - glassClock.pad, shape.width, shape.height)
    }
    MultiEffect {  // ... blurred, lighter and cut to the figures
        visible: glassClock.glass
        anchors.fill: shape
        source: behind
        autoPaddingEnabled: false
        blurEnabled: true
        blur: 1.0
        blurMax: 40
        brightness: 0.32
        saturation: 0.15
        maskEnabled: true
        maskSource: shape
        maskThresholdMin: 0.5
        maskSpreadAtMin: 1.0
    }
    // a milky tint and a bright rim over the glass
    Figures {
        visible: glassClock.glass
        text: glassClock.text
        size: glassClock.pixelSize
        family: glassClock.family
        color: Qt.rgba(1, 1, 1, 0.14)
        style: Text.Outline
        styleColor: Qt.rgba(1, 1, 1, 0.42)
    }
}
