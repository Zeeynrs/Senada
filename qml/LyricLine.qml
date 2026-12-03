import QtQuick
import QtQuick.Controls
import QtQuick.Effects

// One line of lyrics drawn the way Settings → Lyrics → Appearance says (Theme.lyrics*): its
// size, font and alignment, and how the sung line stands out: "bright" (only brighter),
// "glow" (a soft light around it) or "karaoke" (filled in while it is sung: word by word with
// the singer when the lyrics are timed per word, otherwise evenly up to the line's estimated
// end, or where the next line starts; that is a guess, so auto picks lyrics timed per word
// where a source has them). The karaoke fill moves smoothly inside the letters, with a soft
// edge, instead of a letter at a time. Its words can also move (Theme.lyricsWord): "rise" lifts
// each word a little as it is sung, "pop" swells the word being sung. Used by the lyric lists:
// the side panel, the visualizer full view and the open mini player. In a duet each line takes
// the side of who sings it.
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
    // karaoke: how the sung words move, "wipe" (not at all), "rise" or "pop" (the mini player,
    // short of room, keeps to "wipe")
    property string wordEffect: Theme.lyricsWord
    property real position: karaoke && typeof lyrics !== "undefined" && lyrics ? lyrics.position : 0
    // whether the song plays on: the clock runs between position reports only then (the
    // preview in Settings has no player and always plays)
    property bool playing: typeof player !== "undefined" && player ? !!player.state.isPlaying : true

    readonly property bool hasBg: !!(line && line.bg && line.bg.text)
    readonly property string plain: (line && line.text) ? line.text : (hasBg ? "" : "♪")
    // a duet (senada/lyrics.py with_duet_sides): the lead voice on the left, the other on the
    // right, the lines sung together in the middle; otherwise as Settings says
    property string side: (line && line.side) || ""
    readonly property var words: (line && line.words) || []
    readonly property bool karaoke: Theme.lyricsHighlight === "karaoke" && current && synced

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

    // how far into the line the singing is, in letters (with a fraction): the words already
    // over, and the part of the one being sung; without word timing, an even share of the time
    // until the line's end
    readonly property real sungChars: {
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
                    n += w.text.replace(/\s+$/, "").length * (clock - w.t) / w.d
                break
            }
            return Math.min(n, plain.length)
        }
        const start = line.t || 0
        const end = line.end > start ? line.end : nextT > start ? nextT : start + 4000
        return plain.length * Math.max(0, Math.min(1, (clock - start) / (end - start)))
    }
    readonly property int sungLetters: Math.round(sungChars)
    // all of it in full colour: sung to the end, or no longer the sung line (the ink fades out)
    readonly property bool allSung: !karaoke || sungChars >= plain.length

    // where the fill is: the row being sung (its top and height) and how far along it. A hidden
    // copy of the line, laid out the same way, tells where each letter is; between two letters
    // the fill goes on in proportion.
    TextEdit {
        id: layoutCopy
        objectName: "karaokeLayout"
        visible: false
        enabled: false
        readOnly: true
        width: ll.width
        text: ll.karaoke || ll.wordsShown > 0 ? ll.plain : ""
        textFormat: TextEdit.PlainText
        font: ll.font
        wrapMode: TextEdit.WordWrap
        horizontalAlignment: ll.horizontalAlignment
        leftPadding: ll.leftPadding
        rightPadding: ll.rightPadding
        topPadding: ll.topPadding
        bottomPadding: ll.bottomPadding
    }
    readonly property rect fillAt: {
        // the layout, for the binding to follow it (positionToRectangle alone does not)
        if (!karaoke || layoutCopy.contentHeight <= 0 || layoutCopy.contentWidth <= 0 || layoutCopy.width <= 0
                || layoutCopy.horizontalAlignment < 0)
            return Qt.rect(0, 0, 0, 0)
        const c = Math.floor(sungChars), f = sungChars - c
        const here = layoutCopy.positionToRectangle(c)
        let x = here.x
        if (f > 0 && c < plain.length) {
            const next = layoutCopy.positionToRectangle(c + 1)
            // the last letter of a row: the next one is on the row below, so go by its own width
            const step = Math.abs(next.y - here.y) < 1 ? next.x - here.x
                       : (rtl ? -1 : 1) * letterMetrics.advanceWidth(plain.charAt(c))
            x += step * f
        }
        return Qt.rect(x, here.y, 0, here.height)
    }
    readonly property real fillX: fillAt.x
    readonly property real fillY: fillAt.y
    FontMetrics { id: letterMetrics; font: ll.font }
    // right-to-left text (Arabic, Hebrew: its first letter tells) fills from the right
    readonly property bool rtl: {
        const first = plain.match(/[֐-ࣿיִ-﷿ﹰ-﻿]|[A-Za-zÀ-ɏͰ-ӿ぀-ヿ㐀-鿿가-힯]/)
        return !!first && /[֐-ࣿיִ-﷿ﹰ-﻿]/.test(first[0])
    }
    // the soft edge: three strips, each fainter, just past the fill
    readonly property real edgeStrip: Math.max(2, Math.round(font.pixelSize * 0.16))

    // the line in full colour, shown only inside this item (rows already sung, the one being sung)
    component Ink: Item {
        property real strength: 1
        clip: true
        opacity: strength
        visible: width > 0 && height > 0
        Text {
            x: -parent.x
            y: -parent.y
            width: ll.width
            text: inkLayer.visible ? ll.plain : ""   // no layout to do while it is not shown
            textFormat: Text.PlainText
            font: ll.font
            wrapMode: ll.wrapMode
            horizontalAlignment: ll.horizontalAlignment
            leftPadding: ll.leftPadding
            rightPadding: ll.rightPadding
            topPadding: ll.topPadding
            bottomPadding: ll.bottomPadding
            renderType: ll.renderType
            color: ll.activeColor
        }
    }
    // karaoke: the sung part over the dimmed line. When the line is no longer the sung one, it is
    // all drawn in full colour and fades out, so the line dims smoothly instead of all at once.
    Item {
        id: inkLayer
        anchors.fill: parent
        opacity: ll.karaoke ? 1 : 0
        visible: opacity > 0 && ll.shownWords.length === 0
        Behavior on opacity { NumberAnimation { duration: 280 } }
        Ink {   // the rows above the one being sung, or the whole line once it is sung
            objectName: "inkAbove"
            width: ll.width
            height: ll.allSung ? ll.height : ll.fillY
        }
        Ink {   // the row being sung, up to the singer
            objectName: "inkRow"
            visible: !ll.allSung && width > 0
            x: ll.rtl ? ll.fillX : 0
            y: ll.fillY
            width: ll.rtl ? ll.width - ll.fillX : ll.fillX
            height: ll.fillAt.height
        }
        Repeater {
            model: 3
            Ink {
                required property int index
                visible: !ll.allSung && ll.sungChars > 0
                x: ll.rtl ? ll.fillX - (index + 1) * ll.edgeStrip : ll.fillX + index * ll.edgeStrip
                y: ll.fillY
                width: ll.edgeStrip
                height: ll.fillAt.height
                strength: [0.6, 0.32, 0.12][index]
            }
        }
    }

    // ---- the sung words on their own ("rise", "pop") -------------------------------------------
    // Each word is drawn where the line has it (the hidden copy tells), dim with its sung part in
    // full colour, so it can move by itself. Right-to-left text, and a line with a word running
    // over two rows, keep the plain wipe. When the line is no longer sung, its words fade out
    // and drop back into place.
    readonly property bool movesWords: Theme.lyricsHighlight === "karaoke" && (wordEffect === "rise" || wordEffect === "pop")
    readonly property bool wantsWords: karaoke && movesWords && !rtl
    // the words: where each starts in the text, and its text without spaces around it; without
    // word timing, Chinese and Japanese characters (no spaces between words) are one each
    readonly property var segments: {
        if (!wantsWords)
            return []
        const out = []
        if (words.length > 0) {
            let at = 0
            for (let i = 0; i < words.length; i++) {
                const raw = words[i].text, text = raw.trim()
                if (text.length > 0)
                    out.push({ start: at + raw.indexOf(text), text: text })
                at += raw.length
            }
        } else {
            const re = /[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff]|[^\s\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff]+/g
            let m
            while ((m = re.exec(plain)) !== null)
                out.push({ start: m.index, text: m[0] })
        }
        return out
    }
    // each word on one row (a long word, or Chinese and Japanese, can wrap inside a word)
    readonly property bool wordsFit: {
        if (segments.length === 0 || layoutCopy.contentHeight <= 0 || layoutCopy.contentWidth <= 0
                || layoutCopy.width <= 0 || layoutCopy.horizontalAlignment < 0)
            return false
        for (let i = 0; i < segments.length; i++) {
            const first = layoutCopy.positionToRectangle(segments[i].start)
            const last = layoutCopy.positionToRectangle(segments[i].start + segments[i].text.length - 1)
            if (Math.abs(first.y - last.y) >= 1)
                return false
        }
        return true
    }
    readonly property bool wordFx: wantsWords && wordsFit
    // the words shown: those of the sung line, kept while they fade out after it
    property var shownWords: []
    property real wordsShown: wordFx ? 1 : 0
    Behavior on wordsShown { NumberAnimation { duration: 420 } }
    // the line still sung but its words cannot move (one runs over two rows): wipe at once
    onWordFxChanged: shownWords = wordFx ? segments : karaoke ? [] : shownWords
    onSegmentsChanged: if (wordFx) shownWords = segments
    onWordsShownChanged: if (wordsShown === 0 && !wordFx) shownWords = []
    Repeater {
        model: ll.shownWords
        Item {
            id: fxWord
            objectName: "fxWord"
            required property var modelData
            readonly property int start: modelData.start
            readonly property rect at: layoutCopy.contentHeight > 0 && layoutCopy.contentWidth > 0 && layoutCopy.width > 0
                                       && layoutCopy.horizontalAlignment >= 0
                                       ? layoutCopy.positionToRectangle(modelData.start) : Qt.rect(0, 0, 0, 0)
            // how much of the word is sung (0 to 1); all of it once the line is over
            readonly property real progress: !ll.wordFx ? 1 : Math.max(0, Math.min(1,
                (ll.sungChars - modelData.start) / Math.max(1, modelData.text.length)))
            // pop: up and back down while it is sung; rise: up once it starts, and it stays
            // until the line is over
            readonly property real swell: ll.wordFx && ll.wordEffect === "pop" && progress > 0 && progress < 1
                                          ? Math.sin(Math.PI * progress) : 0
            property real lift: ll.wordFx && ll.wordEffect === "rise" && progress > 0 ? 1 : 0
            Behavior on lift { NumberAnimation { duration: 600; easing.type: Easing.OutCubic } }
            opacity: ll.wordsShown
            x: at.x
            y: at.y - (lift * 0.075 + swell * 0.06) * ll.font.pixelSize
            width: letterMetrics.advanceWidth(modelData.text)
            height: at.height
            scale: 1 + 0.13 * swell
            Text {   // the word, still to be sung
                text: fxWord.modelData.text
                textFormat: Text.PlainText
                font: ll.font
                renderType: ll.renderType
                color: ll.unsungColor
            }
            Repeater {   // its sung part in full colour, then the soft edge
                model: 4
                Item {
                    required property int index
                    readonly property real edgeX: fxWord.progress * fxWord.width
                    x: index === 0 ? 0 : edgeX + (index - 1) * ll.edgeStrip
                    width: index === 0 ? edgeX : fxWord.progress > 0 && fxWord.progress < 1 ? ll.edgeStrip : 0
                    height: fxWord.height
                    clip: true
                    opacity: [1, 0.6, 0.32, 0.12][index]
                    visible: width > 0
                    Text {
                        x: -parent.x
                        text: fxWord.modelData.text
                        textFormat: Text.PlainText
                        font: ll.font
                        renderType: ll.renderType
                        color: ll.activeColor
                    }
                }
            }
        }
    }

    text: plain
    textFormat: Text.PlainText
    wrapMode: Text.WordWrap
    // karaoke: the line dimmed, the sung part drawn over it in full colour (or its words drawn
    // on their own, for them to move)
    color: karaoke ? (wordFx ? "transparent" : unsungColor) : current ? activeColor : past ? pastColor : restColor
    font.pixelSize: Math.round(baseSize * Theme.lyricsScale)
    font.family: Theme.lyricsSerif ? "Georgia" : Qt.application.font.family
    horizontalAlignment: side === "end" ? Text.AlignRight
                         : side === "center" || (side === "" && Theme.lyricsCentered) ? Text.AlignHCenter
                         : Text.AlignLeft

    // glow: a soft light of the accent (white without one) around the sung line
    layer.enabled: Theme.lyricsHighlight === "glow" && current && synced && glowOpacity > 0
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
