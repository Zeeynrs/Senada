import QtQuick
import QtQuick.Effects
import QtMultimedia

// What is behind the Desktop full view (DeskPlayer.qml), as chosen in Settings → Player or with
// the button over its dock:
//   cover  the cover, blurred, slowly drifting and breathing (light: nothing to download)
//   video  the song's music video (senada/videos.py), silent and in step with the song: it pauses
//          and seeks with it. Until it is ready, and for songs without one, the cover shows.
Item {
    id: bd
    property bool active: true
    property string mode: "cover"   // "cover" | "video"
    readonly property var s: player ? player.state : ({})
    readonly property string uri: s.uri || ""
    readonly property bool hasVideos: typeof videos !== "undefined" && videos !== null
    readonly property bool wantVideo: active && mode === "video" && !!s.hasTrack && hasVideos

    property string asked: ""       // the song whose video was asked for
    property string videoFor: ""    // the song the address below is for
    property string videoUrl: ""
    property string retried: ""     // a song whose address was asked for again after it failed
    // "off", "loading", "none" (the song has no music video) or "playing"
    readonly property string videoState: !wantVideo ? "off"
                                       : videoFor !== uri ? "loading"
                                       : videoUrl === "" ? "none"
                                       : (videoLayer.item && videoLayer.item.showing) ? "playing" : "loading"

    function ask() {
        if (!wantVideo || asked === uri) return
        asked = uri
        videos.request(s)
    }
    function failed() {
        // an address expires after some hours: ask once more, then show the cover
        if (retried === uri) { videoUrl = ""; return }
        retried = uri
        asked = ""
        videoFor = ""
        videoUrl = ""
        ask()
    }
    onUriChanged: ask()
    onWantVideoChanged: ask()
    Component.onCompleted: ask()

    Connections {
        target: bd.hasVideos ? videos : null
        function onFound(uri, url) {
            if (uri !== bd.uri) return
            bd.videoFor = uri
            bd.videoUrl = url
        }
    }

    // ---- the cover: blurred, drifting and breathing ----
    Rectangle { anchors.fill: parent; color: "#0b0c10" }
    Image {
        id: art
        anchors.fill: parent
        source: Theme.hiRes(bd.s.imageLarge || bd.s.image, 1200)
        fillMode: Image.PreserveAspectCrop
        sourceSize: Qt.size(800, 800)   // blurred anyway: no need for more
        asynchronous: true
        visible: false
    }
    MultiEffect {
        id: coverLayer
        objectName: "deskCover"
        width: parent.width * 1.2
        height: parent.height * 1.2
        x: -parent.width * 0.1
        y: -parent.height * 0.1
        source: art
        blurEnabled: true
        blur: 0.75
        blurMax: 64
        saturation: 0.2
        brightness: -0.18
        opacity: art.status === Image.Ready ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 700 } }
        readonly property bool moving: bd.active && bd.videoState !== "playing"
        SequentialAnimation on scale {
            running: coverLayer.moving
            loops: Animation.Infinite
            NumberAnimation { from: 1.0; to: 1.12; duration: 26000; easing.type: Easing.InOutSine }
            NumberAnimation { from: 1.12; to: 1.0; duration: 26000; easing.type: Easing.InOutSine }
        }
        // a slow drift side to side and up and down, out of step with the breathing
        SequentialAnimation on x {
            running: coverLayer.moving
            loops: Animation.Infinite
            NumberAnimation { to: -bd.width * 0.16; duration: 19000; easing.type: Easing.InOutSine }
            NumberAnimation { to: -bd.width * 0.04; duration: 19000; easing.type: Easing.InOutSine }
        }
        SequentialAnimation on y {
            running: coverLayer.moving
            loops: Animation.Infinite
            NumberAnimation { to: -bd.height * 0.04; duration: 23000; easing.type: Easing.InOutSine }
            NumberAnimation { to: -bd.height * 0.16; duration: 23000; easing.type: Easing.InOutSine }
        }
    }

    // ---- the music video, faded in once it shows pictures ----
    Loader {
        id: videoLayer
        anchors.fill: parent
        active: bd.wantVideo && bd.videoFor === bd.uri && bd.videoUrl !== ""
        sourceComponent: Item {
            id: clip
            objectName: "deskVideo"
            readonly property bool showing: mp.hasVideo && mp.playbackState === MediaPlayer.PlayingState
                                            && mp.position > 0
            readonly property bool playing: !!bd.s.isPlaying
            opacity: showing ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 900 } }

            // where the song is; the video follows it when it is more than a moment away
            function follow() {
                const at = player ? player.position : 0
                if (mp.duration > 0 && at < mp.duration && Math.abs(mp.position - at) > 1500)
                    mp.setPosition(at)
            }
            onPlayingChanged: playing ? mp.play() : mp.pause()

            MediaPlayer {
                id: mp
                source: bd.videoUrl
                videoOutput: output
                loops: MediaPlayer.Infinite   // no audio output: silent
                onMediaStatusChanged: {
                    if (mediaStatus === MediaPlayer.LoadedMedia || mediaStatus === MediaPlayer.BufferedMedia)
                        clip.follow()
                }
                onErrorOccurred: (error, message) => {
                    console.warn("music video:", message)
                    bd.failed()
                }
            }
            VideoOutput {
                id: output
                anchors.fill: parent
                fillMode: VideoOutput.PreserveAspectCrop
            }
            Timer {
                interval: 2000
                running: clip.playing
                repeat: true
                onTriggered: clip.follow()
            }
            Component.onCompleted: if (playing) mp.play()
        }
    }
}
