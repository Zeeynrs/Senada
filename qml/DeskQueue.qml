import QtQuick
import QtQuick.Controls
import QtQuick.Effects

// The queue of the Desktop full view (DeskPlayer.qml), turned towards the middle of the room
// from whichever side it is on. Drag it by its heading to put it
// anywhere (DeskPlayer keeps the place); a double-click on the heading puts it back. The heading
// shows the covers of what comes next, the ⌄ folds the list away and the round button beside it
// turns autoplay on and off. The song that plays is a
// glowing pill with bars moving to the music; the songs after it follow, nine at a time (scroll
// for the rest), the last fading a little. Click one to play it, or drag it up or down to change
// the order (QueueReorder, like the queue panel).
Item {
    id: dq
    property bool active: true
    property bool compact: false
    property color tint: "#ff8a3d"
    property bool folded: false
    property bool mirrored: false   // on the right side of the room: it leans the other way
    property real tilt: mirrored ? -22 : 22
    readonly property bool holding: homeTap.pressed
    signal moveStarted()
    signal moving(real dx, real dy)   // how far it has been dragged, in window pixels
    signal moveEnded()
    signal putBack()
    readonly property var s: player ? player.state : ({})
    readonly property var upcoming: active ? player.queue : []
    // the list holds the whole queue and scrolls; the shelf is as tall as nine rows at most
    readonly property int maxShown: 9
    readonly property int rowsShown: Math.min(upcoming.length, maxShown)
    readonly property real rowHeight: compact ? 40 : 54
    readonly property real rowGap: 2
    readonly property real listTop: (dq.s.hasTrack ? head.height + 8 + now.height : head.height) + 6
    readonly property real listNeeded: rowsShown > 0 ? rowsShown * (rowHeight + rowGap) - rowGap : 0
    implicitHeight: folded ? head.height : listTop + listNeeded + 8
    readonly property color glowInk: Qt.lighter(tint, 1.3)

    // turned towards the middle of the room: the edge at the side of the window stays put and
    // the inner edge goes back
    transform: Rotation {
        origin.x: (22 - angle) / 44 * dq.width
        origin.y: dq.height / 2
        axis { x: 0; y: 1; z: 0 }
        angle: dq.tilt
    }

    // the shelf: dark glass with a fine line down its right side
    Rectangle {
        anchors.fill: parent
        anchors.topMargin: -10
        radius: 18
        color: Qt.rgba(0.04, 0.04, 0.06, 0.38)
        visible: !dq.folded
    }
    Rectangle {
        anchors.right: parent.right
        y: head.height + 8
        width: 1
        height: parent.height - y
        visible: !dq.folded
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0.28) }
            GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0.02) }
        }
    }

    // ---- the heading ----
    Item {
        id: head
        objectName: "deskQueueHead"
        x: 8
        width: parent.width - 16
        height: dq.compact ? 48 : 54
        // carried by the heading; the distance is taken in the window, which this shelf's tilt
        // does not bend
        DragHandler {
            id: carry
            objectName: "deskQueueCarry"
            target: null
            // once it is carrying the shelf, nothing under or over the pointer may take it away
            grabPermissions: PointerHandler.CanTakeOverFromItems | PointerHandler.CanTakeOverFromHandlersOfDifferentType
            cursorShape: Qt.SizeAllCursor
            onActiveChanged: {
                if (active) {
                    dq.moveStarted()
                    updatePlace()
                } else {
                    dq.moveEnded()
                }
            }
            onCentroidChanged: if (active) updatePlace()
            function updatePlace() {
                dq.moving(centroid.scenePosition.x - centroid.scenePressPosition.x,
                          centroid.scenePosition.y - centroid.scenePressPosition.y)
            }
        }
        HoverHandler { id: headHover; cursorShape: Qt.SizeAllCursor }
        TapHandler {
            id: homeTap
            gesturePolicy: TapHandler.WithinBounds
            onDoubleTapped: dq.putBack()
        }
        ToolTip.visible: headHover.hovered && !carry.active
        ToolTip.delay: 900
        ToolTip.text: I18n.t("Drag to move, double-click to put back")
        Item {  // the next covers, stacked and fanned a little
            id: stack
            width: dq.compact ? 31 : 40
            height: dq.compact ? 36 : 44
            anchors.verticalCenter: parent.verticalCenter
            Repeater {
                model: dq.upcoming.slice(0, 3).reverse()
                Cover {
                    required property var modelData
                    required property int index
                    readonly property int fromTop: Math.min(3, dq.upcoming.length) - 1 - index
                    x: fromTop * (dq.compact ? 3 : 4)
                    y: 6 - fromTop * 4
                    width: dq.compact ? 25 : 34
                    height: width
                    radius: 5
                    rotation: -fromTop * 6
                    opacity: 1 - fromTop * 0.22
                    simple: true
                    keep: false
                    source: modelData.imageSmall || modelData.image || ""
                }
            }
        }
        Column {
            anchors.left: stack.right
            anchors.leftMargin: 8
            anchors.right: autoplayButton.left
            anchors.rightMargin: 8
            anchors.verticalCenter: parent.verticalCenter
            Row {
                width: parent.width
                spacing: 4
                Label {
                    width: Math.min(implicitWidth, Math.max(0, parent.width - foldIcon.width - parent.spacing))
                    text: I18n.t("Continue playing")
                    color: "#ffffff"
                    font.pixelSize: dq.compact ? 13 : 17
                    font.weight: Font.Bold
                    elide: Text.ElideRight
                }
                Icon {
                    id: foldIcon
                    objectName: "deskQueueFold"
                    anchors.verticalCenter: parent.verticalCenter
                    glyph: "chevron-down"
                    size: 13
                    color: "#ffffff"
                    rotation: dq.folded ? -90 : 0
                    Behavior on rotation { NumberAnimation { duration: 180 } }
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: dq.folded = !dq.folded }
                }
            }
            Label {
                width: parent.width
                text: dq.upcoming.length === 0 ? I18n.t("The queue is empty")
                      : player.autoplay ? I18n.t("Up next on YouTube Music")
                      : I18n.n("{n} song up next", "{n} songs up next", dq.upcoming.length)
                color: Qt.rgba(1, 1, 1, 0.6)
                font.pixelSize: 12
                elide: Text.ElideRight
            }
        }
        Rectangle {  // autoplay on / off
            id: autoplayButton
            objectName: "deskAutoplay"
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            width: dq.compact ? 25 : 30
            height: width
            radius: 14
            readonly property bool on: player ? player.autoplay : false
            color: on ? Qt.rgba(1, 1, 1, apHover.hovered ? 0.26 : 0.18) : Qt.rgba(1, 1, 1, apHover.hovered ? 0.14 : 0.06)
            border.width: 1
            border.color: Qt.rgba(1, 1, 1, on ? 0.4 : 0.18)
            Icon {
                anchors.centerIn: parent
                glyph: "refresh"
                size: 14
                color: Qt.rgba(1, 1, 1, autoplayButton.on ? 1 : 0.55)
            }
            HoverHandler { id: apHover; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: player.setAutoplay(!autoplayButton.on) }
            ToolTip.visible: apHover.hovered
            ToolTip.delay: 400
            ToolTip.text: autoplayButton.on ? I18n.t("Autoplay is on: similar songs follow the queue")
                                            : I18n.t("Autoplay is off")
        }
    }

    // ---- the song that plays ----
    Item {
        id: now
        y: head.height + 8
        width: parent.width
        height: dq.compact ? 54 : 66
        visible: !!dq.s.hasTrack && !dq.folded
        RectangularShadow {
            anchors.fill: parent
            radius: 12
            blur: 26
            spread: -2
            color: Qt.rgba(dq.tint.r, dq.tint.g, dq.tint.b, 0.55)
        }
        Rectangle {
            anchors.fill: parent
            radius: 12
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: Qt.rgba(dq.tint.r * 0.75, dq.tint.g * 0.62, dq.tint.b * 0.5, 0.92) }
                GradientStop { position: 1; color: Qt.rgba(dq.tint.r * 0.42, dq.tint.g * 0.32, dq.tint.b * 0.28, 0.85) }
            }
            border.width: 1.5
            border.color: Qt.rgba(Math.min(1, dq.tint.r + 0.2), Math.min(1, dq.tint.g + 0.15), Math.min(1, dq.tint.b + 0.1), 0.95)
        }
        Rectangle {  // a sheen across the top
            anchors.fill: parent
            anchors.margins: 1.5
            radius: 11
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0.16) }
                GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, 0) }
            }
        }
        Cover {
            id: nowCover
            x: 9
            anchors.verticalCenter: parent.verticalCenter
            width: dq.compact ? 37 : 48
            height: width
            radius: 6
            source: dq.s.imageSmall || dq.s.image || ""
        }
        Column {
            anchors.left: nowCover.right
            anchors.leftMargin: 10
            anchors.right: bars.left
            anchors.rightMargin: 8
            anchors.verticalCenter: parent.verticalCenter
            Label {
                width: parent.width
                text: dq.s.name || ""
                color: dq.glowInk
                font.pixelSize: dq.compact ? 13 : 16
                font.weight: Font.Bold
                elide: Text.ElideRight
            }
            Label {
                width: parent.width
                text: dq.s.artists || ""
                color: Qt.rgba(1, 1, 1, 0.85)
                font.pixelSize: 13
                elide: Text.ElideRight
            }
        }
        SoundBars {
            id: bars
            anchors.right: parent.right
            anchors.rightMargin: 12
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 12
            width: 14
            height: 14
            count: 3
            barWidth: 3
            gap: 2
            color: dq.glowInk
            running: dq.active
            playing: !!dq.s.isPlaying
        }
    }

    // ---- the songs after it: click to play, drag to move ----
    ListView {
        id: list
        objectName: "deskQueue"
        readonly property QueueReorder reorder: QueueReorder { view: list }
        y: dq.listTop
        height: Math.max(0, Math.min(dq.listNeeded, dq.height - y))   // nine rows; the rest scroll in
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.rightMargin: 8
        visible: !dq.folded
        clip: true
        spacing: dq.rowGap
        model: dq.upcoming
        // Keep the row and its pointer grab alive as the list scrolls past its original place.
        currentIndex: reorder.from
        highlightFollowsCurrentItem: false
        // a few rows above and below the shelf are made ahead, so their covers are loaded before
        // they scroll in (a queue of a hundred songs does not make a hundred rows)
        cacheBuffer: Math.ceil(4 * (dq.rowHeight + dq.rowGap))
        boundsBehavior: Flickable.StopAtBounds
        SmoothScroll {
            flickable: list
            acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        }
        Component.onCompleted: player.refreshQueue()
        // the list fades out towards its end
        layer.enabled: GraphicsInfo.api !== GraphicsInfo.Software
        layer.effect: MultiEffect {
            maskEnabled: true
            maskSource: fade
            maskThresholdMin: 0.5
            maskSpreadAtMin: 1.0
        }
        delegate: Item {
            id: entry
            objectName: "deskQueueRow"
            required property var modelData
            required property int index
            readonly property var track: modelData
            readonly property bool dragged: list.reorder.from === index
            width: list.width
            height: dq.rowHeight
            z: dragged ? 10 : 0
            // while dragged it follows the pointer above the others, which make room
            transform: Translate {
                y: entry.dragged ? list.reorder.delta : list.reorder.shift(entry.index)
                Behavior on y {
                    enabled: !entry.dragged
                    NumberAnimation { duration: 160; easing.type: Easing.OutCubic }
                }
            }
            Rectangle {
                anchors.fill: parent
                radius: 10
                color: entry.dragged ? Qt.rgba(0.12, 0.12, 0.15, 0.92)
                                     : Qt.rgba(1, 1, 1, entryHover.hovered ? 0.08 : 0)
                border.width: entry.dragged ? 1 : 0
                border.color: Qt.rgba(dq.tint.r, dq.tint.g, dq.tint.b, 0.8)
                Behavior on color { ColorAnimation { duration: 120 } }
            }
            Cover {
                id: entryCover
                x: 10
                anchors.verticalCenter: parent.verticalCenter
                width: dq.compact ? 31 : 40
                height: width
                opacity: 0.9
                // a plain picture: drawn as soon as it is loaded however many rows there are (the
                // rounded, shader-cut covers did not always show in a list like this), and let go
                // of once the song has played and its row is gone (its copy on disk stays)
                simple: true
                keep: false
                source: entry.modelData.imageSmall || entry.modelData.image || ""
            }
            Column {
                anchors.left: entryCover.right
                anchors.leftMargin: 10
                anchors.right: parent.right
                anchors.rightMargin: 8
                anchors.verticalCenter: parent.verticalCenter
                Label {
                    width: parent.width
                    text: entry.modelData.name || ""
                    color: Qt.rgba(1, 1, 1, entryHover.hovered || entry.dragged ? 1 : 0.86)
                    font.pixelSize: dq.compact ? 12 : 15
                    elide: Text.ElideRight
                }
                Label {
                    width: parent.width
                    text: entry.modelData.artists || ""
                    color: Qt.rgba(1, 1, 1, 0.5)
                    font.pixelSize: dq.compact ? 11 : 13
                    elide: Text.ElideRight
                }
            }
            DragHandler {
                target: null
                xAxis.enabled: false
                cursorShape: Qt.ClosedHandCursor
                grabPermissions: PointerHandler.CanTakeOverFromItems | PointerHandler.CanTakeOverFromHandlersOfDifferentType
                function viewY(p) {
                    return list.mapFromItem(null, p.x, p.y).y
                }
                onActiveChanged: {
                    if (active)  // from where the button went down, so the row stays under the pointer
                        list.reorder.begin(entry.index, entry.height, viewY(centroid.scenePressPosition))
                    else if (entry.dragged)
                        list.reorder.finish()
                }
                onCentroidChanged: if (active && entry.dragged) list.reorder.update(viewY(centroid.scenePosition))
            }
            HoverHandler { id: entryHover; cursorShape: Qt.PointingHandCursor }
            TapHandler {
                gesturePolicy: TapHandler.WithinBounds
                onTapped: player.skip(entry.index + 1)
            }
            ToolTip.visible: entryHover.hovered && !list.reorder.active
            ToolTip.delay: 900
            ToolTip.text: I18n.t("Click to play, drag to move")
        }
    }
    Rectangle {
        id: fade
        anchors.fill: list
        visible: false
        layer.enabled: true
        gradient: Gradient {
            GradientStop { position: 0; color: "black" }
            GradientStop { position: Math.max(0.4, 1 - 70 / Math.max(1, fade.height)); color: "black" }
            GradientStop { position: 1; color: Qt.rgba(0, 0, 0, 0.55) }   // the last row fades a little
        }
    }
}
