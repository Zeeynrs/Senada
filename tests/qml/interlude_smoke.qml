import QtQuick
import QtQuick.Window
import "../../qml"

// The interlude dots of a break in the lyrics, driven by the position the test sets.
Window {
    id: window
    visible: true
    width: 200
    height: 80
    color: "#000000"
    property real pos: 0
    property real breakEnd: 16000
    property bool shown: true
    Binding { target: Theme; property: "lyricsInterlude"; value: window.shown }

    InterludeDots {
        objectName: "dots"
        start: 10000          // the sung line's end
        end: window.breakEnd  // the next line
        position: window.pos
    }
}
