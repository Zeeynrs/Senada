import QtQuick
import QtQuick.Window
import "../../qml"

// Karaoke lines, driven by position reports the test sends (like mpv's).
Window {
    id: window
    visible: true
    width: 600
    height: 240
    color: "#000000"
    property real pos: 0
    property bool playing: false
    property var line: ({ t: 0, text: "abcdefghij", end: 1000 })
    // a word-timed line, narrow enough to wrap
    property real wipeWidth: 600
    property string align: "left"
    property bool wipeCurrent: true
    property var wipe: ({ t: 0, end: 4000, text: "one two three four five six seven eight",
                          words: ["one ", "two ", "three ", "four ", "five ", "six ", "seven ", "eight"]
                                 .map((w, i) => ({ t: i * 500, d: 400, text: w })) })
    Binding { target: Theme; property: "lyricsHighlight"; value: "karaoke" }
    Binding { target: Theme; property: "lyricsAlign"; value: window.align }
    property string word: "wipe"
    // the items so named under an item (those a Repeater or a ListView makes are not QObject children)
    function named(item, name) {
        const out = [], todo = [item || contentItem]
        while (todo.length > 0) {
            const it = todo.pop()
            if (it.objectName === name)
                out.push(it)
            for (let i = 0; i < it.children.length; i++)
                todo.push(it.children[i])
        }
        return out
    }
    Binding { target: Theme; property: "lyricsWord"; value: window.word }

    LyricLine {
        objectName: "karaokeLine"
        width: window.width
        line: window.line
        nextT: 20000
        current: true
        position: window.pos
        playing: window.playing
    }
    LyricLine {
        objectName: "wipeLine"
        y: 60
        width: window.wipeWidth
        baseSize: 20
        line: window.wipe
        nextT: 20000
        current: window.wipeCurrent
        position: window.pos
        playing: window.playing
    }
}
