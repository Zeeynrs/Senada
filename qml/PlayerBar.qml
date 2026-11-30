import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Effects

// Bottom player: now playing on the left, transport with the seek bar under it in the
// middle, and lyrics / queue panel toggles, devices, volume and full screen on the right.
Rectangle {
    id: bar
    objectName: "playerBar"
    property string panel: ""            // which right panel is open
    property bool floating: false        // a rounded card above the bottom edge (AppShell draws its shadow)
    signal openImmersive()
    signal openMiniPlayer()
    signal showPanel(string name)        // toggles "lyrics" / "queue"
    readonly property var s: player.state
    readonly property bool hasTrack: !!s.hasTrack
    readonly property bool roomy: width > 1000
    readonly property int volume: s.volume !== undefined && s.volume >= 0 ? s.volume : 0
    property int lastVolume: 50

    implicitHeight: Theme.playerBarHeight
    color: Theme.liquid ? "transparent" : floating ? (Theme.glass ? Theme.sidebar : Theme.surface2) : Theme.sidebar
    radius: floating ? 24 : 0
    border.width: floating && !Theme.liquid ? 1 : 0
    border.color: floating ? (Theme.dark ? Qt.rgba(1, 1, 1, 0.1) : Qt.rgba(0, 0, 0, 0.08)) : Theme.line

    // ---- floating: the cover, blurred into the card, under a veil lit with the song's colour --
    Loader {
        anchors.fill: parent
        active: Theme.liquid
        sourceComponent: GlassSurface {
            radius: bar.radius
            // Software rendering cannot isolate the backdrop from the scrolling
            // page underneath this floating bar; a denser fill keeps it readable.
            materialColor: bar.GraphicsInfo.api === GraphicsInfo.Software
                ? Theme.alpha(Theme.glassTint, 0.94) : Theme.glassFill
        }
    }
    readonly property string art: floating && hasTrack && !Theme.liquid ? (s.image || s.imageSmall || "") : ""
    Item {
        id: glassArt
        visible: false
        anchors.fill: parent
        Image {
            anchors.fill: parent
            source: bar.art
            fillMode: Image.PreserveAspectCrop
            sourceSize: Qt.size(256, 256)
            asynchronous: true
        }
    }
    Rectangle {
        id: glassShape
        visible: false
        layer.enabled: true
        anchors.fill: parent
        radius: bar.radius
        color: "black"
    }
    MultiEffect {
        anchors.fill: parent
        visible: bar.art !== ""
        source: glassArt
        autoPaddingEnabled: false   // the blur stays inside the card, so the mask lines up with it
        blurEnabled: true
        blur: 1.0
        blurMax: 64
        saturation: 0.65
        brightness: Theme.dark ? -0.1 : 0.12
        maskEnabled: true
        maskSource: glassShape
        maskThresholdMin: 0.5
        maskSpreadAtMin: 1.0
    }
    // the veil: the song's colour from the left, then the bar's own colour to keep text readable.
    // Without a colourful cover (nothing playing, a grey cover) it is one even colour: the
    // neutral accent would draw a grey patch on the left.
    readonly property bool tinted: hasTrack && Theme.songHasColor
    readonly property color veilMid: Theme.dark ? Qt.rgba(0.08, 0.08, 0.08, 0.74) : Qt.rgba(1, 1, 1, 0.8)
    readonly property color veilEnd: Theme.dark ? Qt.rgba(0.08, 0.08, 0.08, 0.84) : Qt.rgba(1, 1, 1, 0.88)
    Rectangle {
        anchors.fill: parent
        visible: bar.floating && !Theme.liquid
        radius: bar.radius
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop {
                position: 0
                color: !bar.tinted ? bar.veilEnd
                     : Theme.dark ? Theme.alpha(Theme.mix(Theme.accent, Qt.rgba(0, 0, 0, 1), 0.35), 0.62)
                     : Theme.alpha(Theme.mix(Theme.accent, Qt.rgba(1, 1, 1, 1), 0.6), 0.7)
            }
            GradientStop { position: 0.38; color: bar.tinted ? bar.veilMid : bar.veilEnd }
            GradientStop { position: 1; color: bar.veilEnd }
        }
    }
    Rectangle {  // light from above, so the card reads as raised glass
        anchors.fill: parent
        visible: bar.floating && !Theme.liquid
        radius: bar.radius
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.rgba(1, 1, 1, Theme.dark ? 0.07 : 0.35) }
            GradientStop { position: 0.45; color: Qt.rgba(1, 1, 1, 0) }
        }
    }

    Rectangle { visible: !bar.floating; width: parent.width; height: 1; color: Theme.line }
    Rectangle {  // liquid-glass sheen along the top
        x: bar.radius
        y: 1
        width: parent.width - 2 * bar.radius
        height: 1
        color: Theme.sheen
        visible: !Theme.liquid
    }

    // ---- now playing ------------------------------------------------------------------
    RowLayout {
        id: nowPlaying
        anchors.left: parent.left
        anchors.leftMargin: 14
        anchors.verticalCenter: parent.verticalCenter
        width: Math.min(bar.width * 0.28, 320)
        spacing: 12

        Item {
            Layout.preferredWidth: 52
            Layout.preferredHeight: 52
            Cover {
                anchors.fill: parent
                radius: bar.floating ? 12 : 6
                source: bar.s.imageSmall || bar.s.image || ""
                fallbackIcon: "music"
            }
            Rectangle {
                anchors.fill: parent
                radius: bar.floating ? 12 : 6
                color: Qt.rgba(0, 0, 0, 0.45)
                visible: coverHover.hovered && bar.hasTrack
                Icon { anchors.centerIn: parent; glyph: "expand"; size: 18; color: "#ffffff" }
            }
            HoverHandler { id: coverHover; cursorShape: bar.hasTrack ? Qt.PointingHandCursor : Qt.ArrowCursor }
            TapHandler { onTapped: if (bar.hasTrack) bar.openImmersive() }
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 60
            spacing: 2
            Item {
                id: titleRow
                Layout.fillWidth: true
                implicitHeight: trackDownload.visible ? trackDownload.implicitHeight : 26
                Label {
                    id: titleLabel
                    width: Math.max(0, Math.min(implicitWidth,
                        titleRow.width - (trackDownload.visible ? 34 + trackDownload.implicitWidth : 0)))
                    anchors.verticalCenter: parent.verticalCenter
                    text: bar.hasTrack ? bar.s.name : I18n.t("Nothing playing yet")
                    elide: Text.ElideRight
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                    HoverHandler { cursorShape: bar.s.albumId ? Qt.PointingHandCursor : Qt.ArrowCursor }
                    TapHandler { onTapped: if (bar.s.albumId) Nav.go("album", bar.s.albumId) }
                }
                IconButton {
                    x: titleLabel.width + 4
                    anchors.verticalCenter: parent.verticalCenter
                    visible: bar.hasTrack
                    implicitWidth: 26
                    iconName: bar.s.liked ? "heart" : "heart-outline"
                    size: 16
                    tint: bar.s.liked ? Theme.like : Theme.dim
                    tip: bar.s.liked ? I18n.t("Remove from Liked Songs") : I18n.t("Save to Liked Songs")
                    onClicked: player.toggleLike()
                }
                DownloadButton {
                    id: trackDownload
                    x: titleLabel.width + 30
                    anchors.verticalCenter: parent.verticalCenter
                    visible: bar.hasTrack
                    track: bar.s
                    tint: Theme.dim
                }
            }
            LinkLabel {
                Layout.fillWidth: true
                font.pixelSize: 12
                text: bar.hasTrack ? bar.s.artists : I18n.t("Pick a song to start")
                onClicked: Nav.goArtist(bar.s)
            }
        }
    }

    // ---- transport + seek ------------------------------------------------------------
    ColumnLayout {
        objectName: "playerTransport"
        anchors.horizontalCenter: parent.horizontalCenter
        // Give the right-hand tools breathing room at the minimum window size.
        // Keep the usual centered transport whenever it fits between the sides.
        anchors.horizontalCenterOffset: Math.min(0, tools.x - 16 - (bar.width + width) / 2)
        anchors.verticalCenter: parent.verticalCenter
        width: Math.min(bar.width * 0.38, 520,
                        Math.max(230, tools.x - nowPlaying.x - nowPlaying.width - 32))
        spacing: 2

        Row {
            Layout.alignment: Qt.AlignHCenter
            spacing: 10
            IconButton {
                anchors.verticalCenter: parent.verticalCenter
                iconName: "shuffle"; size: 18; tint: Theme.dim
                active: !!bar.s.shuffle
                tip: I18n.t("Shuffle")
                onClicked: player.toggleShuffle()
            }
            IconButton {
                anchors.verticalCenter: parent.verticalCenter
                iconName: "previous"; size: 22
                tip: I18n.t("Previous (Ctrl+←)")
                onClicked: player.previous()
            }
            IconButton {
                anchors.verticalCenter: parent.verticalCenter
                iconName: bar.hasTrack && bar.s.isPlaying === true ? "pause" : "play"
                size: 22
                filled: true
                enabled: bar.hasTrack || player.queue.length > 0
                tip: I18n.t("Play/Pause (Space)")
                onClicked: player.togglePlay()
            }
            IconButton {
                anchors.verticalCenter: parent.verticalCenter
                iconName: "next"; size: 22
                tip: I18n.t("Next (Ctrl+→)")
                onClicked: player.next()
            }
            IconButton {
                anchors.verticalCenter: parent.verticalCenter
                iconName: bar.s.repeat === "track" ? "repeat-one" : "repeat"
                size: 18; tint: Theme.dim
                active: bar.s.repeat !== undefined && bar.s.repeat !== "off"
                tip: I18n.t("Repeat")
                onClicked: player.cycleRepeat()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            Label {
                Layout.preferredWidth: 40
                horizontalAlignment: Text.AlignRight
                text: Theme.fmt(seek.pressed ? seek.value : player.position)
                color: Theme.dim
                font.pixelSize: 11
                font.features: { "tnum": 1 }
            }
            Slider {
                id: seek
                Layout.fillWidth: true
                implicitHeight: 18
                padding: 0
                from: 0
                to: Math.max(1, bar.s.durationMs || 0)
                enabled: bar.hasTrack
                hoverEnabled: true
                focusPolicy: Qt.NoFocus
                Binding on value {
                    value: player.position
                    when: !seek.pressed
                    restoreMode: Binding.RestoreNone
                }
                onPressedChanged: if (!pressed) player.seek(value)

                // "line" keeps the bar's own look (knob always shown); the other seek bar
                // styles from Settings → Appearance are drawn by SeekTrack
                readonly property bool plain: session.seekStyle === "line"
                background: Item {
                    x: seek.leftPadding
                    y: seek.topPadding
                    width: seek.availableWidth
                    height: seek.availableHeight
                    PartMarks {  // the song's favorite parts, under the plain line
                        visible: seek.plain
                        anchors.fill: parent
                        parts: player.favoriteParts
                        span: bar.s.durationMs || 0
                        current: player.partIndex
                        color: Theme.accented ? Theme.primary : Theme.songHasColor ? Theme.accent : Theme.text
                        bandHeight: seek.hovered || seek.pressed ? 12 : 10
                    }
                    Rectangle {
                        visible: seek.plain
                        y: (parent.height - height) / 2
                        width: parent.width
                        height: 4
                        radius: 2
                        color: Theme.surface3
                        Rectangle {
                            width: seek.visualPosition * parent.width
                            height: parent.height
                            radius: 2
                            color: Theme.primary
                        }
                    }
                    SeekTrack {
                        visible: !seek.plain
                        anchors.fill: parent
                        trackStyle: session.seekStyle
                        progress: seek.visualPosition
                        fill: Theme.primary
                        rest: Theme.surface3
                        knob: Theme.primary
                        engaged: seek.hovered || seek.pressed
                        playing: !!bar.s.isPlaying
                        seed: bar.s.uri || ""
                        parts: player.favoriteParts
                        span: bar.s.durationMs || 0
                        currentPart: player.partIndex
                    }
                }
                handle: Rectangle {
                    x: seek.leftPadding + seek.visualPosition * (seek.availableWidth - width)
                    y: seek.topPadding + seek.availableHeight / 2 - height / 2
                    width: 13; height: 13; radius: 6.5
                    color: Theme.primary
                    visible: bar.hasTrack && seek.plain
                    scale: seek.hovered || seek.pressed ? 1 : 0.85
                    Behavior on scale { NumberAnimation { duration: 100 } }
                }
                // time under the pointer
                Rectangle {
                    visible: seekHover.hovered && bar.hasTrack
                    readonly property real f: Math.max(0, Math.min(1, seekHover.point.position.x / seek.width))
                    x: Math.max(0, Math.min(seek.width - width, f * seek.width - width / 2))
                    y: -height - 6
                    width: hoverTime.implicitWidth + 14
                    height: 22
                    radius: 6
                    color: Theme.surface2
                    border.color: Theme.line
                    readonly property real ms: f * (bar.s.durationMs || 0)
                    readonly property bool inPart: (player.favoriteParts || []).some(p => p.startMs <= ms && ms < p.endMs)
                    Label {
                        id: hoverTime
                        anchors.centerIn: parent
                        text: Theme.fmt(parent.ms) + (parent.inPart ? "  ·  " + I18n.t("Favorite part") : "")
                        font.pixelSize: 11
                        font.features: { "tnum": 1 }
                    }
                }
                HoverHandler { id: seekHover }
            }
            Label {
                Layout.preferredWidth: 40
                text: Theme.fmt(bar.s.durationMs)
                color: Theme.dim
                font.pixelSize: 11
                font.features: { "tnum": 1 }
            }
        }
    }

    // ---- frequent controls, with secondary actions in More --------------------------------
    Row {
        id: tools
        objectName: "playerTools"
        anchors.right: parent.right
        anchors.rightMargin: 14
        anchors.verticalCenter: parent.verticalCenter
        spacing: 8

        // favorite parts mode is on: a small mark that turns it off
        IconButton {
            anchors.verticalCenter: parent.verticalCenter
            visible: player.partMode === "medley"
            iconName: "part"; size: 18; tint: Theme.dim
            active: true
            tip: I18n.t("Playing only the favorite parts. Click to play whole songs.")
            onClicked: player.stopFavoriteParts()
        }
        Row {
            anchors.verticalCenter: parent.verticalCenter
            spacing: 4
            IconButton {
                iconName: "lyrics"; size: 18; tint: Theme.dim
                active: bar.panel === "lyrics"
                tip: I18n.t("Lyrics")
                onClicked: bar.showPanel("lyrics")
            }
            IconButton {
                iconName: "queue"; size: 18; tint: Theme.dim
                active: bar.panel === "queue"
                tip: I18n.t("Queue")
                onClicked: bar.showPanel("queue")
            }
        }
        Rectangle {
            anchors.verticalCenter: parent.verticalCenter
            width: 1; height: 20
            color: Theme.line
        }
        Row {
            anchors.verticalCenter: parent.verticalCenter
            spacing: 4
            IconButton {
                anchors.verticalCenter: parent.verticalCenter
                iconName: bar.volume === 0 ? "volume-off" : "volume"
                size: 18; tint: Theme.dim
                tip: bar.volume === 0 ? I18n.t("Unmute") : I18n.t("Mute")
                onClicked: {
                    if (bar.volume > 0) { bar.lastVolume = bar.volume; player.setVolume(0) }
                    else player.setVolume(bar.lastVolume || 50)
                }
            }
            NSlider {
                objectName: "playerVolume"
                anchors.verticalCenter: parent.verticalCenter
                width: bar.roomy ? 110 : 76
                from: 0; to: 100
                value: bar.volume
                onMoved: player.setVolume(Math.round(value))
                WheelHandler {
                    onWheel: (event) => player.setVolume(Math.max(0, Math.min(100, bar.volume + (event.angleDelta.y > 0 ? 2 : -2))))
                }
                ToolTip.visible: hovered
                ToolTip.text: "Volume " + bar.volume + "%"
                ToolTip.delay: 300
            }
        }
        IconButton {
            id: moreButton
            anchors.verticalCenter: parent.verticalCenter
            iconName: "more"; size: 18; tint: Theme.dim
            active: sleepControl.running
            focusPolicy: Qt.TabFocus
            Accessible.name: I18n.t("More controls")
            tip: I18n.t("More controls") + (sleepControl.running ? "\n" + sleepControl.tip : "")
            onClicked: moreMenu.opened ? moreMenu.close()
                : moreMenu.popup(moreButton, moreButton.width - moreMenu.implicitWidth, -moreMenu.implicitHeight - 12)

            NMenu {
                id: moreMenu
                objectName: "playerMoreMenu"
                implicitWidth: 250
                component ToolMenuItem: MenuItem {
                    id: toolItem
                    property string glyph
                    implicitHeight: 40
                    leftPadding: 12
                    rightPadding: 12
                    topPadding: 8
                    bottomPadding: 8

                    contentItem: RowLayout {
                        spacing: 12
                        Item {
                            Layout.preferredWidth: 20
                            Layout.preferredHeight: 20
                            Icon {
                                anchors.centerIn: parent
                                glyph: toolItem.glyph
                                size: 18
                                color: !toolItem.enabled ? Theme.faint : toolItem.highlighted ? Theme.text : Theme.dim
                            }
                        }
                        Label {
                            Layout.fillWidth: true
                            text: toolItem.text.replace(/&&/g, "&")
                            textFormat: Text.PlainText
                            font.pixelSize: 13
                            color: toolItem.enabled ? Theme.text : Theme.faint
                            verticalAlignment: Text.AlignVCenter
                            elide: Text.ElideRight
                        }
                    }
                    background: Rectangle {
                        radius: 8
                        color: toolItem.down ? Theme.pressed : toolItem.highlighted ? Theme.hover : "transparent"
                    }
                }
                ToolMenuItem {
                    glyph: "sleep"
                    text: sleepControl.tip
                    onTriggered: Qt.callLater(() => sleepControl.openMenu(moreButton))
                }
                ToolMenuItem {
                    glyph: "equalizer"
                    text: I18n.t("Equalizer & Audio Effects").replace(/&/g, "&&")
                    onTriggered: Qt.callLater(() => eqPopup.open())
                }
                ToolMenuItem {
                    glyph: "part"
                    text: I18n.t("Favorite parts")
                    enabled: bar.hasTrack
                    onTriggered: Qt.callLater(() => partsPopup.open())
                }
                ToolMenuItem {
                    glyph: "devices"
                    text: I18n.t("Devices")
                    onTriggered: Qt.callLater(() => devices.open())
                }
                ToolMenuItem {
                    glyph: "mini-player"
                    text: I18n.t("Mini player (Ctrl+M)")
                    enabled: bar.hasTrack
                    onTriggered: Qt.callLater(() => bar.openMiniPlayer())
                }
            }
            SleepTimerButton {
                id: sleepControl
                visible: false
            }
            AudioQuickPopup {
                id: eqPopup
                objectName: "playerAudioPopup"
                x: moreButton.width - width
                y: -height - 12
            }
            FavoritePartsPopup {
                id: partsPopup
                objectName: "playerPartsPopup"
                x: moreButton.width - width
                y: -height - 12
            }
            DevicesPopup {
                id: devices
                objectName: "playerDevicesPopup"
                maxPopupHeight: Math.max(200, bar.Window.window ? bar.Window.window.height - bar.height - 48 : 560)
                x: moreButton.width - width
                y: -height - 12
            }
        }
        IconButton {
            anchors.verticalCenter: parent.verticalCenter
            iconName: "expand"; size: 18; tint: Theme.dim
            enabled: bar.hasTrack
            tip: I18n.t("Full screen (Ctrl+L)")
            onClicked: bar.openImmersive()
        }
    }
}
