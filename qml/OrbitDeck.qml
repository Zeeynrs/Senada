import QtQuick
import QtQuick.Controls
import QtQuick.Shapes

// The record and the two controls that follow its edge. The fan previews the current artist's
// albums or, when the artist has no discography here, the songs waiting in the queue.
Item {
    id: deck
    objectName: "orbitDeck"
    property real centerX
    property real centerY
    property real diameter
    property real markersX
    property real markersY
    property color tint: "#ff8a3d"

    readonly property var song: player.state
    readonly property real duration: song.durationMs || 0
    readonly property real position: Math.max(0, player.position || 0)
    readonly property real volume: Math.max(0, Math.min(100, song.volume ?? 0))
    readonly property bool hasLibrary: typeof library !== "undefined" && library !== null
    readonly property string artistId: song.artistId || ""
    property string requestedArtist: ""
    property var albums: []
    readonly property var entries: albums.length > 0 ? albums : player.queue
    readonly property int entryCount: entries.length
    property int selected: 0
    readonly property int shownCount: Math.min(7, entryCount)
    readonly property int firstShown: Math.max(0, Math.min(entryCount - shownCount, selected - 3))
    readonly property real tileSize: Math.max(20, Math.min(55, diameter * 0.18))
    property real wheelRemainder: 0

    onArtistIdChanged: loadAlbums()
    Component.onCompleted: loadAlbums()
    onEntryCountChanged: selected = Math.max(0, Math.min(entryCount - 1, selected))
    function loadAlbums() {
        if (artistId === requestedArtist)
            return
        requestedArtist = artistId
        albums = []
        selected = 0
        wheelRemainder = 0
        if (artistId && hasLibrary)
            library.load("artist", artistId)
    }

    Connections {
        target: deck.hasLibrary ? library : null
        function onLoaded(key, data) {
            if (!deck.artistId || key !== "artist:" + deck.artistId || data.error)
                return
            deck.albums = (data.albums || []).filter(album => !!album.uri)
            if (deck.albums.length > 0)
                deck.selected = Math.min(3, deck.albums.length - 1)
        }
    }

    function browse(event) {
        if (event.phase === Qt.ScrollBegin || event.phase === Qt.ScrollEnd)
            wheelRemainder = 0
        if (event.phase === Qt.ScrollEnd || event.phase === Qt.ScrollMomentum)
            return
        const pixels = event.pixelDelta.x !== 0 || event.pixelDelta.y !== 0
        const delta = pixels ? event.pixelDelta : event.angleDelta
        const dominant = Math.abs(delta.x) > Math.abs(delta.y) ? delta.x : delta.y
        wheelRemainder += dominant / (pixels ? 40 : 120)
        const steps = Math.trunc(wheelRemainder)
        wheelRemainder -= steps
        selected = Math.max(0, Math.min(entryCount - 1, selected - steps))
    }

    function playEntry(index) {
        const entry = entries[index]
        if (!entry)
            return
        if (albums.length > 0)
            player.playContext(entry.uri, "")
        else
            player.skip(index + 1)
    }

    function angleAt(x, y, half) {
        return (Math.atan2(y - half, x - half) * 180 / Math.PI + 360) % 360
    }

    function hitsArc(x, y, meter) {
        const half = meter.width / 2
        return Math.abs(Math.hypot(x - half, y - half) - meter.arcRadius) <= 10
    }

    component Arc: Item {
        id: arc
        property real start
        property real sweep
        property real arcRadius
        property real fraction
        property color ink
        readonly property real angle: (start + sweep * fraction) * Math.PI / 180
        Shape {
            anchors.fill: parent
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                fillColor: "transparent"
                strokeColor: Qt.rgba(1, 1, 1, 0.22)
                strokeWidth: 3
                capStyle: ShapePath.RoundCap
                PathAngleArc {
                    centerX: arc.width / 2; centerY: arc.height / 2
                    radiusX: arc.arcRadius; radiusY: arc.arcRadius
                    startAngle: arc.start; sweepAngle: arc.sweep
                }
            }
            ShapePath {
                fillColor: "transparent"
                strokeColor: arc.ink
                strokeWidth: 4
                capStyle: ShapePath.RoundCap
                PathAngleArc {
                    centerX: arc.width / 2; centerY: arc.height / 2
                    radiusX: arc.arcRadius; radiusY: arc.arcRadius
                    startAngle: arc.start; sweepAngle: arc.sweep * arc.fraction
                }
            }
        }
        Rectangle {
            width: 7; height: width; radius: width / 2
            x: arc.width / 2 + arc.arcRadius * Math.cos(arc.angle) - width / 2
            y: arc.height / 2 + arc.arcRadius * Math.sin(arc.angle) - height / 2
            color: "#fff7ec"
        }
    }

    Item {
        id: disc
        objectName: "orbitDisc"
        width: deck.diameter
        height: width
        x: deck.centerX - width / 2
        y: deck.centerY - height / 2
        Rectangle {
            anchors.fill: parent
            radius: width / 2
            color: "#17191f"
            border.width: Math.max(5, disc.width * 0.036)
            border.color: Qt.rgba(1, 0.92, 0.9, 0.76)
        }
        Cover {
            anchors.fill: parent
            anchors.margins: Math.max(10, disc.width * 0.064)
            round: true
            source: Theme.hiRes(deck.song.imageLarge || deck.song.image || deck.song.imageSmall || "", 800)
            fallback: deck.song.image || deck.song.imageSmall || ""
        }
        Rectangle {
            anchors.fill: parent
            anchors.margins: Math.max(10, disc.width * 0.064)
            radius: width / 2
            gradient: Gradient {
                GradientStop { position: 0.38; color: "transparent" }
                GradientStop { position: 1; color: "#bc0a0a11" }
            }
        }
        Column {
            anchors.horizontalCenter: parent.horizontalCenter
            y: parent.height * 0.68
            width: parent.width * 0.67
            spacing: 1
            Label {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: deck.song.name || I18n.t("Nothing is playing")
                color: "#ffffff"
                font.pixelSize: Math.max(13, Math.min(24, disc.width * 0.064))
                font.weight: Font.Bold
                elide: Text.ElideRight
            }
            Label {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: deck.song.artists || ""
                color: "#ddd6d8"
                font.pixelSize: Math.max(10, Math.min(16, disc.width * 0.048))
                elide: Text.ElideRight
            }
            Label {
                anchors.horizontalCenter: parent.horizontalCenter
                text: Theme.fmt(deck.position) + "   " + Theme.fmt(deck.duration)
                color: "#f0e6e6"
                font.pixelSize: Math.max(10, Math.min(14, disc.width * 0.041))
                font.features: ({ "tnum": 1 })
            }
        }
        Arc {
            id: seek
            objectName: "orbitSeek"
            anchors.fill: parent
            arcRadius: width / 2 - Math.max(9, width * 0.052)
            start: -90
            sweep: 360
            fraction: deck.duration > 0 ? Math.min(1, deck.position / deck.duration) : 0
            ink: deck.tint
        }
        MouseArea {
            anchors.fill: parent
            cursorShape: deck.song.hasTrack ? Qt.PointingHandCursor : Qt.ArrowCursor
            property bool seeking: false
            function seekTo(x, y) {
                const angle = (deck.angleAt(x, y, width / 2) + 90) % 360
                player.seek(Math.round(deck.duration * angle / 360))
            }
            onPressed: (mouse) => {
                const r = width / 2
                mouse.accepted = !!deck.song.hasTrack && Math.hypot(mouse.x - r, mouse.y - r) <= r
                seeking = mouse.accepted && deck.duration > 0 && deck.hitsArc(mouse.x, mouse.y, seek)
                if (seeking) seekTo(mouse.x, mouse.y)
            }
            onPositionChanged: (mouse) => { if (pressed && seeking) seekTo(mouse.x, mouse.y) }
            onClicked: if (!seeking) player.togglePlay()
            onWheel: (event) => deck.browse(event)
        }
    }

    Arc {
        id: volumeMeter
        objectName: "orbitVolume"
        anchors.centerIn: disc
        width: disc.width + Math.max(26, disc.width * 0.15)
        height: width
        arcRadius: width / 2 - 4
        start: 130
        sweep: 100
        fraction: deck.volume / 100
        ink: deck.tint
        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            function withinArc(x, y) {
                const angle = deck.angleAt(x, y, width / 2)
                return angle >= 124 && angle <= 236 && deck.hitsArc(x, y, volumeMeter)
            }
            function setAt(x, y) {
                const angle = deck.angleAt(x, y, width / 2)
                player.setVolume(Math.round(Math.max(0, Math.min(100, angle - volumeMeter.start))))
            }
            cursorShape: withinArc(mouseX, mouseY) ? Qt.PointingHandCursor : Qt.ArrowCursor
            onPressed: (mouse) => {
                mouse.accepted = withinArc(mouse.x, mouse.y)
                if (mouse.accepted) setAt(mouse.x, mouse.y)
            }
            onPositionChanged: (mouse) => { if (pressed) setAt(mouse.x, mouse.y) }
            onWheel: (event) => {
                event.accepted = withinArc(event.x, event.y)
                if (event.accepted && event.angleDelta.y !== 0)
                    player.setVolume(Math.max(0, Math.min(100, deck.volume + (event.angleDelta.y > 0 ? 5 : -5))))
            }
        }
        Icon {
            x: volumeMeter.width * 0.19 - width / 2
            y: volumeMeter.height * 0.85
            glyph: deck.volume > 0 ? "volume" : "volume-off"
            size: 12
            color: "#ddd6d8"
        }
    }

    Repeater {
        model: 7
        Item {
            id: spoke
            required property int index
            readonly property int entryIndex: deck.firstShown + index
            readonly property var entry: deck.entries[entryIndex] || ({})
            readonly property bool focused: entryIndex === deck.selected
            x: deck.centerX
            y: deck.centerY
            visible: index < deck.shownCount
            rotation: (index - (deck.shownCount - 1) / 2) * 17 - 2
            Item {
                id: hit
                objectName: "orbitAlbum"
                readonly property int entryIndex: spoke.entryIndex
                x: deck.diameter / 2 + 15
                y: -height / 2
                width: contents.implicitWidth
                height: contents.implicitHeight
                opacity: spoke.focused || hover.hovered ? 1 : Math.max(0.4, 0.83 - Math.abs(spoke.rotation) / 175)
                Row {
                    id: contents
                    spacing: 6
                    Cover {
                        width: deck.tileSize
                        height: width
                        radius: Math.max(4, width * 0.13)
                        keep: false
                        source: spoke.entry.imageSmall || spoke.entry.image || ""
                    }
                    Label {
                        anchors.verticalCenter: parent.verticalCenter
                        width: Math.min(implicitWidth, Math.max(48, Math.min(185 - Math.abs(spoke.rotation) * 2,
                                       deck.width - deck.centerX - hit.x - deck.tileSize - 20)))
                        rotation: -spoke.rotation * 0.42
                        transformOrigin: Item.Left
                        text: spoke.entry.name || ""
                        color: "#ffffff"
                        font.weight: spoke.focused ? Font.Bold : Font.Normal
                        font.pixelSize: Math.round(Math.max(11, Math.min(18, deck.diameter * 0.057)))
                        elide: Text.ElideRight
                    }
                }
                HoverHandler { id: hover; blocking: true; cursorShape: Qt.PointingHandCursor }
                TapHandler { gesturePolicy: TapHandler.WithinBounds; onTapped: deck.playEntry(spoke.entryIndex) }
                MouseArea {
                    anchors.fill: parent
                    acceptedButtons: Qt.NoButton
                    onWheel: (event) => deck.browse(event)
                }
            }
        }
    }

    Row {
        x: deck.markersX
        y: deck.markersY
        spacing: 7
        Repeater {
            model: deck.shownCount
            Rectangle {
                required property int index
                width: 7; height: width; radius: width / 2
                color: deck.firstShown + index === deck.selected ? "#ffffff" : "#707984"
                HoverHandler { cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: deck.selected = deck.firstShown + index }
            }
        }
    }
}
