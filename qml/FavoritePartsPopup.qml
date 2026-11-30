import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Favorite parts of the song playing (senada/parts.py): play one (and loop it), remove one, mark
// a new one by hand (start, then end) or from the lyrics, and favorite parts mode for the queue.
Popup {
    id: p
    width: 340
    padding: 16
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside

    readonly property var parts: player.favoriteParts || []
    readonly property bool medley: player.partMode === "medley"
    readonly property bool marking: player.partMark >= 0
    // songs from the one playing on that have parts: what "Play favorite parts" would play
    readonly property int queueParts: (player.partsRevision, player.countWithParts(
        [player.state.uri || ""].concat(player.queue.map(t => t.uri || ""))))

    background: Rectangle {
        color: Theme.surface2
        radius: 22
        border.color: Theme.line
    }

    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 140 } }
    exit: Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 120 } }

    contentItem: ColumnLayout {
        spacing: 10

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            Label {
                Layout.fillWidth: true
                text: I18n.t("Favorite parts")
                font.pixelSize: 16
                font.weight: Font.Bold
            }
            Label {
                Layout.fillWidth: true
                text: p.parts.length > 0 ? (player.state.name || "")
                    : I18n.t("Mark the part of this song you love most: a chorus, a drop, a solo.")
                color: Theme.dim
                font.pixelSize: 12
                wrapMode: p.parts.length > 0 ? Text.NoWrap : Text.WordWrap
                elide: Text.ElideRight
            }
        }

        // the song's parts: play, remove
        Repeater {
            model: p.parts
            delegate: Rectangle {
                id: partRow
                required property var modelData
                required property int index
                readonly property bool playing: player.partIndex === index && player.partMode !== ""
                Layout.fillWidth: true
                implicitHeight: 40
                radius: 12
                color: playing ? Theme.selected : rowHover.hovered ? Theme.hover : Theme.subtle
                HoverHandler { id: rowHover }
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 4
                    anchors.rightMargin: 4
                    spacing: 6
                    IconButton {
                        iconName: partRow.playing && player.state.isPlaying ? "pause" : "play"
                        size: 15
                        tip: I18n.t("Play this part")
                        onClicked: partRow.playing && player.state.isPlaying ? player.togglePlay() : player.playPart(partRow.index)
                    }
                    Label {
                        Layout.fillWidth: true
                        text: Theme.fmt(partRow.modelData.startMs) + " – " + Theme.fmt(partRow.modelData.endMs)
                        font.pixelSize: 13
                        font.weight: partRow.playing ? Font.DemiBold : Font.Normal
                        font.features: { "tnum": 1 }
                    }
                    Label {
                        text: Theme.fmt(partRow.modelData.endMs - partRow.modelData.startMs)
                        color: Theme.dim
                        font.pixelSize: 12
                        font.features: { "tnum": 1 }
                    }
                    IconButton {
                        iconName: "close"
                        size: 14
                        tint: Theme.dim
                        tip: I18n.t("Remove this part")
                        onClicked: player.removePart(partRow.index)
                    }
                }
            }
        }

        // marking a part by hand: start, then end, while the song plays
        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            NButton {
                Layout.fillWidth: true
                implicitHeight: 34
                primary: p.marking
                iconName: "part"
                enabled: !!player.state.hasTrack && p.parts.length < 3
                text: p.marking ? I18n.t("Mark end ({from} – {to})", { from: Theme.fmt(player.partMark), to: Theme.fmt(player.position) })
                                : I18n.t("Mark start ({time})", { time: Theme.fmt(player.position) })
                onClicked: p.marking ? player.markPartEnd() : player.markPartStart()
            }
            IconButton {
                visible: p.marking
                iconName: "close"
                size: 15
                tip: I18n.t("Cancel")
                onClicked: player.cancelPartMark()
            }
        }
        LinkLabel {
            visible: lyrics.synced && lyrics.status === "ready" && p.parts.length < 3
            text: I18n.t("Pick the lines from the lyrics…")
            font.pixelSize: 12
            onClicked: { p.close(); Nav.lyricsPart() }
        }
        Label {
            visible: p.parts.length >= 3
            Layout.fillWidth: true
            text: I18n.t("A song keeps up to 3 favorite parts.")
            color: Theme.dim
            font.pixelSize: 12
            wrapMode: Text.WordWrap
        }

        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.alpha(Theme.text, 0.08) }

        RowLayout {
            Layout.fillWidth: true
            Label { Layout.fillWidth: true; text: I18n.t("Loop the part"); font.pixelSize: 13 }
            NSwitch {
                enabled: p.parts.length > 0
                checked: player.partLoop
                onToggled: player.setPartLoop(checked)
            }
        }

        // favorite parts mode for the queue: only the parts, one song after the other
        NButton {
            Layout.fillWidth: true
            implicitHeight: 36
            iconName: "part"
            primary: !p.medley && p.queueParts > 0
            enabled: p.medley || p.queueParts > 0
            text: p.medley ? I18n.t("Play whole songs again")
                : p.queueParts > 0 ? I18n.n("Play the favorite parts of the queue ({n} song)",
                                            "Play the favorite parts of the queue ({n} songs)", p.queueParts)
                : I18n.t("No favorite parts in the queue yet")
            onClicked: {
                if (p.medley)
                    player.stopFavoriteParts()
                else
                    player.playQueueParts()
                p.close()
            }
        }
    }
}
