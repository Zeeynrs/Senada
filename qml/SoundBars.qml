import QtQuick

// Bars that move with the music, for the mini player (MiniPlayer.qml): a few in the wave style
// and on the tucked island, a long row hanging under the notch style. From cava when it runs
// (visualizer.active, see AppShell.qml); without it, a calm rhythm that only moves while the
// song plays.
Item {
    id: sb
    property bool running: false
    property bool playing: false
    property color color: "white"
    property int count: 5
    property real barWidth: 4
    property real gap: 3
    property bool hang: false       // the bars hang from the top edge instead of standing centred
    property real rest: 0.15        // a bar's height while nothing plays (share of the height)
    property var levels: []
    property var targets: []
    readonly property int pace: 5   // the random rhythm: bars change in this many different paces

    function fill(v) { return Array.from({ length: sb.count }, () => v) }
    onCountChanged: { levels = fill(rest); targets = fill(0.2) }
    Component.onCompleted: { levels = fill(rest); targets = fill(0.2) }

    FrameAnimation {
        running: sb.running && (sb.playing || sb.levels.some(v => v > sb.rest + 0.01))
        onTriggered: {
            const dt = Math.min(0.05, frameTime)
            const live = visualizer && visualizer.active ? (visualizer.bars || []) : []
            const next = sb.levels.slice()
            const targets = sb.targets.slice()
            for (let i = 0; i < sb.count; i++) {
                let goal
                if (!sb.playing) {
                    goal = sb.rest
                } else if (live.length > 0) {
                    // a band of the spectrum per bar, low on the left
                    const from = Math.floor(i * live.length / sb.count)
                    const to = Math.max(from + 1, Math.floor((i + 1) * live.length / sb.count))
                    let peak = 0
                    for (let j = from; j < to; j++) peak = Math.max(peak, live[j] || 0)
                    goal = sb.rest + (1 - sb.rest) * Math.min(1, peak * 1.4)
                } else {
                    // a new random height for a bar every so often, each at its own pace
                    if (Math.random() < dt * (3 + i % sb.pace))
                        targets[i] = 0.25 + Math.random() * 0.75
                    goal = targets[i]
                }
                next[i] += (goal - next[i]) * Math.min(1, dt * 14)
            }
            sb.targets = targets
            sb.levels = next
        }
    }
    Row {
        anchors.horizontalCenter: parent.horizontalCenter
        height: sb.height
        spacing: sb.gap
        Repeater {
            model: sb.count
            Rectangle {
                required property int index
                y: sb.hang ? 0 : (sb.height - height) / 2
                width: sb.barWidth
                height: Math.max(sb.barWidth, sb.height * (sb.levels[index] || sb.rest))
                radius: sb.barWidth / 2
                color: sb.color
            }
        }
    }
}
