import QtQuick

// A small drawing of the mini player for the style cards in Settings → Mini player & tray.
Item {
    id: ip
    property string style: "classic"
    property bool live: false          // move the sound bars (the hovered card)
    property real topInset: 0          // room above this item, up to the top of the "screen"
    readonly property bool notch: style === "notch"
    readonly property color warm: "#ff8a5c"
    readonly property real ph: Math.min(height, 34)
    readonly property real pw: Math.min(width, ph * 5.4)

    Rectangle {
        id: pill
        visible: !ip.notch
        anchors.centerIn: parent
        width: ip.pw
        height: ip.ph
        radius: height / 2
        color: "#0b0b0c"
        border.width: 1
        border.color: Qt.rgba(1, 1, 1, 0.1)
        clip: true

        // cover
        Rectangle {
            x: pill.height * 0.16
            anchors.verticalCenter: parent.verticalCenter
            width: pill.height * 0.68
            height: width
            radius: width / 2
            gradient: Gradient {
                GradientStop { position: 0; color: ip.warm }
                GradientStop { position: 1; color: "#c2416b" }
            }
        }
        // title and the line under it
        Column {
            x: pill.height * 0.98
            anchors.verticalCenter: parent.verticalCenter
            spacing: 3
            Rectangle {
                width: pill.width * 0.3
                height: 3.5
                radius: 1.5
                color: "#ffffff"
            }
            Rectangle {
                width: pill.width * 0.2
                height: 2.5
                radius: 1.5
                color: Qt.rgba(1, 1, 1, 0.45)
            }
        }
        // right side: a play / pause ring beside the time or sound bars
        Row {
            anchors.right: parent.right
            anchors.rightMargin: pill.height * 0.3
            anchors.verticalCenter: parent.verticalCenter
            spacing: pill.height * 0.22
            Rectangle {  // the time
                visible: ip.style === "classic"
                anchors.verticalCenter: parent.verticalCenter
                width: pill.width * 0.1; height: 2.5; radius: 1.25
                color: Qt.rgba(1, 1, 1, 0.5)
            }
            Row {  // sound bars
                visible: ip.style === "wave"
                anchors.verticalCenter: parent.verticalCenter
                spacing: 2
                Repeater {
                    model: [0.5, 0.9, 0.65, 1.0, 0.45]
                    Rectangle {
                        required property var modelData
                        required property int index
                        anchors.verticalCenter: parent.verticalCenter
                        width: 2.5
                        height: pill.height * 0.5 * (ip.live ? 0.35 + 0.65 * Math.abs(Math.sin(beat.t * (2 + index) + index)) : modelData)
                        radius: 1.25
                        color: ip.warm
                    }
                }
            }
            Rectangle {  // play / pause, in a ring that fills up
                anchors.verticalCenter: parent.verticalCenter
                width: pill.height * 0.56
                height: width
                radius: width / 2
                color: "transparent"
                border.width: 1.5
                border.color: Qt.rgba(1, 1, 1, 0.3)
                Rectangle {
                    anchors.centerIn: parent
                    width: parent.width * 0.32; height: width * 1.2
                    color: "#ffffff"
                    radius: 1
                }
            }
        }
    }

    // notch: tucked into the top edge, the cover, the sung line, a record, bars hanging under it
    Rectangle {
        id: notchPill
        visible: ip.notch
        x: (ip.width - width) / 2
        y: -ip.topInset
        width: ip.pw * 0.9
        height: ip.topInset + ip.ph * 0.62
        radius: ip.ph * 0.31
        topLeftRadius: 0
        topRightRadius: 0
        color: "#0b0b0c"
        Rectangle {  // cover
            x: notchPill.radius * 0.6
            y: ip.topInset + (ip.ph * 0.62 - height) / 2
            width: ip.ph * 0.4; height: width; radius: 3
            gradient: Gradient {
                GradientStop { position: 0; color: ip.warm }
                GradientStop { position: 1; color: "#c2416b" }
            }
        }
        Rectangle {  // the sung line, in the middle
            anchors.horizontalCenter: parent.horizontalCenter
            y: ip.topInset + ip.ph * 0.31 - height / 2
            width: notchPill.width * 0.42; height: 3; radius: 1.5
            color: "#ffffff"
        }
        Rectangle {  // the record, its label turning
            x: notchPill.width - notchPill.radius * 0.6 - width
            y: ip.topInset + (ip.ph * 0.62 - height) / 2
            width: ip.ph * 0.42; height: width; radius: width / 2
            color: "#050505"
            border.width: 1
            border.color: Qt.rgba(1, 1, 1, 0.3)
            Rectangle {
                anchors.centerIn: parent
                width: parent.width * 0.46; height: width; radius: width / 2
                color: ip.warm
                Rectangle {
                    x: parent.width * 0.15; y: parent.height * 0.15
                    width: parent.width * 0.3; height: width; radius: width / 2
                    color: Qt.rgba(1, 1, 1, 0.6)
                }
                rotation: beat.t * 120
            }
        }
    }
    // the ears where it curves into the edge
    Repeater {
        model: ip.notch ? [-1, 1] : []
        Rectangle {
            required property int modelData
            readonly property real e: ip.ph * 0.18
            x: modelData < 0 ? notchPill.x - e : notchPill.x + notchPill.width
            y: -ip.topInset
            width: e; height: e
            color: "#0b0b0c"
            Rectangle {   // cut the curve with the colour of the "screen" behind
                x: modelData < 0 ? -parent.width : 0
                width: parent.width * 2; height: parent.height * 2
                radius: parent.width
                color: Theme.dark ? "#1a1a1d" : "#d9dadf"
            }
            clip: true
        }
    }
    Row {  // the sound bars hanging under the notch
        visible: ip.notch
        anchors.horizontalCenter: parent.horizontalCenter
        y: notchPill.y + notchPill.height + 2
        spacing: 2.5
        Repeater {
            model: 14
            Rectangle {
                required property int index
                width: 2
                height: ip.ph * 0.26 * (ip.live ? 0.3 + 0.7 * Math.abs(Math.sin(beat.t * (2 + index % 4) + index))
                                                : 0.3 + 0.5 * Math.abs(Math.sin(index * 1.7)))
                radius: 1
                color: ip.warm
            }
        }
    }

    FrameAnimation {
        id: beat
        property real t: 0
        running: ip.live && (ip.style === "wave" || ip.notch)
        onTriggered: t += frameTime
    }
}
