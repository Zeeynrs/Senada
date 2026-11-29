import QtQuick
import QtQuick.Controls
import QtQuick.Effects
import QtQuick.Layouts
import QtQuick.Shapes

// The mini player ("dynamic island"): a pill at the top of the screen while the main window
// is minimized. It shows the song, how far along it is, play / pause and a button back to the
// full window; the arrow opens it wider, with the controls and the lyrics.
//
// Styles (Settings → Appearance → Mini player, session.islandStyle):
//   classic  black pill, the time, play / pause in a ring that fills up as the song plays
//   wave     black pill with sound bars in the song's colour (live with cava, else a rhythm)
//   lyrics   the sung line slides in under the title, a thin progress line along the bottom
//   glass    the album cover blurred behind the pill, lit with the song's colour
//   notch    always tucked into the top edge: the cover, the sung line and a spinning record,
//            sound bars hanging under it; pointing at it opens the controls and the lyrics
//            (IslandNotch.qml)
//
// Left alone for a few seconds (Settings: 5 to 15, or never), the island tucks into the top edge
// of the screen: it rises to the edge, its top corners go square and curve out into the edge
// like a notch, and it slims down to the cover, the title and sound bars. Pointing at it (or a
// new song) brings it back down.
//
// The pill's shape follows two numbers that animate: `dock` (0 floating, 1 tucked into the
// edge) and `open` (0 compact, 1 opened wider). Its place, size and corners, the curves into the
// edge and which parts of the row show are all worked out from them, so the pill changes in
// one smooth motion instead of jumping between layouts.
//
// The window keeps one size and the pill animates inside it: a Wayland window cannot move
// itself to stay centred. Only the pill takes clicks (session.setInputArea), and on Hyprland
// the rules in senada/island.py, matched on the fixed title, float it at the top centre.
Window {
    id: island
    property bool expanded: false
    signal restore()

    readonly property var s: player.state
    readonly property bool hasTrack: !!s.hasTrack
    readonly property bool playing: hasTrack && s.isPlaying === true
    readonly property real progress: hasTrack && s.durationMs > 0 ? Math.min(1, player.position / s.durationMs) : 0
    readonly property color ink: Theme.accented ? Theme.accentInkOn(true) : "#ffffff"
    readonly property string style: session.islandStyle
    readonly property bool notchStyle: style === "notch"
    // the song's colour, bright enough to read on black
    readonly property color glow: Theme.mix(Theme.accent, Qt.rgba(1, 1, 1, 1), 0.25)
    readonly property string sungLine: lyrics.synced && lyrics.current >= 0 && lyrics.current < lyrics.lines.length
                                       ? (lyrics.lines[lyrics.current].text || "♪") : ""

    readonly property int margin: 12           // see-through room around the pill
    readonly property int compactW: 380
    readonly property int compactH: 60
    readonly property int wideW: 480           // senada/island.py SIZE = wideW/H + 2 * margin
    readonly property int wideH: 430
    readonly property int topGap: margin + 2   // between the floating island and the screen's top
    readonly property int dockedW: 380
    readonly property int dockedH: 52
    readonly property int notchW: 340          // the notch style, tucked …
    readonly property int notchH: 36
    readonly property int notchOpenW: 452      // … and opened (at most wideW - 2 * ear: its ears stay in the window)
    readonly property int notchOpenH: 176
    readonly property int ear: 14              // the inward curves where the docked island meets the edge
    readonly property int dockAfter: session.islandDock   // seconds; 0: it never docks
    property bool docked: false
    property bool notchOpen: false             // the notch style is opened (the pointer is on it)
    onExpandedChanged: if (expanded) docked = false
    onDockAfterChanged: if (dockAfter <= 0) docked = false
    onStyleChanged: notchOpen = false

    // ---- the two numbers the pill's shape follows -----------------------------------------------
    readonly property bool tucked: notchStyle || docked
    readonly property bool opened: notchStyle ? notchOpen : expanded
    property real dock: tucked ? 1 : 0
    property real open: opened ? 1 : 0
    // tucking in eases to a stop; coming back down settles with a little bounce
    Behavior on dock { NumberAnimation { duration: 480; easing.type: island.tucked ? Easing.OutCubic : Easing.OutBack; easing.overshoot: 0.6 } }
    Behavior on open { NumberAnimation { duration: 440; easing.type: Easing.OutBack; easing.overshoot: 0.8 } }
    readonly property real floating: clamp(1 - dock)   // how far down from the edge
    readonly property real compact: clamp(1 - open)    // how far from opened
    function lerp(a, b, t) { return a + (b - a) * t }
    function clamp(v) { return Math.max(0, Math.min(1, v)) }

    title: "Senada mini player"
    width: wideW + 2 * margin
    height: wideH + 2 * margin
    minimumWidth: width
    maximumWidth: width
    minimumHeight: height
    maximumHeight: height
    color: "transparent"
    // not owned by the main window (a Window declared inside another one is, by default):
    // Windows hides owned windows while their owner is minimized, which is exactly when the
    // mini player shows, and Main.qml then took that for a close and brought the window back
    transientParent: null
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
           | (Qt.platform.os === "windows" ? Qt.Tool : 0)   // no second taskbar button

    // top centre of the screen the main window is on (Wayland: the compositor decides)
    function place(onScreen) {
        if (Qt.platform.pluginName.indexOf("wayland") === 0) {
            session.prepareMiniPlayer()
            return
        }
        if (onScreen)
            screen = onScreen
        x = screen.virtualX + Math.round((screen.width - width) / 2)
        y = screen.virtualY   // the pill keeps its distance from the edge itself (topGap)
    }

    // The window's mask: on Windows and X11 it clips what is drawn as well as the clicks, so it
    // takes in the ears beside the tucked pill and the notch style's bars under it. Asked for at
    // most once per frame, however many parts of the pill moved.
    function updateInputArea() {
        if (visible)
            Qt.callLater(applyInputArea)
    }
    function applyInputArea() {
        if (!visible)
            return
        const below = notchStyle && hasTrack ? hangingBars.y + hangingBars.height - (pill.y + pill.height) : 0
        const left = Math.floor(pill.x - earSize), top = Math.floor(pill.y)
        session.setInputArea(island, left, top, Math.ceil(pill.x + pill.width + earSize) - left,
                             Math.ceil(pill.y + pill.height + below) - top)
    }
    onVisibleChanged: { updateInputArea(); if (!visible) { docked = false; notchOpen = false } }
    onEarSizeChanged: updateInputArea()
    onNotchStyleChanged: updateInputArea()
    onHasTrackChanged: updateInputArea()

    // ---- glass: the cover, blurred and cut to the pill's shape -------------------------------
    Item {
        id: glassArt
        visible: false
        x: pill.x; y: pill.y; width: pill.width; height: pill.height
        Image {
            anchors.fill: parent
            source: island.style === "glass" ? (island.s.image || island.s.imageSmall || "") : ""
            fillMode: Image.PreserveAspectCrop
            sourceSize: Qt.size(256, 256)
            asynchronous: true
        }
    }
    Rectangle {
        id: glassShape
        visible: false
        layer.enabled: true
        x: pill.x; y: pill.y; width: pill.width; height: pill.height
        radius: pill.radius
        topLeftRadius: pill.topLeftRadius
        topRightRadius: pill.topRightRadius
        color: "black"
    }
    MultiEffect {
        visible: island.style === "glass"
        x: pill.x; y: pill.y; width: pill.width; height: pill.height
        source: glassArt
        autoPaddingEnabled: false   // the blur stays inside the pill, so the mask lines up with it
        blurEnabled: true
        blur: 1.0
        blurMax: 48
        saturation: 0.7
        brightness: -0.08
        maskEnabled: true
        maskSource: glassShape
        maskThresholdMin: 0.5
        maskSpreadAtMin: 1.0
    }

    Rectangle {
        id: pill
        objectName: "islandPill"
        // the size at rest (compact, tucked, or the notch) and opened wider
        readonly property real restW: island.notchStyle ? island.notchW : island.lerp(island.compactW, island.dockedW, island.dock)
        readonly property real restH: island.notchStyle ? island.notchH : island.lerp(island.compactH, island.dockedH, island.dock)
        x: Math.round((island.width - width) / 2)
        y: island.topGap * (1 - island.dock)
        width: island.lerp(restW, island.notchStyle ? island.notchOpenW : island.wideW, island.open)
        // (opening overshoots a little: never past the bottom of the window)
        height: Math.min(island.height - y - 1, island.lerp(restH, island.notchStyle ? island.notchOpenH : island.wideH, island.open))
        radius: island.lerp(restH / 2, island.notchStyle ? 24 : 28, island.open)
        // tucked: the top corners go square against the edge of the screen
        topLeftRadius: radius * island.floating
        topRightRadius: radius * island.floating
        // glass: a dark veil over the blurred cover, lit from the left with the song's colour
        color: island.style === "glass" ? "transparent" : "#0b0b0c"
        gradient: island.style === "glass" ? glassVeil : null
        // the edge fades away as the island tucks into the screen's edge
        property color edge: island.style === "glass" ? Qt.rgba(1, 1, 1, 0.16)
                           : island.playing ? Theme.alpha(Theme.mix(Theme.accent, Qt.rgba(1, 1, 1, 1), 0.35), 0.35) : Qt.rgba(1, 1, 1, 0.09)
        Behavior on edge { ColorAnimation { duration: 600 } }
        border.width: 1
        border.color: Qt.rgba(edge.r, edge.g, edge.b, edge.a * island.floating)
        antialiasing: true
        clip: true

        Gradient {
            id: glassVeil
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Theme.alpha(Theme.mix(Theme.accent, Qt.rgba(0, 0, 0, 1), 0.3), 0.45) }
            GradientStop { position: 0.55; color: Qt.rgba(0, 0, 0, 0.3) }
            GradientStop { position: 1; color: Qt.rgba(0, 0, 0, 0.45) }
        }

        palette.windowText: "#f5f5f5"
        palette.text: "#f5f5f5"
        palette.buttonText: "#f5f5f5"
        palette.window: "#0b0b0c"
        palette.base: "#1c1c1c"
        palette.button: "#1c1c1c"

        onWidthChanged: island.updateInputArea()
        onHeightChanged: island.updateInputArea()
        onXChanged: island.updateInputArea()
        onYChanged: island.updateInputArea()

        // pointing at the docked island brings it back down; leaving it starts the wait again.
        // The notch style opens while the pointer is on it, and closes a moment after it left.
        HoverHandler {
            id: pillHover
            onHoveredChanged: {
                if (hovered) {
                    island.docked = false
                    notchClose.stop()
                    if (island.notchStyle)
                        island.notchOpen = true
                } else if (island.notchStyle) {
                    notchClose.restart()
                }
            }
        }
        Timer {
            id: notchClose
            interval: 280
            onTriggered: island.notchOpen = false
        }

        // ---- the always-visible row ------------------------------------------------------
        Item {
            id: header
            visible: !island.notchStyle
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            height: island.lerp(island.compactH, island.dockedH, island.dock)

            // drag to move it, double-click to open Senada again
            DragHandler {
                target: null
                onActiveChanged: if (active) island.startSystemMove()
            }
            TapHandler { onDoubleTapped: island.restore() }

            // parts that come and go shrink their room and fade instead of popping (`shown`, 0 to 1)
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 10
                anchors.rightMargin: 10
                spacing: 0

                // the cover keeps one size and is scaled down while tucked: resizing it would load
                // the image again at every step (Cover.loadSize) and make it flicker
                Item {
                    readonly property real side: island.lerp(40, 36, island.dock)
                    Layout.preferredWidth: side
                    Layout.preferredHeight: side
                    Cover {
                        objectName: "islandCover"
                        anchors.centerIn: parent
                        width: 40
                        height: 40
                        scale: parent.side / 40
                        radius: island.lerp(island.lerp(20, 9, island.dock), 10, island.clamp(island.open)) / scale
                        source: island.s.imageSmall || island.s.image || ""
                        fallbackIcon: "music"
                    }
                }

                // title and artist (lyrics: the title, then the sung line)
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 40
                    Layout.leftMargin: 10
                    spacing: 1
                    readonly property bool ticker: island.style === "lyrics" && island.hasTrack && island.sungLine !== ""
                    Label {
                        Layout.fillWidth: true
                        text: island.hasTrack ? island.s.name : I18n.t("Nothing playing yet")
                        elide: Text.ElideRight
                        color: parent.ticker ? Qt.rgba(1, 1, 1, 0.6) : "#ffffff"
                        font.pixelSize: parent.ticker ? 11 : (island.dock > 0.5 ? 14 : 13)
                        font.weight: parent.ticker ? Font.Normal : Font.DemiBold
                    }
                    Label {
                        Layout.fillWidth: true
                        Layout.maximumHeight: implicitHeight * island.floating
                        visible: island.hasTrack && !parent.ticker && island.floating > 0.01
                        opacity: island.floating
                        text: island.s.artists || ""
                        elide: Text.ElideRight
                        color: Qt.rgba(1, 1, 1, 0.6)
                        font.pixelSize: 11
                    }
                    LyricTicker {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 18
                        visible: parent.ticker
                        text: island.sungLine
                    }
                }

                Label {
                    readonly property real shown: island.style === "classic" || island.style === "glass"
                                                   ? island.floating * island.compact : 0
                    visible: island.hasTrack && shown > 0.01
                    opacity: shown
                    clip: true
                    Layout.leftMargin: 10 * shown
                    Layout.preferredWidth: implicitWidth * shown
                    text: Theme.fmt(player.position) + " / " + Theme.fmt(island.s.durationMs)
                    color: Qt.rgba(1, 1, 1, island.style === "glass" ? 0.75 : 0.6)
                    font.pixelSize: 11
                    font.features: { "tnum": 1 }
                }

                SoundBars {
                    // the wave style, and every style while docked
                    readonly property real shown: (island.style === "wave" ? 1 : island.clamp(island.dock)) * island.compact
                    visible: island.hasTrack && shown > 0.01
                    opacity: shown
                    Layout.leftMargin: 10 * shown
                    Layout.preferredWidth: island.lerp(34, 32, island.dock) * shown
                    Layout.preferredHeight: island.lerp(22, 20, island.dock)
                    running: visible && island.visible
                    playing: island.playing
                    color: island.glow
                }

                // play / pause inside a ring that fills up as the song plays
                AbstractButton {
                    id: playButton
                    readonly property real shown: island.floating * island.compact
                    visible: shown > 0.01
                    opacity: shown
                    scale: shown
                    Layout.leftMargin: 10 * shown
                    Layout.preferredWidth: 38 * shown
                    Layout.preferredHeight: 38
                    enabled: island.hasTrack || player.queue.length > 0
                    hoverEnabled: true
                    focusPolicy: Qt.NoFocus
                    onClicked: player.togglePlay()
                    background: Rectangle {
                        anchors.centerIn: parent
                        width: 38; height: 38
                        radius: width / 2
                        color: playButton.down ? Qt.rgba(1, 1, 1, 0.16) : playButton.hovered ? Qt.rgba(1, 1, 1, 0.1) : "transparent"
                    }
                    contentItem: Item {
                        Shape {
                            anchors.centerIn: parent
                            width: 38; height: 38
                            visible: island.style !== "lyrics"   // that style draws the progress along the bottom
                            preferredRendererType: Shape.CurveRenderer
                            ShapePath {
                                strokeColor: Qt.rgba(1, 1, 1, 0.14)
                                strokeWidth: 2.5
                                fillColor: "transparent"
                                PathAngleArc { centerX: 19; centerY: 19; radiusX: 17; radiusY: 17; startAngle: 0; sweepAngle: 360 }
                            }
                            ShapePath {
                                strokeColor: island.style === "wave" ? island.glow : island.ink
                                strokeWidth: 2.5
                                fillColor: "transparent"
                                capStyle: ShapePath.RoundCap
                                PathAngleArc {
                                    centerX: 19; centerY: 19; radiusX: 17; radiusY: 17
                                    startAngle: -90
                                    sweepAngle: 360 * island.progress
                                }
                            }
                        }
                        Icon {
                            anchors.centerIn: parent
                            glyph: island.playing ? "pause" : "play"
                            size: 18
                            color: "#ffffff"
                        }
                    }
                }

                IconButton {
                    objectName: "islandChevron"
                    visible: island.floating > 0.01
                    opacity: island.floating
                    scale: island.floating
                    Layout.leftMargin: 10 * island.floating
                    Layout.preferredWidth: implicitWidth * island.floating
                    iconName: "chevron-down"
                    size: 20
                    tint: Qt.rgba(1, 1, 1, 0.8)
                    rotation: island.expanded ? 180 : 0
                    Behavior on rotation { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
                    onClicked: island.expanded = !island.expanded
                }
                IconButton {
                    iconName: "open-app"
                    visible: island.floating > 0.01
                    opacity: island.floating
                    scale: island.floating
                    Layout.leftMargin: 10 * island.floating
                    Layout.preferredWidth: implicitWidth * island.floating
                    size: 17
                    tint: Qt.rgba(1, 1, 1, 0.8)
                    onClicked: island.restore()
                }
            }

            // lyrics: how far the song is, a thin line along the bottom of the pill
            Rectangle {
                visible: island.style === "lyrics" && island.hasTrack && opacity > 0.01
                opacity: island.floating * island.compact
                x: island.compactH / 2
                y: parent.height - 5
                width: parent.width - island.compactH
                height: 2
                radius: 1
                color: Qt.rgba(1, 1, 1, 0.12)
                Rectangle {
                    width: parent.width * island.progress
                    height: parent.height
                    radius: 1
                    color: island.glow
                }
            }
        }

        // ---- opened wider: seek bar, controls, lyrics ------------------------------------
        ColumnLayout {
            objectName: "islandBody"
            anchors.top: header.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.leftMargin: 18
            anchors.rightMargin: 18
            anchors.topMargin: 2
            anchors.bottomMargin: 8
            spacing: 4
            opacity: island.clamp((island.open - 0.3) / 0.7)
            visible: !island.notchStyle && opacity > 0

            SeekBar {
                Layout.fillWidth: true
                fontSize: 11
            }

            Row {
                Layout.alignment: Qt.AlignHCenter
                spacing: 14
                IconButton {
                    anchors.verticalCenter: parent.verticalCenter
                    iconName: "previous"; size: 22
                    onClicked: player.previous()
                }
                IconButton {
                    anchors.verticalCenter: parent.verticalCenter
                    iconName: island.playing ? "pause" : "play"
                    size: 22
                    filled: true
                    enabled: island.hasTrack || player.queue.length > 0
                    onClicked: player.togglePlay()
                }
                IconButton {
                    anchors.verticalCenter: parent.verticalCenter
                    iconName: "next"; size: 22
                    onClicked: player.next()
                }
            }

            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.topMargin: 4

                // lines fade out at the edges instead of being cut (a mask, so it works on
                // the black pill and on the glass alike)
                Item {
                    id: lyricsBox
                    anchors.fill: parent
                    layer.enabled: true
                    layer.effect: MultiEffect {
                        maskEnabled: true
                        maskSource: lyricsFade
                        maskThresholdMin: 0.5
                        maskSpreadAtMin: 1.0
                    }
                    LyricsView {
                        id: islandLyrics
                        anchors.fill: parent
                        textSize: 17
                        lineGap: 8
                        followHeight: true   // the lyrics open at the sung line as the pill grows
                        showSource: false
                        // short of room: the words only wipe, the list slides, nothing blurred
                        motion: "slide"
                        wordEffect: "wipe"
                        depth: false
                    }
                }
                Rectangle {
                    id: lyricsFade
                    anchors.fill: parent
                    visible: false
                    layer.enabled: true
                    gradient: Gradient {
                        GradientStop { position: 0; color: "transparent" }
                        GradientStop { position: Math.min(0.45, 28 / Math.max(1, lyricsFade.height)); color: "black" }
                        GradientStop { position: Math.max(0.55, 1 - 36 / Math.max(1, lyricsFade.height)); color: "black" }
                        GradientStop { position: 1; color: "transparent" }
                    }
                }
            }
        }

        // ---- the notch style ----------------------------------------------------------------
        Loader {
            objectName: "islandNotch"
            anchors.fill: parent
            active: island.notchStyle
            sourceComponent: IslandNotch {
                open: island.open
                restHeight: island.notchH
                onRestore: island.restore()
                TapHandler { onDoubleTapped: island.restore() }
            }
        }
    }

    // the notch style: sound bars hanging under the pill, in the song's colour
    SoundBars {
        id: hangingBars
        objectName: "islandHangingBars"
        visible: island.notchStyle && island.hasTrack
        x: pill.x + pill.radius
        y: pill.y + pill.height + 4
        width: pill.width - 2 * pill.radius
        height: 12
        count: 28
        barWidth: 3
        gap: (width - count * barWidth) / (count - 1)
        hang: true
        rest: 0.2
        opacity: 0.85
        running: visible && island.visible
        playing: island.playing
        color: island.glow
    }

    // ---- tucking into the top edge -------------------------------------------------------------
    Timer {
        interval: Math.max(1, island.dockAfter) * 1000
        running: island.visible && island.dockAfter > 0 && island.hasTrack && !island.docked
                 && !island.expanded && !pillHover.hovered && !island.notchStyle
        onTriggered: island.docked = true
    }
    // a new song shows itself before the island tucks away again
    Connections {
        target: player
        function onTrackChanged() { island.docked = false }
    }
    // the inward curves on either side, where the island flows into the edge of the screen:
    // they grow out of the pill as it reaches the edge and shrink back as it comes down
    readonly property color earColor: style === "glass" ? Qt.rgba(0, 0, 0, 0.62) : "#0b0b0c"
    readonly property real earSize: ear * clamp(dock)
    Shape {
        x: pill.x - island.earSize
        y: pill.y
        width: island.earSize
        height: island.earSize
        visible: island.earSize > 0.5
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            fillColor: island.earColor
            strokeColor: "transparent"
            startX: 0; startY: 0
            PathLine { x: island.earSize; y: 0 }
            PathLine { x: island.earSize; y: island.earSize }
            PathArc { x: 0; y: 0; radiusX: island.earSize; radiusY: island.earSize; direction: PathArc.Counterclockwise }
        }
    }
    Shape {
        x: pill.x + pill.width
        y: pill.y
        width: island.earSize
        height: island.earSize
        visible: island.earSize > 0.5
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            fillColor: island.earColor
            strokeColor: "transparent"
            startX: island.earSize; startY: 0
            PathLine { x: 0; y: 0 }
            PathLine { x: 0; y: island.earSize }
            PathArc { x: island.earSize; y: 0; radiusX: island.earSize; radiusY: island.earSize; direction: PathArc.Clockwise }
        }
    }

    Shortcut { sequence: "Space"; onActivated: player.togglePlay() }
}
