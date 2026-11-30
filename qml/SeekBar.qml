import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

RowLayout {
    id: sb
    property int fontSize: 12
    readonly property var s: player.state
    spacing: 10

    // favorite parts mode: a small mark, click to play whole songs again
    IconButton {
        visible: player.partMode === "medley"
        iconName: "part"
        size: 13
        implicitWidth: 22
        tint: Theme.songHasColor ? Theme.accent : palette.windowText
        tip: I18n.t("Playing only the favorite parts. Click to play whole songs.")
        onClicked: player.stopFavoriteParts()
    }
    Label {
        text: Theme.fmt(seek.pressed ? seek.value : player.position)
        opacity: 0.65
        font.pixelSize: sb.fontSize
        font.features: { "tnum": 1 }
        Layout.preferredWidth: 40
        horizontalAlignment: Text.AlignRight
    }
    NSlider {
        id: seek
        Layout.fillWidth: true
        from: 0
        to: Math.max(1, sb.s.durationMs || 0)
        enabled: !!sb.s.hasTrack
        trackStyle: session.seekStyle
        seed: sb.s.uri || ""
        playing: !!sb.s.isPlaying
        parts: player.favoriteParts || []
        currentPart: player.partIndex !== undefined ? player.partIndex : -1
        Binding on value {
            value: player.position
            when: !seek.pressed
            restoreMode: Binding.RestoreNone
        }
        onPressedChanged: if (!pressed) player.seek(value)
    }
    Label {
        text: Theme.fmt(sb.s.durationMs)
        opacity: 0.65
        font.pixelSize: sb.fontSize
        font.features: { "tnum": 1 }
        Layout.preferredWidth: 40
    }
}
