import QtQuick
import QtQuick.Controls

// A small drawing of the full view in one style, for the cards in Settings → Appearance:
//   visualizer  the cover large, the spectrum standing on the seek bar, the lyrics beside it
//   vinyl       a record on the left edge with its tonearm, the lyrics fanned out around it
//   poster      the cover large, the title upright beside it, a headline and a pull quote
//   cinema      a screen in a dark room, a wide still between black bars, a subtitle under it
//   desk        a glowing frame, a tall clock, a shelf on the left, a cover flow and a dock
// Always dark, like the full view itself (it sits on the blurred cover art).
Item {
    id: pv
    property string style: "visualizer"
    readonly property real w: width
    readonly property real h: height
    readonly property color warm1: "#ff8a5c"
    readonly property color warm2: "#c2416b"
    clip: true

    // blurred album art behind everything
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#3b1f2e" }
            GradientStop { position: 0.55; color: "#1d1a2b" }
            GradientStop { position: 1; color: "#10141c" }
        }
    }
    // a lyric line: the sung one bright, the others faint
    component Line: Rectangle {
        property bool sung: false
        height: sung ? 5 : 4
        radius: height / 2
        color: sung ? "#ffffff" : Qt.rgba(1, 1, 1, 0.32)
    }

    // ---- visualizer ---------------------------------------------------------------------
    Item {
        anchors.fill: parent
        visible: ["vinyl", "poster", "cinema", "desk"].indexOf(pv.style) < 0
        readonly property real x0: pv.w * 0.12
        readonly property real side: pv.h * 0.44

        Rectangle {  // cover
            x: parent.x0
            y: pv.h * 0.12
            width: parent.side
            height: width
            radius: width * 0.06
            gradient: Gradient {
                GradientStop { position: 0; color: pv.warm1 }
                GradientStop { position: 1; color: pv.warm2 }
            }
        }
        Column {  // title, the spectrum on the seek bar, controls
            x: parent.x0
            y: pv.h * 0.12 + parent.side + pv.h * 0.05
            width: parent.side
            spacing: 3
            Rectangle { width: parent.width * 0.55; height: 5; radius: 2.5; color: "#ffffff" }
            Rectangle { width: parent.width * 0.36; height: 3; radius: 1.5; color: Qt.rgba(1, 1, 1, 0.45) }
            Row {
                topPadding: 3
                height: pv.h * 0.07
                spacing: 1.5
                Repeater {
                    model: 18
                    Rectangle {
                        required property int index
                        anchors.bottom: parent.bottom
                        width: (pv.h * 0.44 - 17 * 1.5) / 18
                        height: pv.h * (0.015 + 0.045 * Math.abs(Math.sin(index * 1.3 + 0.4)))
                        radius: width / 2
                        color: index < 8 ? Qt.rgba(0.62, 0.84, 1, 0.95) : Qt.rgba(1, 1, 1, 0.3)
                    }
                }
            }
            Rectangle { width: parent.width; height: 2; radius: 1; color: Qt.rgba(1, 1, 1, 0.3)
                Rectangle { width: parent.width * 0.45; height: parent.height; radius: 1; color: Qt.rgba(0.62, 0.84, 1, 0.95) } }
            Rectangle { anchors.horizontalCenter: parent.horizontalCenter; width: 9; height: 9; radius: 4.5; color: "#ffffff" }
        }
        Column {  // lyrics
            x: pv.w * 0.56
            y: pv.h * 0.2
            spacing: pv.h * 0.075
            Repeater {
                model: [0.55, 0.4, 0.62, 0.34, 0.5, 0.44]
                Line { required property var modelData; required property int index
                       width: pv.w * 0.38 * modelData; sung: index === 2 }
            }
        }
    }

    // ---- vinyl --------------------------------------------------------------------------
    Item {
        anchors.fill: parent
        visible: pv.style === "vinyl"
        readonly property real rad: pv.h * 0.4
        readonly property real cx: rad * 0.36
        readonly property real cy: pv.h * 0.42

        Repeater {  // lyrics fanned out around the record
            model: [-24, -16, -8, 0, 8, 16, 24]
            Item {
                required property var modelData
                required property int index
                x: parent.cx
                y: parent.cy
                rotation: modelData
                Line {
                    x: parent.parent.rad + pv.h * 0.09
                    y: -height / 2
                    width: pv.w * [0.2, 0.16, 0.24, 0.27, 0.22, 0.15, 0.19][index]
                    sung: modelData === 0
                    opacity: 1 - Math.abs(modelData) / 40
                }
            }
        }
        Rectangle {  // record
            x: parent.cx - parent.rad
            y: parent.cy - parent.rad
            width: parent.rad * 2
            height: width
            radius: width / 2
            gradient: Gradient {
                GradientStop { position: 0; color: "#24242a" }
                GradientStop { position: 1; color: "#08080a" }
            }
            Repeater {  // grooves
                model: [0.88, 0.76, 0.64]
                Rectangle {
                    required property var modelData
                    anchors.centerIn: parent
                    width: parent.width * modelData
                    height: width
                    radius: width / 2
                    color: "transparent"
                    border.color: Qt.rgba(1, 1, 1, 0.08)
                }
            }
            Rectangle {  // label
                anchors.centerIn: parent
                width: parent.width * 0.42
                height: width
                radius: width / 2
                gradient: Gradient {
                    GradientStop { position: 0; color: pv.warm1 }
                    GradientStop { position: 1; color: pv.warm2 }
                }
            }
            Rectangle { anchors.centerIn: parent; width: 4; height: 4; radius: 2; color: "#e6e6e6" }
        }
        Item {  // tonearm
            x: parent.cx + parent.rad * 0.98
            y: parent.cy - parent.rad * 0.86
            Rectangle { x: -width / 2; y: -height / 2; width: parent.parent.rad * 0.24; height: width; radius: width / 2; color: "#2c2c31" }
            Item {
                rotation: 104
                Rectangle { x: -4; y: -1.25; width: parent.parent.parent.rad * 1.0; height: 2.5; radius: 1.25; color: "#d8d8d8" }
                Rectangle { x: parent.parent.parent.rad * 0.94; y: -3.5; width: parent.parent.parent.rad * 0.2; height: 7; radius: 1.5; color: "#3a3a40" }
            }
            Rectangle { x: -3; y: -3; width: 6; height: 6; radius: 3; color: "#f0f0f0" }
        }
        Row {  // title on the left, controls in the middle of the bottom strip
            x: pv.w * 0.05
            y: pv.h * 0.86
            spacing: pv.w * 0.18
            Column {
                spacing: 3
                Rectangle { width: pv.w * 0.16; height: 4; radius: 2; color: "#ffffff" }
                Rectangle { width: pv.w * 0.1; height: 3; radius: 1.5; color: Qt.rgba(1, 1, 1, 0.45) }
            }
            Column {
                spacing: 3
                Row {
                    anchors.horizontalCenter: parent.horizontalCenter
                    spacing: 5
                    Repeater {
                        model: [4, 4, 8, 4, 4]
                        Rectangle { required property var modelData; anchors.verticalCenter: parent.verticalCenter
                                    width: modelData; height: modelData; radius: modelData / 2
                                    color: modelData > 4 ? "#ffffff" : Qt.rgba(1, 1, 1, 0.6) }
                    }
                }
                Rectangle { width: pv.w * 0.26; height: 2; radius: 1; color: Qt.rgba(1, 1, 1, 0.3)
                    Rectangle { width: parent.width * 0.6; height: parent.height; radius: 1; color: "#ffffff" } }
            }
        }
    }

    // the strip of controls along the bottom, shared by the poster drawing
    // (an inline component cannot see `pv`: it gets the size)
    component BottomStrip: Row {
        id: strip
        property real w
        property real h
        x: strip.w * 0.05
        y: strip.h * 0.86
        spacing: strip.w * 0.18
        Column {
            spacing: 3
            Rectangle { width: strip.w * 0.16; height: 4; radius: 2; color: "#ffffff" }
            Rectangle { width: strip.w * 0.1; height: 3; radius: 1.5; color: Qt.rgba(1, 1, 1, 0.45) }
        }
        Column {
            spacing: 3
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 5
                Repeater {
                    model: [4, 4, 8, 4, 4]
                    Rectangle { required property var modelData; anchors.verticalCenter: parent.verticalCenter
                                width: modelData; height: modelData; radius: modelData / 2
                                color: modelData > 4 ? "#ffffff" : Qt.rgba(1, 1, 1, 0.6) }
                }
            }
            Rectangle { width: strip.w * 0.26; height: 2; radius: 1; color: Qt.rgba(1, 1, 1, 0.3)
                Rectangle { width: parent.width * 0.5; height: parent.height; radius: 1; color: "#ffffff" } }
        }
    }

    // ---- poster ---------------------------------------------------------------------------
    Item {
        anchors.fill: parent
        visible: pv.style === "poster"
        Rectangle {  // the cover's colour field
            anchors.fill: parent
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#5a2236" }
                GradientStop { position: 0.6; color: "#141218" }
            }
        }
        Rectangle {  // the cover
            x: pv.w * 0.05
            y: pv.h * 0.1
            width: pv.h * 0.66
            height: width
            gradient: Gradient {
                GradientStop { position: 0; color: pv.warm1 }
                GradientStop { position: 1; color: pv.warm2 }
            }
            Rectangle { width: parent.width; height: 5; color: Qt.rgba(0, 0, 0, 0.4) }
        }
        Label {  // the title, upright
            x: pv.w * 0.05 + pv.h * 0.66 + 4
            y: pv.h * 0.1 + pv.h * 0.66
            transformOrigin: Item.TopLeft
            rotation: -90
            text: "SENADA"
            color: "#ffffff"
            font.pixelSize: pv.h * 0.13
            font.weight: Font.Black
        }
        Column {  // headline, rule, pull quote
            x: pv.w * 0.52
            y: pv.h * 0.12
            spacing: 5
            Rectangle { width: 14; height: 2; color: pv.warm1 }
            Rectangle { width: pv.w * 0.3; height: 7; radius: 2; color: "#ffffff" }
            Rectangle { width: pv.w * 0.18; height: 3; radius: 1.5; color: Qt.rgba(1, 1, 1, 0.5) }
            Rectangle { width: pv.w * 0.42; height: 1; color: Qt.rgba(1, 1, 1, 0.3) }
            Item { width: 1; height: 2 }
            Row {
                spacing: 4
                Label { text: "“"; color: pv.warm1; font.pixelSize: pv.h * 0.18; font.weight: Font.Bold; height: pv.h * 0.12 }
                Column {
                    spacing: 4
                    topPadding: 3
                    Rectangle { width: pv.w * 0.32; height: 5; radius: 2; color: "#ffffff" }
                    Rectangle { width: pv.w * 0.22; height: 5; radius: 2; color: "#ffffff" }
                    Rectangle { width: pv.w * 0.26; height: 3; radius: 1.5; color: Qt.rgba(1, 1, 1, 0.45) }
                }
            }
        }
        BottomStrip { w: pv.w; h: pv.h }
    }

    // ---- cinema ---------------------------------------------------------------------------
    Item {
        anchors.fill: parent
        visible: pv.style === "cinema"
        Rectangle { anchors.fill: parent; color: "#060607" }
        Rectangle {  // light from the screen on the room
            x: pv.w * 0.08; y: pv.h * 0.04
            width: pv.w * 0.84; height: pv.h * 0.74
            radius: height * 0.3
            opacity: 0.35
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.rgba(1, 0.55, 0.36, 0.0) }
                GradientStop { position: 0.5; color: Qt.rgba(1, 0.55, 0.36, 0.35) }
                GradientStop { position: 1; color: Qt.rgba(1, 0.55, 0.36, 0.0) }
            }
        }
        Rectangle {  // the 16:9 screen
            id: cinemaScreen
            width: pv.w * 0.7
            height: width * 9 / 16
            x: (pv.w - width) / 2
            y: pv.h * 0.08
            color: "#020203"
            border.width: 1
            border.color: Qt.rgba(1, 1, 1, 0.08)
            Rectangle {  // the wide still between the bars
                anchors.centerIn: parent
                width: parent.width
                height: width / 2.39
                gradient: Gradient {
                    GradientStop { position: 0; color: pv.warm1 }
                    GradientStop { position: 1; color: pv.warm2 }
                }
                Column {  // the opening credits
                    anchors.centerIn: parent
                    spacing: 3
                    Rectangle { anchors.horizontalCenter: parent.horizontalCenter; width: cinemaScreen.width * 0.36; height: 5; radius: 1; color: "#ffffff" }
                    Rectangle { anchors.horizontalCenter: parent.horizontalCenter; width: cinemaScreen.width * 0.2; height: 3; radius: 1; color: Qt.rgba(1, 1, 1, 0.7) }
                }
            }
            Rectangle {  // a subtitle in the lower bar
                anchors.horizontalCenter: parent.horizontalCenter
                y: parent.height - (parent.height - parent.width / 2.39) / 4 - 2
                width: parent.width * 0.46; height: 4; radius: 1
                color: "#ffffff"
            }
        }
        BottomStrip { w: pv.w; h: pv.h }
    }

    // ---- desk ---------------------------------------------------------------------------------
    Item {
        anchors.fill: parent
        visible: pv.style === "desk"
        Rectangle {  // the cover as the wallpaper
            anchors.fill: parent
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#1c1a20" }
                GradientStop { position: 0.6; color: "#2b2430" }
                GradientStop { position: 1; color: "#16151b" }
            }
        }
        Rectangle {  // the glowing frame
            anchors.fill: parent
            color: "transparent"
            border.width: Math.max(2, pv.h * 0.025)
            border.color: Qt.rgba(1, 0.54, 0.24, 0.85)
        }
        Label {  // the tall clock, top middle
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.horizontalCenterOffset: implicitWidth * 0.2  // it is squeezed towards its left edge
            y: pv.h * 0.02
            text: "2:30"
            color: "#e0a873"
            font.pixelSize: pv.h * 0.26
            font.weight: Font.Light
            transform: Scale { xScale: 0.6 }
        }
        Column {  // the shelf: the playing song as a glowing pill, the rest under it
            x: pv.w * 0.05; y: pv.h * 0.34
            spacing: pv.h * 0.035
            Rectangle {
                width: pv.w * 0.2; height: pv.h * 0.09
                radius: height / 3
                color: Qt.rgba(1, 0.54, 0.24, 0.3)
                border.color: Qt.rgba(1, 0.54, 0.24, 0.9)
                Rectangle { x: 3; anchors.verticalCenter: parent.verticalCenter
                            width: parent.height - 6; height: width; radius: 2; color: pv.warm1 }
            }
            Repeater {
                model: 4
                Row {
                    required property int index
                    leftPadding: 3
                    spacing: 3
                    opacity: 1 - index * 0.2
                    Rectangle { width: pv.h * 0.06; height: width; radius: 2; color: Qt.rgba(1, 1, 1, 0.35) }
                    Rectangle { anchors.verticalCenter: parent.verticalCenter
                                width: pv.w * (0.07 + 0.025 * (index % 2)); height: 3; radius: 1.5; color: Qt.rgba(1, 1, 1, 0.5) }
                }
            }
        }
        Repeater {  // the cover flow
            model: [-2, -1, 1, 2, 0]
            Rectangle {
                required property var modelData
                readonly property int away: Math.abs(modelData)
                readonly property real side: pv.h * (away === 0 ? 0.32 : away === 1 ? 0.25 : 0.2)
                width: side
                height: side * 1.22
                x: pv.w * 0.55 - width / 2 + modelData * pv.h * (away === 1 ? 0.25 : 0.21)
                y: pv.h * 0.56 - height / 2
                radius: 3
                color: Qt.rgba(1, 1, 1, away === 0 ? 0.14 : 0.08)
                border.color: Qt.rgba(1, 1, 1, away === 0 ? 0.35 : 0.15)
                Rectangle {
                    x: 2; y: 2
                    width: parent.width - 4; height: width
                    radius: 2
                    opacity: parent.away === 0 ? 1 : 0.6
                    gradient: Gradient {
                        GradientStop { position: 0; color: pv.warm1 }
                        GradientStop { position: 1; color: pv.warm2 }
                    }
                }
            }
        }
        Rectangle {  // the dock, in the middle of the bottom
            anchors.horizontalCenter: parent.horizontalCenter
            y: pv.h * 0.84
            width: pv.w * 0.6; height: pv.h * 0.09
            radius: height / 2
            color: Qt.rgba(0, 0, 0, 0.45)
            border.color: Qt.rgba(1, 1, 1, 0.18)
            Row {
                x: parent.height * 0.3
                anchors.verticalCenter: parent.verticalCenter
                spacing: 4
                Rectangle { width: 6; height: 6; radius: 3; color: Qt.rgba(1, 0.54, 0.24, 1) }
                Repeater {
                    model: [3, 5, 3]
                    Rectangle { required property var modelData; anchors.verticalCenter: parent.verticalCenter
                                width: modelData; height: modelData; radius: modelData / 2; color: "#ffffff" }
                }
            }
            Rectangle { x: parent.width * 0.32; anchors.verticalCenter: parent.verticalCenter
                        width: parent.width * 0.36; height: 2; radius: 1; color: Qt.rgba(1, 1, 1, 0.3)
                Rectangle { width: parent.width * 0.4; height: parent.height; radius: 1; color: "#ffffff" } }
        }
    }
}
