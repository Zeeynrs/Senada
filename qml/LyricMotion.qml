import QtQuick

// How a lyric list moves on to the next sung line (Settings → Lyrics → Line motion):
//   slide   the list scrolls there (moveDuration), as it always has
//   spring  the list jumps there at once and tells its rows how far (jumped): each row starts
//           where it was and springs after, the rows further down a little later
//   none    the list jumps there at once
// Only moves that follow the sung line count, not the user scrolling or a seek far away.
Item {
    id: motion
    property Flickable list
    property string mode: Theme.lyricsMotion
    readonly property int moveDuration: mode === "slide" ? 220 : 0
    property bool paused: false      // the user is scrolling: their moves are not jumps
    signal jumped(real delta)

    property real lastY: 0
    property bool following: false   // the sung line just changed: the list follows it
    // the list may follow the new line before this hears of it (the same signal moves both):
    // a move just before the line changed counts too
    property real unclaimed: 0
    property real unclaimedAt: 0
    function claim(delta) {
        if (mode === "spring" && !paused && delta !== 0 && !list.moving && Math.abs(delta) < list.height * 0.6)
            jumped(delta)
    }
    Connections {
        target: typeof lyrics !== "undefined" ? lyrics : null
        function onCurrentChanged() {
            motion.following = true
            settle.restart()
            if (Date.now() - motion.unclaimedAt < 50)
                motion.claim(motion.unclaimed)
            motion.unclaimed = 0
        }
    }
    Timer { id: settle; interval: 160; onTriggered: motion.following = false }
    Connections {
        target: motion.list
        function onContentYChanged() {
            const delta = motion.list.contentY - motion.lastY
            motion.lastY = motion.list.contentY
            if (motion.following) {
                motion.claim(delta)
                return
            }
            // only the latest move: a jump is one move, scrolling many
            motion.unclaimed = motion.paused ? 0 : delta
            motion.unclaimedAt = Date.now()
        }
    }
    Component.onCompleted: if (list) lastY = list.contentY
}
