import QtQuick
import QtQuick.Controls
import QtQuick.Effects

Item {
    id: lv
    property int textSize: 26     // synced lines; plain lyrics are a little smaller
    property int lineGap: 22
    property bool followHeight: false   // keep the sung line in place while the view grows/shrinks
    property bool showSource: true      // the lyrics-source menu under the lines (off in the mini player)
    readonly property int dotSize: Math.max(6, Math.round(textSize * 0.38))   // the interlude dots
    // how the lyrics move (Settings → Lyrics); the mini player, short of room, keeps it simple
    property string motion: Theme.lyricsMotion        // on to the next line: "slide", "spring", "none"
    property string wordEffect: Theme.lyricsWord      // karaoke words: "wipe", "rise", "pop"
    property bool depth: Theme.lyricsDepth            // lines away from the sung one a little blurred
    // the blur needs the GPU (the software renderer draws no effects)
    readonly property bool canBlur: GraphicsInfo.api !== GraphicsInfo.Software

    // jump to the sung line, e.g. after the view was hidden or resized (the list only moves
    // by itself when the line changes)
    function settle() {
        if (list.currentIndex < 0 || list.height <= 0)
            return
        list.positionViewAtIndex(list.currentIndex, ListView.Beginning)
        list.contentY = Math.max(list.originY, list.contentY - list.preferredHighlightBegin)
    }

    // the user scrolling (the wheel glides on for a moment) is no jump to spring after
    LyricMotion { id: motion; list: list; mode: lv.motion; paused: wheel.glide.running || wheel.coast.running }

    ListView {
        id: list
        SmoothScroll { id: wheel; flickable: list }
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: sourceButton.top
        clip: true
        model: lyrics.lines
        spacing: lv.lineGap
        currentIndex: lyrics.synced ? lyrics.current : -1
        highlightRangeMode: lyrics.synced ? ListView.ApplyRange : ListView.NoHighlightRange
        preferredHighlightBegin: height * 0.34
        // room for the sung line, and the interlude dots under it in a break
        preferredHighlightEnd: height * 0.34 + 84 + (currentItem ? currentItem.breakSpace : 0)
        highlightMoveDuration: motion.moveDuration
        highlightMoveVelocity: -1
        boundsBehavior: Flickable.StopAtBounds
        onHeightChanged: if (lv.followHeight) lv.settle()
        // new lyrics before their first line: from the top, with the intro dots above the first line
        onModelChanged: if (lyrics.current < 0) Qt.callLater(list.positionViewAtBeginning)
        // before the first line: the dots of the intro, just above it
        header: Item {
            width: list.width
            height: list.height * 0.26
            InterludeDots {
                x: 10
                width: parent.width - 54
                anchors.bottom: parent.bottom
                anchors.bottomMargin: lv.lineGap / 2
                start: lyrics.synced && lyrics.current < 0 && lyrics.lines.length > 0 ? 0 : -1
                end: lyrics.lines.length > 0 ? lyrics.lines[0].t : -1
                position: start >= 0 ? lyrics.position : 0
                dotSize: lv.dotSize
                alignment: Theme.lyricsCentered ? Qt.AlignHCenter : Qt.AlignLeft
            }
        }
        footer: Item { width: 1; height: list.height * 0.48 }
        ScrollBar.vertical: NScrollBar {}

        delegate: Item {
            id: row
            objectName: "lyricRow"
            readonly property int index: model.index
            readonly property bool isCurrent: lyrics.synced && index === lyrics.current
            readonly property bool past: lyrics.synced && index < lyrics.current
            // an instrumental break after the sung line: it rests, and the dots show under it
            readonly property bool inBreak: breakDots.resting
            readonly property real subSpace: subLabel.visible ? subLabel.implicitHeight + 6 : 0
            property real breakSpace: inBreak ? breakDots.implicitHeight + 10 : 0
            Behavior on breakSpace { NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
            width: list.width - 20
            height: lineLabel.implicitHeight + subSpace + breakSpace + lv.lineGap + 2

            // spring: start where it was when the list jumped on, then spring after it, the rows
            // further down a little later
            property real lag: 0
            transform: Translate { y: row.lag }
            Connections {
                target: motion
                function onJumped(delta) {
                    row.lag += delta
                    springBack.restart()
                }
            }
            SequentialAnimation {
                id: springBack
                PauseAnimation { duration: Math.min(320, Math.max(0, row.index - lyrics.current) * 45) }
                NumberAnimation {
                    target: row; property: "lag"; to: 0
                    duration: 720; easing.type: Easing.OutBack; easing.overshoot: 1.4
                }
            }
            // depth: the further from the sung line, the more blurred
            readonly property real depthBlur: lv.depth && lyrics.synced && lyrics.current >= 0
                                              ? Math.min(0.36, Math.abs(row.index - lyrics.current) * 0.12) : 0
            layer.enabled: depthBlur > 0 && lv.canBlur
            layer.effect: MultiEffect {
                blurEnabled: true
                blur: row.depthBlur
                blurMax: 32
            }

            LyricLine {
                id: lineLabel
                x: 10
                transformOrigin: Theme.lyricsCentered ? Item.Center : Item.Left
                scale: row.isCurrent && !row.inBreak ? 1.04 : 1.0
                Behavior on scale { NumberAnimation { duration: 280; easing.type: Easing.OutCubic } }
                anchors.verticalCenter: parent.verticalCenter
                anchors.verticalCenterOffset: -(row.subSpace + row.breakSpace) / 2
                width: row.width - 34
                line: modelData
                nextT: index + 1 < lyrics.lines.length ? lyrics.lines[index + 1].t : -1
                synced: lyrics.synced
                current: row.isCurrent && !row.inBreak
                past: row.past || row.inBreak
                wordEffect: lv.wordEffect
                baseSize: lyrics.synced ? lv.textSize : Math.round(lv.textSize * 0.85)
                font.weight: Font.Bold
                activeColor: "#ffffff"
                restColor: !lyrics.synced ? Qt.rgba(1, 1, 1, 0.85) : Qt.rgba(1, 1, 1, 0.36)
                pastColor: Qt.rgba(1, 1, 1, 0.42)
                // words that move are drawn on their own: the line under them changes at once
                Behavior on color { enabled: !lineLabel.movesWords; ColorAnimation { duration: 280 } }
            }
            // its romanization or translation (Settings → Lyrics → Under each line)
            Label {
                id: subLabel
                x: 10
                anchors.top: lineLabel.bottom
                anchors.topMargin: 6
                width: row.width - 34
                visible: !!modelData.sub
                text: modelData.sub || ""
                wrapMode: Text.WordWrap
                horizontalAlignment: lineLabel.horizontalAlignment
                font.pixelSize: Math.round(lineLabel.font.pixelSize * 0.6)
                color: row.isCurrent ? Qt.rgba(1, 1, 1, 0.8) : Qt.rgba(1, 1, 1, 0.34)
                Behavior on color { ColorAnimation { duration: 280 } }
            }
            InterludeDots {
                id: breakDots
                x: 10
                width: row.width - 34
                anchors.top: subLabel.visible ? subLabel.bottom : lineLabel.bottom
                anchors.topMargin: 10
                start: row.isCurrent && modelData.end > 0 ? modelData.end : -1
                end: lineLabel.nextT
                position: start >= 0 ? lyrics.position : 0
                dotSize: lv.dotSize
                alignment: Theme.lyricsCentered ? Qt.AlignHCenter : Qt.AlignLeft
            }

            HoverHandler { cursorShape: lyrics.synced ? Qt.PointingHandCursor : Qt.ArrowCursor }
            TapHandler { onTapped: if (lyrics.synced) player.seek(modelData.t) }
        }
    }

    Column {
        anchors.centerIn: parent
        spacing: 12
        visible: lyrics.status !== "ready"
        BusyIndicator { anchors.horizontalCenter: parent.horizontalCenter; running: lyrics.status === "loading"; visible: running }
        Label {
            anchors.horizontalCenter: parent.horizontalCenter
            text: ({ "loading": I18n.t("Loading lyrics…"), "none": I18n.t("No lyrics found for this song"),
                     "error": I18n.t("Could not load lyrics"), "idle": I18n.t("Play a song to see its lyrics") })[lyrics.status] || ""
            color: Qt.rgba(1, 1, 1, 0.6)
            font.pixelSize: Math.round(lv.textSize * 0.7)
        }
        Label {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: lv.showSource && lyrics.status === "none" && lyrics.source !== "auto"
            text: I18n.t("Try another source below.")
            color: Qt.rgba(1, 1, 1, 0.45)
            font.pixelSize: 14
        }
    }

    // which source the lyrics come from, and a menu to pick another one
    LyricsSourceButton {
        id: sourceButton
        anchors.left: parent.left
        anchors.leftMargin: 10
        anchors.bottom: parent.bottom
        visible: lv.showSource && lyrics.status !== "idle"
        height: visible ? implicitHeight : 0
        tint: Qt.rgba(1, 1, 1, 0.55)
        hoverTint: "#ffffff"
        fontSize: 13
    }
    Row {
        visible: lv.showSource && lyrics.synced && lyrics.status === "ready"
        anchors.right: karaokeBtn.left
        anchors.rightMargin: 6
        anchors.verticalCenter: sourceButton.verticalCenter
        spacing: 2
        IconButton {
            iconName: "previous"
            size: 13; tint: Qt.rgba(1, 1, 1, 0.6)
            tip: I18n.t("Lyrics earlier (-0.5s)")
            onClicked: lyrics.adjustOffset(-500)
        }
        AbstractButton {
            implicitHeight: 24
            implicitWidth: Math.max(42, lvOffsetLbl.implicitWidth + 10)
            anchors.verticalCenter: parent.verticalCenter
            hoverEnabled: true
            onClicked: lyrics.resetOffset()
            ToolTip.visible: hovered
            ToolTip.text: I18n.t("Reset lyrics timing")
            background: Rectangle { radius: 12; color: parent.hovered ? Qt.rgba(1, 1, 1, 0.14) : "transparent" }
            contentItem: Label {
                id: lvOffsetLbl
                text: (lyrics.offset === 0 ? "0.0s" : (lyrics.offset > 0 ? "+" : "") + (lyrics.offset / 1000).toFixed(1) + "s")
                font.pixelSize: 11
                color: lyrics.offset === 0 ? Qt.rgba(1, 1, 1, 0.65) : "#ffffff"
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
        }
        IconButton {
            iconName: "next"
            size: 13; tint: Qt.rgba(1, 1, 1, 0.6)
            tip: I18n.t("Lyrics later (+0.5s)")
            onClicked: lyrics.adjustOffset(500)
        }
    }
    // karaoke mode: the singer's voice taken out, to sing along (senada/effects.py)
    IconButton {
        id: karaokeBtn
        readonly property bool on: typeof effects !== "undefined" && effects !== null && effects.karaoke
        anchors.right: lvShareBtn.left
        anchors.rightMargin: 4
        anchors.verticalCenter: sourceButton.verticalCenter
        visible: lv.showSource && lyrics.status === "ready" && typeof effects !== "undefined" && effects !== null
        iconName: "mic"; size: 16
        active: on
        tint: on ? "#ffffff" : Qt.rgba(1, 1, 1, 0.55)
        tip: on ? I18n.t("Bring the vocals back") : I18n.t("Karaoke: take the vocals out")
        onClicked: effects.toggleKaraoke()
    }
    IconButton {
        id: lvShareBtn
        anchors.right: parent.right
        anchors.rightMargin: 10
        anchors.verticalCenter: sourceButton.verticalCenter
        visible: lv.showSource && lyrics.status === "ready"
        iconName: "share"; size: 16; tint: Qt.rgba(1, 1, 1, 0.55)
        tip: I18n.t("Share lyrics as a picture")
        onClicked: Nav.shareLyrics(-1)
    }
}
