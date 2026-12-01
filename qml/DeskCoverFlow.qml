import QtQuick
import QtQuick.Controls
import QtQuick.Effects

// Desktop cover flow. The playing song starts in the middle. The wheel moves the selection
// through the queue and recent playback, while clicking a cover activates its song.
Item {
    id: flow
    property bool active: true
    property color tint: "#ff8a3d"
    readonly property var s: player ? player.state : ({})
    // the outermost cards (their middle 1.64 cards out, 0.88 of the size) must still fit
    readonly property real side: Math.round(Math.max(80, Math.min(height - 70, width / 2 / 2.1 - 20, 300)))
    readonly property int reach: 2   // cards on each side

    readonly property var previousTracks: player ? player.played : []
    readonly property var upcomingTracks: player ? player.queue : []
    readonly property int firstOffset: -previousTracks.length
    readonly property int lastOffset: upcomingTracks.length
    property int focusOffset: 0
    property real wheelPile: 0
    onActiveChanged: if (!active) resetFocus()
    onFirstOffsetChanged: focusOffset = boundedOffset(focusOffset)
    onLastOffsetChanged: focusOffset = boundedOffset(focusOffset)
    Connections {
        target: player
        function onTrackChanged() { flow.resetFocus() }
    }

    function boundedOffset(offset) {
        return Math.max(firstOffset, Math.min(lastOffset, offset))
    }

    function resetFocus() {
        focusOffset = 0
        wheelPile = 0
    }

    function trackAt(offset) {
        if (offset < 0) return previousTracks[offset - firstOffset]
        if (offset > 0) return upcomingTracks[offset - 1]
        return s
    }

    // Offsets are relative to the playing song. Positions are relative to the focused card.
    readonly property var cards: {
        if (!active || !s.hasTrack)
            return []
        const first = boundedOffset(focusOffset - reach)
        const last = boundedOffset(focusOffset + reach)
        const out = []
        for (let offset = first; offset <= last; ++offset)
            out.push({ track: trackAt(offset), offset: offset })
        return out
    }

    // the size of a card and of its place, by how far it is from the middle
    readonly property real cardWidth: side + 20
    readonly property real cardHeight: side + 78
    function scaleAt(away) { return away === 0 ? 1 : away === 1 ? 0.94 : 0.88 }
    // close together: the inner edge of each card just tucks under the one nearer the middle
    function shiftAt(away) { return away === 0 ? 0 : cardWidth * (away === 1 ? 0.88 : 1.64) }
    // where the leftmost card starts as drawn, and where the cards end below (for the dots)
    readonly property real leftEdge: {
        const away = cards.length > 0 ? Math.abs(cards[0].offset - focusOffset) : 0
        return width / 2 - shiftAt(away) - cardWidth * scaleAt(away) / 2
    }
    readonly property real bottomEdge: (height + cardHeight) / 2

    // a turn about the upright axis through (cx, cy), seen from close by: Qt's Rotation looks from
    // far away, which leaves cards this size nearly flat; here the eye is a few cards away
    readonly property real eye: side * 2.6
    function turned(degrees, cx, cy) {
        if (degrees === 0)
            return Qt.matrix4x4()
        const angle = degrees * Math.PI / 180
        // Project the turn onto the scene plane. Depth from a 3D rotation would push the
        // outer corners past Qt Quick's GPU clip planes and cut through the frame and artwork.
        const seen = Qt.matrix4x4()
        seen.translate(Qt.vector3d(cx, cy, 0))
        const perspective = seen.times(Qt.matrix4x4(Math.cos(angle), 0, 0, 0,
                                                   0, 1, 0, 0,
                                                   0, 0, 1, 0,
                                                   Math.sin(angle) / eye, 0, 0, 1))
        perspective.translate(Qt.vector3d(-cx, -cy, 0))
        return perspective
    }

    function activate(offset) {
        resetFocus()
        if (offset > 0) player.skip(offset)
        else if (offset < 0) player.back(-offset)
        else if (s.hasTrack) player.togglePlay()
    }

    // Down or right moves the selection forward; up or left moves it back.
    function scrollTracks(event) {
        if (event.phase === Qt.ScrollBegin || event.phase === Qt.ScrollEnd)
            wheelPile = 0
        if (event.phase === Qt.ScrollEnd || event.phase === Qt.ScrollMomentum)
            return

        // One physical notch or 40 pixels of a touchpad gesture is one song.
        const pixels = event.pixelDelta.x !== 0 || event.pixelDelta.y !== 0
        const delta = pixels ? event.pixelDelta : event.angleDelta
        const dominant = Math.abs(delta.x) > Math.abs(delta.y) ? delta.x : delta.y
        wheelPile += dominant / (pixels ? 40 : 120)
        const steps = Math.trunc(wheelPile)
        wheelPile -= steps
        focusOffset = boundedOffset(focusOffset - steps)
    }

    Repeater {
        // Keep the wheel's input items in place as their artwork changes during a gesture.
        model: 2 * flow.reach + 1
        Item {
            id: card
            objectName: "deskFlowCard"
            required property int index
            readonly property int position: index - flow.reach
            readonly property int offset: flow.focusOffset + position
            readonly property int away: Math.abs(position)
            readonly property var track: visible ? flow.trackAt(offset) : ({})
            readonly property real cardScale: flow.scaleAt(away)
            readonly property real shift: flow.shiftAt(away)
            visible: flow.active && !!flow.s.hasTrack && offset >= flow.firstOffset && offset <= flow.lastOffset
            width: flow.cardWidth
            height: flow.cardHeight
            x: flow.width / 2 - width / 2 + Math.sign(position) * shift
            y: (flow.height - height) / 2 - (away === 2 ? flow.side * 0.05 : 0)
            z: 10 - away
            scale: cardScale
            opacity: 0
            Component.onCompleted: opacity = away === 0 ? 1 : away === 1 ? 0.95 : 0.85
            Behavior on opacity { NumberAnimation { duration: 380; easing.type: Easing.OutCubic } }
            // turned in towards you: the outer edge comes forward
            readonly property real turn: away === 0 ? 0 : (position < 0 ? 1 : -1) * (away === 1 ? 32 : 22)
            transform: Matrix4x4 { matrix: flow.turned(card.turn, card.width / 2, card.height / 2) }

            RectangularShadow {
                anchors.fill: parent
                radius: 18
                offset.y: 16
                blur: 40
                spread: -6
                color: card.away === 0 ? Qt.rgba(flow.tint.r, flow.tint.g, flow.tint.b, 0.35) : Qt.rgba(0, 0, 0, 0.55)
            }
            Rectangle {
                anchors.fill: parent
                radius: 18
                color: Qt.rgba(0.1, 0.11, 0.13, card.away === 0 ? 0.62 : 0.72)
                border.width: card.away === 0 ? 1.5 : 1
                border.color: card.away === 0 ? Qt.rgba(1, 1, 1, 0.32) : Qt.rgba(1, 1, 1, 0.14)
            }
            Cover {
                id: art
                x: 10
                y: 10
                width: flow.side
                height: flow.side
                radius: 12
                source: card.away === 0 ? Theme.hiRes(card.track.imageLarge || card.track.image, 800)
                                        : (card.track.image || card.track.imageSmall || "")
                fallback: card.track.image || card.track.imageSmall || ""
            }
            Column {
                anchors.left: art.left
                anchors.right: art.right
                anchors.top: art.bottom
                anchors.topMargin: 10
                spacing: 1
                Label {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    text: card.track.name || ""
                    color: "#ffffff"
                    font.pixelSize: Math.round(Math.max(15, Math.min(22, flow.side * 0.055)))   // grows with the card
                    font.weight: Font.Bold
                    elide: Text.ElideRight
                }
                Label {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    text: card.track.artists || ""
                    color: Qt.rgba(1, 1, 1, 0.65)
                    font.pixelSize: Math.round(Math.max(12, Math.min(16, flow.side * 0.04)))
                    elide: Text.ElideRight
                }
            }
            // the cards away from the middle in a little shade
            Rectangle {
                anchors.fill: parent
                radius: 18
                visible: card.away > 0
                color: Qt.rgba(0, 0, 0, hover.hovered ? 0.05 : 0.22)
                Behavior on color { ColorAnimation { duration: 140 } }
            }
            HoverHandler { id: hover; blocking: true; cursorShape: Qt.PointingHandCursor }
            TapHandler {
                gesturePolicy: TapHandler.WithinBounds
                onTapped: flow.activate(card.offset)
            }
            MouseArea {
                anchors.fill: parent
                acceptedButtons: Qt.NoButton
                onWheel: (event) => flow.scrollTracks(event)
            }
            ToolTip.visible: hover.hovered && card.offset !== 0
            ToolTip.delay: 500
            ToolTip.text: card.offset < 0 ? I18n.t("Play again") : I18n.t("Play now")
        }
    }
}
