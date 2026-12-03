import QtQuick

// Backing vocal shown under its main lyric line (and under any romanization or translation):
// smaller (~0.7x) and dimmer, aligned to the same duet side as its line, and visible while its
// line is active or within +/-500 ms of its own sung span. Reuses LyricLine so karaoke highlight
// and word effects share the same clock and rendering path.
Item {
    id: bv
    property var bg: null                 // { t, text, words?: [{ t, d, text }], end? }
    property bool parentActive: false
    property real parentEnd: -1           // fallback end when bg has neither end nor words
    property bool synced: true
    property string side: ""              // duet alignment inherited from the parent line
    property real baseSize: 20            // parent line baseSize; drawn at ~0.7x
    property color activeColor: "#ffffff"
    property color restColor: Qt.rgba(1, 1, 1, 0.36)
    property color pastColor: restColor
    property color unsungColor: Qt.rgba(activeColor.r * 0.45, activeColor.g * 0.45, activeColor.b * 0.45, 1)
    property string wordEffect: Theme.lyricsWord
    property string motion: Theme.lyricsMotion
    property real position: hasBg && synced && typeof lyrics !== "undefined" && lyrics ? lyrics.position : 0
    property bool playing: typeof player !== "undefined" && player ? !!player.state.isPlaying : true
    property real leftPadding: 0
    property real rightPadding: 0
    property real topPadding: 2
    property real bottomPadding: 0

    readonly property int windowMs: 500
    readonly property bool hasBg: !!(bg && bg.text && String(bg.text).trim().length > 0)
    readonly property real bgStart: hasBg ? (bg.t || 0) : 0
    readonly property real bgWordEnd: {
        if (!hasBg || !bg.words || bg.words.length === 0)
            return -1
        let end = -1
        for (let i = 0; i < bg.words.length; i++) {
            const w = bg.words[i]
            const wEnd = (w.t || 0) + Math.max(0, w.d || 0)
            if (wEnd > end)
                end = wEnd
        }
        return end
    }
    readonly property real bgEnd: {
        if (!hasBg)
            return 0
        if (bg.end !== undefined && bg.end >= bgStart)
            return bg.end
        if (bgWordEnd >= bgStart)
            return bgWordEnd
        if (parentEnd >= bgStart)
            return parentEnd
        return bgStart
    }
    readonly property bool shown: hasBg && (!synced || parentActive
                                            || (position >= bgStart - windowMs && position <= bgEnd + windowMs))
    readonly property bool animate: motion !== "none"
    readonly property int animMs: shown ? 280 : 340
    readonly property real targetHeight: hasBg ? bgLyric.implicitHeight : 0
    readonly property alias lyricLine: bgLyric

    implicitHeight: height
    height: shown ? targetHeight : 0
    opacity: shown ? 0.72 : 0
    clip: height < targetHeight
    visible: hasBg && (height > 0 || opacity > 0)

    Behavior on height {
        enabled: bv.animate
        NumberAnimation { duration: bv.animMs; easing.type: Easing.InOutCubic }
    }
    Behavior on opacity {
        enabled: bv.animate
        NumberAnimation { duration: bv.animMs; easing.type: Easing.InOutCubic }
    }

    LyricLine {
        id: bgLyric
        objectName: "backingLyricLine"
        width: bv.width
        line: bv.hasBg ? bv.bg : ({})
        side: bv.side
        nextT: bv.bgEnd > bv.bgStart ? bv.bgEnd : bv.parentEnd
        synced: bv.synced
        current: bv.shown && bv.synced
        past: false
        baseSize: Math.max(12 / Math.max(0.1, Theme.lyricsScale), bv.baseSize * 0.7)
        font.weight: Font.DemiBold
        activeColor: bv.activeColor
        restColor: bv.restColor
        pastColor: bv.pastColor
        unsungColor: bv.unsungColor
        glowOpacity: 0
        wordEffect: bv.wordEffect
        position: bv.position
        playing: bv.playing
        leftPadding: bv.leftPadding
        rightPadding: bv.rightPadding
        topPadding: bv.topPadding
        bottomPadding: bv.bottomPadding
    }
}
