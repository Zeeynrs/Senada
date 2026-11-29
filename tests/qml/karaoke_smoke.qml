import QtQuick
import QtQuick.Window
import "../../qml"

// One karaoke line, driven by position reports the test sends (like mpv's).
Window {
    id: window
    visible: true
    width: 600
    height: 120
    color: "#000000"
    property real pos: 0
    property bool playing: false
    property var line: ({ t: 0, text: "abcdefghij", end: 1000 })
    Binding { target: Theme; property: "lyricsHighlight"; value: "karaoke" }

    LyricLine {
        objectName: "karaokeLine"
        width: window.width
        line: window.line
        nextT: 20000
        current: true
        position: window.pos
        playing: window.playing
    }
}
