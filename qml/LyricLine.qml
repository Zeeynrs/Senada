import QtQuick
import QtQuick.Controls
import QtQuick.Effects

// One line of lyrics drawn the way Settings → Lyrics → Appearance says (Theme.lyrics*): its
// size, font and alignment, and how the sung line stands out: "bright" (only brighter),
// "glow" (a soft light around it) or "karaoke" (filled in while it is sung: word by word with
// the singer when the lyrics are timed per word, otherwise evenly up to the line's estimated
// end, or where the next line starts). Used by the lyric lists: the side panel, the visualizer
// full view and the open mini player.
Label {
    id: ll
    // { t: start in ms, text, words?: [{ t, d, text }], end?: when its singing is about over } (senada/lyrics.py)
    property var line: ({})
    property real nextT: -1          // when the next line starts (karaoke fills up until then without an end)
    property bool current: false
    property bool past: false
    property bool synced: true
    property real baseSize: 20
    property color activeColor: "#ffffff"
    property color restColor: Qt.rgba(1, 1, 1, 0.36)
    property color pastColor: restColor
    // karaoke: the part of the sung line still to come (default: a dim copy of activeColor, for a
    // dark background); glow: how strong the light is (lower it on a light background)
    property color unsungColor: Qt.rgba(activeColor.r * 0.45, activeColor.g * 0.45, activeColor.b * 0.45, 1)
    property real glowOpacity: 0.85
    property real position: karaoke && typeof lyrics !== "undefined" && lyrics ? lyrics.position : 0
    // whether the song plays on: the clock runs between position reports only then (the
    // preview in Settings has no player and always plays)
    property bool playing: typeof player !== "undefined" && player ? !!player.state.isPlaying : true

    readonly property string plain: (line && line.text) || "♪"
    readonly property bool karaoke: Theme.lyricsHighlight === "karaoke" && current && synced
    readonly property var words: (line && line.words) || []

    // ---- the karaoke clock --------------------------------------------------------------
    // mpv reports where the song is ~16 times a second (4 while Senada is not in view). Between
    // two reports the fill runs on by itself, every frame, at the pace the reports come in
    // (which follows the playback speed), so it moves smoothly with the singer instead of in
    // steps that trail behind. It never runs more than maxAheadMs past the last report, and
    // does not go back when a report is a touch behind the clock it ran on, only when the song
    // itself went back (a seek, the lyrics made earlier) or paused.
    readonly property int seekMs: 1500      // a bigger jump than this is a seek: follow it at once
    readonly property int backMs: 150       // reports never go back by themselves: more than this is a step back
    readonly property int maxAheadMs: 400   // longest the clock runs on without a report
    property real clock: position           // what the fill follows
    property real reported: 0               // the last reported position …
    property real reportedAt: 0             // … and when it came (Date.now())
    property real pace: 1                   // song ms per real ms, measured from the reports

    function follow() {
        const now = Date.now()
        const moved = position - reported, took = now - reportedAt
        if (playing && reportedAt > 0 && took > 30 && took < 1000 && moved > 0 && moved < took * 4)
            pace = Math.max(0.25, Math.min(4, pace + (moved / took - pace) * 0.3))
        const jumped = Math.abs(position - clock) > seekMs || moved < -backMs
        reported = position
        reportedAt = now
        clock = !playing || jumped ? position : Math.max(clock, position)
    }
    onPositionChanged: follow()
    onPlayingChanged: follow()
    onKaraokeChanged: if (karaoke) { reportedAt = 0; clock = position; follow() }

    FrameAnimation {
        running: ll.karaoke && ll.playing && ll.reportedAt > 0
        onTriggered: {
            const ahead = Math.min(ll.maxAheadMs, (Date.now() - ll.reportedAt) * ll.pace)
            ll.clock = Math.max(ll.clock, ll.reported + ahead)
        }
    }

    // how many letters of the line are sung: the words already over, and the one being sung
    // so far; without word timing, an even share of the time until the line's end
    readonly property int sungLetters: {
        if (!karaoke)
            return 0
        if (words.length > 0) {
            let n = 0
            for (let i = 0; i < words.length; i++) {
                const w = words[i]
                if (clock >= w.t + w.d) {
                    n += w.text.length
                    continue
                }
                if (clock > w.t && w.d > 0)
                    n += Math.round(w.text.replace(/\s+$/, "").length * (clock - w.t) / w.d)
                break
            }
            return n
        }
        const start = line.t || 0
        const end = line.end > start ? line.end : nextT > start ? nextT : start + 4000
        return Math.round(plain.length * Math.max(0, Math.min(1, (clock - start) / (end - start))))
    }
    function esc(s) { return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;") }
    function hex(c) {   // #rrggbb for rich text (an alpha would be read as part of the colour)
        const h = v => ("0" + Math.round(v * 255).toString(16)).slice(-2)
        return "#" + h(c.r) + h(c.g) + h(c.b)
    }
    // karaoke: the part already sung in full colour, the rest a dim version of the same colour
    readonly property string sungSoFar: {
        const n = sungLetters
        return '<font color="' + hex(activeColor) + '">' + esc(plain.slice(0, n)) + '</font>'
             + '<font color="' + hex(unsungColor) + '">' + esc(plain.slice(n)) + '</font>'
    }

    text: karaoke ? sungSoFar : plain
    textFormat: karaoke ? Text.StyledText : Text.PlainText
    wrapMode: Text.WordWrap
    color: current ? activeColor : past ? pastColor : restColor
    font.pixelSize: Math.round(baseSize * Theme.lyricsScale)
    font.family: Theme.lyricsSerif ? "Georgia" : Qt.application.font.family
    horizontalAlignment: Theme.lyricsCentered ? Text.AlignHCenter : Text.AlignLeft

    // glow: a soft light of the accent (white without one) around the sung line
    layer.enabled: Theme.lyricsHighlight === "glow" && current && synced
    layer.effect: MultiEffect {
        shadowEnabled: true
        shadowColor: Theme.accented ? Theme.primary : "#ffffff"
        shadowBlur: 0.9
        shadowOpacity: ll.glowOpacity
        shadowHorizontalOffset: 0
        shadowVerticalOffset: 0
        blurMax: 24
    }
}
