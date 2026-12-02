import QtQuick

// Three dots in an instrumental break of synced lyrics, so it shows that the song goes on:
// they light up one by one as the break runs out, breathe while it lasts and shrink away just
// before the next line. Only a break long enough to notice (minBreakMs) has them, and only
// while Settings → Lyrics has them on (Theme.lyricsInterlude). Used under
// the sung line by the lyric lists (LyricsView, the side panel) and before the first line.
Item {
    id: dots
    property real start: -1         // when the break begins (the sung line's end), ms
    property real end: -1           // when the next line starts, ms
    property real position: 0       // where the song is (lyrics.position), ms
    property color color: "#ffffff"
    property real dotSize: 10
    property int alignment: Qt.AlignLeft   // Qt.AlignLeft, Qt.AlignHCenter or Qt.AlignRight

    readonly property int minBreakMs: 3500
    readonly property int afterMs: 300     // the line's last word fades out first
    readonly property int beforeMs: 250    // and they are gone as the next line comes in
    readonly property bool isBreak: Theme.lyricsInterlude && start >= 0 && end - start >= minBreakMs
    // the line before the break rests from when the dots come until the next line starts (also
    // while they leave), so it does not light up again for a moment
    readonly property bool resting: isBreak && position >= start + afterMs && position < end
    readonly property bool active: resting && position < end - beforeMs
    readonly property real progress: Math.max(0, Math.min(1,
        (position - start - afterMs) / Math.max(1, end - start - afterMs - beforeMs)))

    implicitWidth: dotSize * 3 + dotRow.spacing * 2
    implicitHeight: Math.round(dotSize * 2)

    // position comes ~16 times a second: ease between the reports
    property real shown: progress
    Behavior on shown { NumberAnimation { duration: 260 } }
    property real breath: 1
    SequentialAnimation on breath {
        running: dots.active && dots.visible
        loops: Animation.Infinite
        NumberAnimation { to: 1.1; duration: 1100; easing.type: Easing.InOutSine }
        NumberAnimation { to: 0.92; duration: 1100; easing.type: Easing.InOutSine }
    }

    // in and out: grow and fade (animated); while it lasts: breathe (an animation of its own,
    // kept apart so the two do not restart each other every frame)
    Item {
        id: shape
        width: dotRow.width
        height: dotRow.height
        x: dots.alignment === Qt.AlignHCenter ? (dots.width - width) / 2
           : dots.alignment === Qt.AlignRight ? dots.width - width : 0
        anchors.verticalCenter: parent.verticalCenter
        transformOrigin: dots.alignment === Qt.AlignHCenter ? Item.Center
                         : dots.alignment === Qt.AlignRight ? Item.Right : Item.Left
        scale: dots.active ? 1 : 0.4
        opacity: dots.active ? 1 : 0
        Behavior on scale { NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
        Behavior on opacity { NumberAnimation { duration: 320 } }
        Row {
            id: dotRow
            spacing: Math.round(dots.dotSize * 0.8)
            transformOrigin: shape.transformOrigin
            scale: dots.breath
            Repeater {
                model: 3
                Rectangle {
                    required property int index
                    width: dots.dotSize
                    height: dots.dotSize
                    radius: width / 2
                    color: dots.color
                    opacity: 0.25 + 0.75 * Math.max(0, Math.min(1, dots.shown * 3 - index))
                }
            }
        }
    }
}
