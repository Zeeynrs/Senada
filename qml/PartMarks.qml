import QtQuick

// The song's favorite parts (senada/parts.py) along a seek bar: soft bands of the accent
// colour, the part playing a little brighter. Only draws: the seek bar around it seeks.
Item {
    id: m
    property var parts: []
    property real span: 0          // the song's length in ms (where the bar ends)
    property color color: Theme.primary
    property int current: -1       // the part playing (player.partIndex)
    property real bandHeight: height
    property real bandRadius: -1   // -1: round ends
    property real strength: 1      // how strongly the bands show (lower under busy seek bar styles)
    visible: span > 0 && !!parts && parts.length > 0

    Repeater {
        model: m.visible ? m.parts : []
        Rectangle {
            required property var modelData
            required property int index
            readonly property real x0: Math.max(0, Math.min(1, modelData.startMs / m.span)) * m.width
            readonly property real x1: Math.max(0, Math.min(1, modelData.endMs / m.span)) * m.width
            x: x0
            y: (m.height - height) / 2
            width: Math.max(4, x1 - x0)
            height: m.bandHeight
            radius: m.bandRadius >= 0 ? m.bandRadius : Math.min(height, width) / 2
            color: Theme.alpha(m.color, (index === m.current ? 0.36 : 0.22) * m.strength)
            Behavior on color { ColorAnimation { duration: 200 } }
            Behavior on height { NumberAnimation { duration: 120 } }
        }
    }
}
