import QtQuick
import QtQuick.Effects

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
    property bool ready: false        // a cached answer can arrive during ask()
    readonly property bool wantVideo: ready && active && mode === "video" && !!s.hasTrack && hasVideos

    property string asked: ""       // the song whose video was asked for
    property string videoFor: ""    // the song the address below is for
    property string videoUrl: ""
    property string retried: ""     // a song whose address was asked for again after it failed
    // "off", "loading", "none" (the song has no music video) or "playing"
    readonly property string videoState: !wantVideo ? "off"
                                       : videoFor !== uri ? "loading"
                                       : videoUrl === "" || videoLayer.status === Loader.Error ? "none"
                                       : (videoLayer.item && videoLayer.item.showing) ? "playing" : "loading"

    function ask() {
        if (!wantVideo || asked === uri) return
        asked = uri
        videoFor = ""  // unload the old video before request can answer from the cache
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
    onWantVideoChanged: {
        ask()
        if (hasVideos) videos.setPrefetchEnabled(wantVideo)
    }
    Component.onCompleted: ready = true
    Component.onDestruction: if (hasVideos) videos.setPrefetchEnabled(false)

    Connections {
        target: bd.hasVideos ? videos : null
        function onFound(uri, url) {
            if (uri !== bd.uri) return
            bd.videoUrl = url
            bd.videoFor = uri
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
        source: active ? Qt.resolvedUrl("DeskVideo.qml") : ""
        onLoaded: {
            item.videoUrl = Qt.binding(() => bd.videoUrl)
            item.playing = Qt.binding(() => !!bd.s.isPlaying)
        }
    }
    Connections {
        target: videoLayer.item
        function onFailed() { bd.failed() }
    }
}
