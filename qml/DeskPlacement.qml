import QtQuick

// Where a panel of the Desktop full view stands (DeskPlayer.qml: the queue, the lyrics): its own
// place (`home`) until it is dragged, then the place it was left at, kept as shares of the room
// it can move in (`saved`, a session setting) so it stays put when the window is resized.
// While it is carried it follows the pointer, kept inside the room.
QtObject {
    property real roomWidth: 1     // how far its left edge can go from the left of the view
    property real roomHeight: 1    // and its top edge from the top
    property point home
    property var saved: []         // [x, y] as shares of the room, or [] for its own place
    property bool dragging: false
    property bool holding: false
    property point from
    property point at
    signal save(var place)         // a new [x, y] to keep ([] to go back home)

    readonly property bool moved: !!saved && saved.length === 2
    // where it stays when it is not carried (the layout around it follows this, not the drag)
    readonly property point rest: moved ? Qt.point(Math.round(saved[0] * roomWidth), Math.round(saved[1] * roomHeight))
                                        : home
    readonly property point place: dragging ? at : rest
    readonly property bool onRight: rest.x > roomWidth / 2
    property real settledAngle: onRight ? -22 : 22
    property real heldAngle: settledAngle
    readonly property real angle: holding || dragging ? heldAngle : settledAngle
    // Keep the heading's tilt steady, even when grabbed before its last turn has finished.
    Behavior on settledAngle { NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
    onHoldingChanged: if (holding) heldAngle = settledAngle

    function begin() {
        from = rest
        at = rest
        dragging = true
    }
    function move(dx, dy) {
        at = Qt.point(Math.max(0, Math.min(roomWidth, from.x + dx)), Math.max(0, Math.min(roomHeight, from.y + dy)))
    }
    function end() {
        save([at.x / Math.max(1, roomWidth), at.y / Math.max(1, roomHeight)])
        dragging = false
    }
    function putBack() {
        save([])
    }
}
