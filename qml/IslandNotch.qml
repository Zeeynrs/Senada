import QtQuick
import QtQuick.Controls
import QtQuick.Effects
import QtQuick.Layouts

// What the "notch" style of the mini player (MiniPlayer.qml) shows inside its pill. The pill
// stays tucked into the top edge of the screen; MiniPlayer draws it and the sound bars hanging
// under it, and opens it while the pointer is on it (`open`, 0 to 1).
//   tucked  the cover on the left, the sung line (or the song) in the middle, a record spinning
//           on the right
//   opened  on the left the cover with the song, the seek bar and the controls; on the right
//           the lyrics
Item {
    id: notch
    property real open: 0
    property int restHeight: 36          // the tucked pill's height
    signal restore()

    readonly property var s: player.state
    readonly property bool hasTrack: !!s.hasTrack
    readonly property bool playing: hasTrack && s.isPlaying === true
    readonly property string cover: s.imageSmall || s.image || ""
    readonly property string sungLine: lyrics.synced && lyrics.current >= 0 && lyrics.current < lyrics.lines.length
                                       ? (lyrics.lines[lyrics.current].text || (lyrics.lines[lyrics.current].bg && lyrics.lines[lyrics.current].bg.text) || "♪") : ""
    readonly property string song: !hasTrack ? I18n.t("Nothing playing yet")
                                  : s.artists ? s.name + " · " + s.artists : s.name
    function clamp(v) { return Math.max(0, Math.min(1, v)) }
    // the tucked row fades out quickly as the pill opens, the opened layout comes in after it
    readonly property real tuckedShown: clamp(1 - open * 2.5)
    readonly property real openShown: clamp((open - 0.35) / 0.65)

    // ---- tucked ---------------------------------------------------------------------------
    Item {
        id: tucked
        anchors.left: parent.left
        anchors.right: parent.right
        height: notch.restHeight
        opacity: notch.tuckedShown
        visible: opacity > 0

        Cover {
            id: smallCover
            anchors.left: parent.left
            anchors.leftMargin: 10
            anchors.verticalCenter: parent.verticalCenter
            width: 24
            height: 24
            radius: 6
            source: notch.cover
            fallbackIcon: "music"
        }
        LyricTicker {
            anchors.left: smallCover.right
            anchors.right: record.left
            anchors.leftMargin: 12
            anchors.rightMargin: 12
            anchors.verticalCenter: parent.verticalCenter
            height: 18
            fontSize: 12
            alignment: Text.AlignHCenter
            text: notch.sungLine || notch.song
        }
        Record {
            id: record
            anchors.right: parent.right
            anchors.rightMargin: 10
            anchors.verticalCenter: parent.verticalCenter
            width: 24
            height: 24
            spinning: notch.playing && tucked.visible
        }
    }

    // ---- opened: the song and its controls on the left, the lyrics on the right -----------------
    Item {
        anchors.fill: parent
        anchors.margins: 14
        opacity: notch.openShown
        visible: opacity > 0

        ColumnLayout {
            id: side
            anchors.left: parent.left
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            width: 206
            spacing: 6

            RowLayout {
                Layout.fillWidth: true
                spacing: 10
                Cover {
                    Layout.preferredWidth: 48
                    Layout.preferredHeight: 48
                    radius: 10
                    source: notch.cover
                    fallbackIcon: "music"
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 1
                    Label {
                        Layout.fillWidth: true
                        text: notch.hasTrack ? notch.s.name : I18n.t("Nothing playing yet")
                        elide: Text.ElideRight
                        color: "#ffffff"
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                    }
                    Label {
                        Layout.fillWidth: true
                        visible: notch.hasTrack
                        text: notch.s.artists || ""
                        elide: Text.ElideRight
                        color: Qt.rgba(1, 1, 1, 0.6)
                        font.pixelSize: 11
                    }
                }
                IconButton {
                    Layout.alignment: Qt.AlignTop
                    iconName: "open-app"
                    size: 16
                    tint: Qt.rgba(1, 1, 1, 0.8)
                    onClicked: notch.restore()
                }
            }
            Item { Layout.fillHeight: true }
            SeekBar {
                Layout.fillWidth: true
                fontSize: 10
                spacing: 6
            }
            Row {
                Layout.alignment: Qt.AlignHCenter
                spacing: 16
                IconButton {
                    anchors.verticalCenter: parent.verticalCenter
                    iconName: "previous"; size: 20
                    onClicked: player.previous()
                }
                IconButton {
                    anchors.verticalCenter: parent.verticalCenter
                    iconName: notch.playing ? "pause" : "play"
                    size: 22
                    filled: true
                    enabled: notch.hasTrack || player.queue.length > 0
                    onClicked: player.togglePlay()
                }
                IconButton {
                    anchors.verticalCenter: parent.verticalCenter
                    iconName: "next"; size: 20
                    onClicked: player.next()
                }
            }
        }

        // the lyrics, fading out at the top and bottom instead of being cut
        Item {
            anchors.left: side.right
            anchors.leftMargin: 16
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            Item {
                anchors.fill: parent
                layer.enabled: true
                layer.effect: MultiEffect {
                    maskEnabled: true
                    maskSource: fade
                    maskThresholdMin: 0.5
                    maskSpreadAtMin: 1.0
                }
                LyricsView {
                    anchors.fill: parent
                    textSize: 14
                    lineGap: 6
                    followHeight: true
                    showSource: false
                    // short of room: the words only wipe, the list slides, nothing blurred
                    motion: "slide"
                    wordEffect: "wipe"
                    depth: false
                }
            }
            Rectangle {
                id: fade
                anchors.fill: parent
                visible: false
                layer.enabled: true
                gradient: Gradient {
                    GradientStop { position: 0; color: "transparent" }
                    GradientStop { position: 0.2; color: "black" }
                    GradientStop { position: 0.8; color: "black" }
                    GradientStop { position: 1; color: "transparent" }
                }
            }
        }
    }

    // ---- a small record with the cover as its label, turning while the song plays ---------------
    component Record: Item {
        id: rec
        property bool spinning: false
        Item {
            id: disc
            anchors.fill: parent
            Rectangle {
                anchors.fill: parent
                radius: width / 2
                color: "#050505"
                border.width: 1
                border.color: Qt.rgba(1, 1, 1, 0.22)
            }
            Rectangle {   // a groove
                anchors.centerIn: parent
                width: parent.width * 0.74
                height: width
                radius: width / 2
                color: "transparent"
                border.width: 1
                border.color: Qt.rgba(1, 1, 1, 0.12)
            }
            Cover {
                anchors.centerIn: parent
                width: parent.width * 0.46
                height: width
                round: true
                source: notch.cover
                fallbackIcon: "music"
            }
            NumberAnimation on rotation {
                from: 0; to: 360
                duration: 3600
                loops: Animation.Infinite
                running: rec.visible
                paused: running && !rec.spinning
            }
        }
        // light on the record: it stays put while the record turns underneath
        Rectangle {
            x: parent.width * 0.2; y: parent.height * 0.12
            width: parent.width * 0.22; height: width; radius: width / 2
            color: Qt.rgba(1, 1, 1, 0.18)
        }
    }
}
