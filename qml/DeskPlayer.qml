import QtQuick
import QtQuick.Controls
import QtQuick.Effects

// Full view as a desktop (Settings → Player → Full view style): the wallpaper is the cover,
// blurred and drifting, or the song's music video (DeskBackdrop), in a frame glowing in the
// cover's colour (DeskGlow); a tall clock with the date stands at the top in the middle, the
// queue is a shelf on the left (DeskQueue), the songs are a cover flow in the middle
// (DeskCoverFlow) and a glass dock along the bottom holds the controls and search (DeskDock).
// The lyrics or the equalizer, when open, stand on the right.
Item {
    id: dp
    property bool active: true            // the full view is on screen
    property string panel: "lyrics"       // "lyrics" | "queue" | "equalizer"
    property bool showPanel: true
    signal closeRequested()
    signal panelRequested(string name)
    readonly property var s: player ? player.state : ({})

    readonly property real margin: 40
    readonly property bool sidePanel: showPanel && panel !== "queue"
    readonly property real panelW: Math.max(240, Math.min(360, width * 0.24))
    readonly property real shelfW: Math.max(250, Math.min(340, width * 0.23))
    property Item frontPanel: sidePanel
    // the colour of the cover, bright enough to glow; a warm amber without one
    readonly property color tint: Theme.songHasColor
                                  ? Qt.hsla(Theme.accent.hslHue, Math.max(0.6, Theme.accent.hslSaturation), 0.56, 1)
                                  : "#ff8a3d"

    // ---- the background: the cover blurred and drifting, or the music video -------------------
    DeskBackdrop {
        id: wall
        objectName: "deskBackdrop"
        anchors.fill: parent
        active: dp.active
        mode: session ? session.deskBackground : "cover"
    }
    // darker on the left (the shelf) and along the bottom (the dock)
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Qt.rgba(0, 0, 0, 0.5) }
            GradientStop { position: 0.45; color: Qt.rgba(0, 0, 0, 0.2) }
            GradientStop { position: 1; color: Qt.rgba(0, 0, 0, 0.3) }
        }
    }
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.rgba(0, 0, 0, 0.25) }
            GradientStop { position: 0.3; color: Qt.rgba(0, 0, 0, 0) }
            GradientStop { position: 0.7; color: Qt.rgba(0, 0, 0, 0) }
            GradientStop { position: 1; color: Qt.rgba(0, 0, 0, 0.5) }
        }
    }

    DeskGlow {
        objectName: "deskGlow"
        anchors.fill: parent
        visible: session ? session.deskGlow : true
        running: dp.active && visible
        tint: dp.tint
    }

    // ---- the clock -----------------------------------------------------------------------------
    Item {
        id: clockBox
        property date now: new Date()
        readonly property var loc: Qt.locale(I18n.lang === "id" ? "id_ID" : "en_US")
        Timer {
            interval: 1000
            running: dp.active
            repeat: true
            triggeredOnStart: true
            onTriggered: clockBox.now = new Date()
        }
        // English as on a lock screen ("Tue Dec 1", "2:30"); Indonesian with its own order and a
        // 24-hour clock ("Sel 1 Des", "20:30")
        readonly property bool english: I18n.lang !== "id"
        anchors.horizontalCenter: parent.horizontalCenter
        y: Math.round(dp.height * 0.03)
        width: Math.max(dateLabel.implicitWidth, time.implicitWidth)
        height: dateLabel.height + time.anchors.topMargin + time.implicitHeight
        Label {
            id: dateLabel
            anchors.horizontalCenter: parent.horizontalCenter
            text: clockBox.loc.toString(clockBox.now, clockBox.english ? "ddd MMM d" : "ddd d MMM")
            color: Qt.rgba(1, 1, 1, 0.88)
            font.family: time.family
            font.pixelSize: Math.round(Math.max(14, Math.min(22, dp.height * 0.024)))
            font.weight: Font.Bold
        }
        GlassClock {
            id: time
            objectName: "deskTime"
            anchors.top: dateLabel.bottom
            anchors.topMargin: -Math.round(pixelSize * 0.08)
            anchors.horizontalCenter: parent.horizontalCenter
            // (Qt's "h" only counts to 12 next to an AM/PM, which a lock screen leaves out)
            text: clockBox.english
                  ? ((clockBox.now.getHours() % 12) || 12) + clockBox.loc.toString(clockBox.now, ":mm")
                  : clockBox.loc.toString(clockBox.now, "H:mm")
            pixelSize: Math.round(Math.max(90, Math.min(220, dp.height * 0.21)))
            backdrop: wall
        }
    }

    // ---- the dock ------------------------------------------------------------------------------
    DeskDock {
        id: dock
        z: 4
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: dp.margin
        anchors.rightMargin: dp.margin
        anchors.bottomMargin: 28
        height: implicitHeight
        tint: dp.tint
        panel: dp.panel
        showPanel: dp.showPanel
        videoState: wall.videoState
        onCloseRequested: dp.closeRequested()
        onPanelRequested: (name) => dp.panelRequested(name)
    }
    // the top of the pill (the round buttons above it stand in the room beside the cover flow)
    readonly property real dockTop: dock.y + dock.height - 56

    // ---- the queue on the left -----------------------------------------------------------------
    // the queue and the lyrics can each be dragged anywhere by their heading (like the dynamic
    // island) and keep that place (DeskPlacement); a double-click on the heading puts one back
    // Use the full cover spread as the placement reference, even when some slots are empty.
    readonly property real coverLeft: width / 2 - flow.shiftAt(flow.reach)
                                      - flow.cardWidth * flow.scaleAt(flow.reach) / 2
    readonly property real coverTop: flow.y + (flow.height - flow.cardHeight) / 2
    readonly property real panelGap: 20
    readonly property real panelTurn: 22 * Math.PI / 180
    function panelPerspective(panelWidth) {
        // Match the projection used by Qt Quick's Rotation at the panel's inner edge.
        return 1 / (1 + panelWidth * Math.sin(panelTurn) / 1024)
    }
    function projectedWidth(panelWidth) {
        return panelWidth * Math.cos(panelTurn) * panelPerspective(panelWidth)
    }

    readonly property real shelfBottom: Math.max(0, dockTop - 12)
    readonly property real shelfHomeY: Math.max(0, Math.min(shelfBottom, Math.round(coverTop - flow.cardHeight * 0.376)))
    readonly property real shelfH: Math.min(shelfBottom - shelfHomeY, shelf.implicitHeight)
    DeskPlacement {
        id: shelfPlace
        home: Qt.point(Math.round(Math.max(0, dp.coverLeft - dp.panelGap - dp.projectedWidth(dp.shelfW))),
                       dp.shelfHomeY)
        roomWidth: Math.max(0, dp.width - dp.shelfW)
        roomHeight: dp.shelfBottom - dp.shelfH
        holding: shelf.holding
        saved: session ? session.deskQueuePos : []
        onSave: (place) => { if (session) session.deskQueuePos = place }
    }
    DeskQueue {
        id: shelf
        objectName: "deskShelf"
        x: shelfPlace.place.x
        y: shelfPlace.place.y
        width: dp.shelfW
        height: dp.shelfH
        // Keep the shelf behind the album cards throughout the drag.
        z: dp.frontPanel === shelf ? 0.5 : 0
        active: dp.active
        tint: dp.tint
        // The tilt follows the settled position so the pointer holds the same spot while dragging.
        mirrored: shelfPlace.onRight
        tilt: shelfPlace.angle
        onMoveStarted: {
            dp.frontPanel = shelf
            shelfPlace.begin()
        }
        onMoving: (dx, dy) => shelfPlace.move(dx, dy)
        onMoveEnded: shelfPlace.end()
        onPutBack: shelfPlace.putBack()
    }

    // ---- the lyrics or the equalizer on the right ----------------------------------------------
    readonly property real lyricsHeight: Math.max(0, dockTop - 64 - Math.round(height * 0.3))
    readonly property real lyricsGripOffset: lyricsHeight / 2
                                            + (lyricsHead.height - lyricsHeight) / 2 * panelPerspective(panelW)
    DeskPlacement {
        id: lyricsPlace
        readonly property real homeX: dp.width - dp.coverLeft + dp.panelGap - (dp.panelW - dp.projectedWidth(dp.panelW))
        readonly property real homeY: dp.coverTop - flow.cardHeight * 0.558 - dp.lyricsGripOffset
        home: Qt.point(Math.round(Math.min(roomWidth, Math.max(0, homeX))),
                       Math.round(Math.min(roomHeight, Math.max(0, homeY))))
        roomWidth: Math.max(0, dp.width - dp.panelW)
        roomHeight: Math.max(0, dp.dockTop - Math.min(180, dp.lyricsHeight))
        holding: lyricsHomeTap.pressed
        saved: session ? session.deskLyricsPos : []
        onSave: (place) => { if (session) session.deskLyricsPos = place }
    }
    Item {
        id: sidePanel
        objectName: "deskSidePanel"
        readonly property bool shown: dp.active && dp.sidePanel
        x: lyricsPlace.place.x
        y: lyricsPlace.place.y
        width: dp.panelW
        // Keep the panel's height during a drag and shorten it only when dropped near the dock.
        height: Math.min(dp.lyricsHeight, Math.max(0, dp.dockTop - lyricsPlace.rest.y))
        z: dp.frontPanel === sidePanel ? 0.5 : 0
        visible: shown
        // turned towards the middle like the queue: the edge at the side of the window stays put
        transform: Rotation {
            origin.x: (22 - angle) / 44 * sidePanel.width
            origin.y: sidePanel.height / 2
            axis { x: 0; y: 1; z: 0 }
            angle: lyricsPlace.angle
        }
        // its heading: carry it by this, double-click to put it back
        Item {
            id: lyricsHead
            objectName: "deskLyricsHead"
            width: parent.width
            height: 26
            Row {
                anchors.verticalCenter: parent.verticalCenter
                spacing: 8
                opacity: lyricsHover.hovered || lyricsCarry.active ? 0.95 : 0.5
                Behavior on opacity { NumberAnimation { duration: 160 } }
                Grid {  // a grip of six dots
                    anchors.verticalCenter: parent.verticalCenter
                    columns: 2
                    spacing: 2
                    Repeater {
                        model: 6
                        Rectangle { width: 3; height: 3; radius: 1.5; color: "#ffffff" }
                    }
                }
                Label {
                    anchors.verticalCenter: parent.verticalCenter
                    text: (dp.panel === "equalizer" ? I18n.t("Equalizer") : I18n.t("Lyrics")).toUpperCase()
                    color: "#ffffff"
                    font.pixelSize: 11
                    font.weight: Font.Bold
                    font.letterSpacing: 2
                }
            }
            DragHandler {
                id: lyricsCarry
                objectName: "deskLyricsCarry"
                target: null
                // once it is carrying the panel, nothing under or over the pointer may take it away
                grabPermissions: PointerHandler.CanTakeOverFromItems | PointerHandler.CanTakeOverFromHandlersOfDifferentType
                cursorShape: Qt.SizeAllCursor
                onActiveChanged: {
                    if (active) {
                        dp.frontPanel = sidePanel
                        lyricsPlace.begin()
                        updatePlace()
                    } else {
                        lyricsPlace.end()
                    }
                }
                onCentroidChanged: if (active) updatePlace()
                function updatePlace() {
                    lyricsPlace.move(centroid.scenePosition.x - centroid.scenePressPosition.x,
                                     centroid.scenePosition.y - centroid.scenePressPosition.y)
                }
            }
            HoverHandler { id: lyricsHover; cursorShape: Qt.SizeAllCursor }
            TapHandler {
                id: lyricsHomeTap
                gesturePolicy: TapHandler.WithinBounds
                onDoubleTapped: lyricsPlace.putBack()
            }
            ToolTip.visible: lyricsHover.hovered && !lyricsCarry.active
            ToolTip.delay: 900
            ToolTip.text: I18n.t("Drag to move, double-click to put back")
        }
        Loader {
            anchors.top: lyricsHead.bottom
            anchors.topMargin: 6
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            active: sidePanel.shown
            sourceComponent: dp.panel === "equalizer" ? eqComp : lyricsComp
        }
    }
    Component {
        id: lyricsComp
        LyricsView { textSize: 20; lineGap: 14 }
    }
    Component {
        id: eqComp
        EqualizerLines { ink: "#ffffff"; accent: dp.tint }
    }

    // ---- the songs in the middle, with a dot for each under them and the seek bar ---------------
    DeskCoverFlow {
        id: flow
        objectName: "deskFlow"
        z: 1
        // always in the middle of the window, under the clock and over the dock: as wide as the
        // widest visible panel leaves room for on both sides. Dragging keeps the space constant.
        readonly property real reserved: Math.min(Math.max(dp.shelfW, sidePanel.shown ? dp.panelW : 0),
                                                  dp.width * 0.3 - dp.margin)
        x: dp.margin + (reserved > 0 ? reserved + 20 : 0)
        width: dp.width - 2 * x
        y: clockBox.y + clockBox.height - 6
        height: seek.y - 34 - y   // room under the cards for the dots
        active: dp.active
        tint: dp.tint
    }
    // the seek bar in the middle over the dock, in line with the round buttons standing on it
    // and short of them: elapsed time, the bar, the time left
    ImmersiveSeek {
        id: seek
        objectName: "deskSeek"
        width: Math.max(220, Math.min(480, 2 * (dock.x + dock.toolsLeft - 24 - dp.width / 2)))
        x: (dp.width - width) / 2
        y: dock.y + dock.toolsMiddle - height / 2
        z: 1
    }
    // a dot for each card, under the leftmost one
    Row {
        id: dots
        objectName: "deskDots"
        x: flow.x + flow.leftEdge
        y: flow.y + flow.bottomEdge + 16
        z: 1
        spacing: 10
        Repeater {
            model: flow.cards
            Rectangle {
                required property var modelData
                readonly property bool here: modelData.offset === flow.focusOffset
                anchors.verticalCenter: parent.verticalCenter
                width: here ? 13 : 9
                height: width
                radius: width / 2
                color: here ? "#ffffff" : Qt.rgba(1, 1, 1, dotHover.hovered ? 0.7 : 0.38)
                HoverHandler { id: dotHover; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: flow.activate(modelData.offset) }
            }
        }
    }
}
