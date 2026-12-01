import QtQuick
import QtMultimedia

// Silent music video layer behind the Desktop full view (loaded lazily by DeskBackdrop.qml
// so Senada still starts cleanly if QtMultimedia is missing on the system).
Item {
    id: clip
    objectName: "deskVideo"
    property string videoUrl: ""
    property bool playing: false
    signal failed()

    readonly property bool showing: mp.hasVideo && mp.playbackState === MediaPlayer.PlayingState
                                    && mp.position > 0
    opacity: showing ? 1 : 0
    Behavior on opacity { NumberAnimation { duration: 900 } }

    // where the song is; the video follows it when it is more than a moment away
    function follow() {
        const at = typeof player !== "undefined" && player ? player.position : 0
        if (mp.duration > 0 && at < mp.duration && Math.abs(mp.position - at) > 1500)
            mp.setPosition(at)
    }
    onPlayingChanged: playing ? mp.play() : mp.pause()

    MediaPlayer {
        id: mp
        source: clip.videoUrl
        videoOutput: output
        loops: MediaPlayer.Infinite   // no audio output: silent
        onMediaStatusChanged: {
            if (mediaStatus === MediaPlayer.LoadedMedia || mediaStatus === MediaPlayer.BufferedMedia)
                clip.follow()
        }
        onErrorOccurred: (error, message) => {
            console.warn("music video:", message)
            clip.failed()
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
