import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// The dock of the Desktop full view (DeskPlayer.qml): a glass pill in the middle of the bottom
// with the Senada mark (back to the app), the controls, the song (its seek bar is over the dock),
// like, the lyrics and equalizer panels, the sleep timer and the volume. Above its right end sit
// search, the background (blurred cover or music video), the glowing frame on / off and
// closing the full view. Search takes a song's name or a link to a song, album or
// playlist (Spotify, Apple Music, Deezer, TIDAL, SoundCloud, YouTube).
Item {
    id: dock
    property color tint: "#ff8a3d"
    property bool orbit: false
    property real orbitCenterOffset: 0
    property string panel: "lyrics"
    property bool showPanel: true
    property string videoState: "off"   // the music video behind (DeskBackdrop.videoState)
    // where the round buttons over the pill start and their middle (the seek bar lines up with them)
    readonly property real toolsLeft: tools.x
    readonly property real toolsMiddle: tools.y + tools.height / 2
    signal closeRequested()
    signal panelRequested(string name)
    readonly property var s: player ? player.state : ({})
    implicitHeight: pill.height + tools.height + 12

    component DockButton: IconButton {
        Layout.alignment: Qt.AlignVCenter
        implicitWidth: 34
        implicitHeight: 34
        size: 17
        tint: Qt.rgba(1, 1, 1, 0.82)
    }
    component Transport: RowLayout {
        spacing: dock.orbit ? 8 : 4
        DockButton {
            iconName: "previous"
            outlined: dock.orbit
            tip: I18n.t("Previous (Ctrl+←)")
            onClicked: player.previous()
        }
        DockButton {
            iconName: dock.s.isPlaying ? "pause" : "play"
            size: dock.orbit ? 22 : 20
            implicitWidth: dock.orbit ? 44 : 34
            implicitHeight: implicitWidth
            outlined: dock.orbit
            tint: "#ffffff"
            tip: dock.s.isPlaying ? I18n.t("Pause") : I18n.t("Play")
            onClicked: player.togglePlay()
        }
        DockButton {
            iconName: "next"
            outlined: dock.orbit
            tip: I18n.t("Next (Ctrl+→)")
            onClicked: player.next()
        }
    }
    component LikeButton: DockButton {
        iconName: dock.s.liked ? "heart" : "heart-outline"
        size: 16
        tint: dock.s.liked ? Theme.like : Qt.rgba(1, 1, 1, 0.82)
        tip: dock.s.liked ? I18n.t("Remove from Liked Songs") : I18n.t("Save to Liked Songs")
        onClicked: player.toggleLike()
    }
    // a round button over the dock
    component RoundTool: Rectangle {
        id: rt
        property string glyph
        property bool lit: false
        property string tip
        property color tint
        signal clicked()
        width: 36
        height: 36
        radius: 18
        color: lit ? Qt.rgba(rt.tint.r, rt.tint.g, rt.tint.b, 0.35)
                   : (rtHover.hovered ? Qt.rgba(1, 1, 1, 0.18) : Qt.rgba(0.08, 0.08, 0.1, 0.55))
        border.width: 1
        border.color: lit ? Qt.rgba(rt.tint.r, rt.tint.g, rt.tint.b, 0.9) : Qt.rgba(1, 1, 1, 0.16)
        Behavior on color { ColorAnimation { duration: 140 } }
        Icon { anchors.centerIn: parent; glyph: rt.glyph; size: 16; color: "#ffffff" }
        HoverHandler { id: rtHover; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: rt.clicked() }
        ToolTip.visible: rtHover.hovered && rt.tip !== ""
        ToolTip.delay: 400
        ToolTip.text: rt.tip
    }

    // ---- above the right end: search, the glowing frame, close ----
    Row {
        id: tools
        anchors.right: pill.right
        anchors.rightMargin: dock.orbit ? -12 : 8
        anchors.bottom: pill.top
        anchors.bottomMargin: dock.orbit ? 2 : 12
        spacing: 10
        Rectangle {  // the search field opens to the left of the button
            id: searchBox
            width: searching ? Math.min(320, dock.width * 0.4) : 0
            height: 36
            radius: 18
            visible: width > 0
            color: Qt.rgba(0.08, 0.08, 0.1, 0.7)
            border.width: 1
            border.color: Qt.rgba(1, 1, 1, field.activeFocus ? 0.32 : 0.16)
            clip: true
            property bool searching: false
            Behavior on width { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
            TextField {
                id: field
                objectName: "deskSearch"
                anchors.fill: parent
                anchors.leftMargin: 10
                anchors.rightMargin: 10
                placeholderText: I18n.t("Search, or paste a link")
                placeholderTextColor: Qt.rgba(1, 1, 1, 0.45)
                color: "#ffffff"
                selectionColor: dock.tint
                font.pixelSize: 13
                background: null
                verticalAlignment: TextInput.AlignVCenter
                onTextEdited: searchTimer.restart()
                onAccepted: { searchTimer.stop(); results.run(text) }
                // keep Escape here (it would close the full view) while there is something to clear
                Keys.onShortcutOverride: (e) => {
                    if (e.key === Qt.Key_Escape && (results.visible || field.text !== "" || searchBox.searching))
                        e.accepted = true
                }
                Keys.onEscapePressed: {
                    if (results.visible) results.close()
                    else if (field.text !== "") field.text = ""
                    else { searchBox.searching = false; field.focus = false }
                }
                Keys.onDownPressed: if (results.visible && resultList.count > 0) resultList.forceActiveFocus()
            }
            Timer {
                id: searchTimer
                interval: 450
                onTriggered: results.run(field.text)
            }
        }
        RoundTool {
            tint: dock.tint
            objectName: "deskSearchButton"
            glyph: "search"
            lit: searchBox.searching
            tip: I18n.t("Search")
            onClicked: {
                searchBox.searching = !searchBox.searching
                if (searchBox.searching) field.forceActiveFocus()
                else { results.close(); field.focus = false }
            }
        }
        RoundTool {
            tint: dock.tint
            objectName: "deskVideoButton"
            readonly property bool video: session ? session.deskBackground === "video" : false
            glyph: "video"
            lit: video
            opacity: video && dock.videoState === "none" ? 0.6 : 1
            tip: !video ? I18n.t("Background: blurred cover (click for the music video)")
               : dock.videoState === "none" ? I18n.t("This song has no music video: the cover is shown")
               : dock.videoState === "loading" ? I18n.t("Loading the music video…")
               : I18n.t("Background: music video (click for the blurred cover)")
            onClicked: if (session) session.deskBackground = video ? "cover" : "video"
        }
        RoundTool {
            tint: dock.tint
            objectName: "deskGlowButton"
            glyph: "presence"
            lit: session ? session.deskGlow : false
            tip: I18n.t("Glowing frame")
            onClicked: if (session) session.deskGlow = !session.deskGlow
        }
        RoundTool {
            tint: dock.tint
            glyph: "expand-more"
            tip: I18n.t("Close full view")
            onClicked: dock.closeRequested()
        }
    }

    // ---- the pill ----
    Rectangle {
        id: pill
        objectName: "deskDock"
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.horizontalCenterOffset: dock.orbit ? dock.orbitCenterOffset : 0
        anchors.bottom: parent.bottom
        width: Math.min(parent.width, dock.orbit ? 590 : 780)
        height: 56
        radius: 28
        color: dock.orbit ? "transparent" : Qt.rgba(0.07, 0.07, 0.09, 0.62)
        border.width: dock.orbit ? 0 : 1
        border.color: Qt.rgba(1, 1, 1, 0.16)

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 12
            anchors.rightMargin: 14
            spacing: 4

            // the Senada mark: back to the app
            Rectangle {
                Layout.alignment: Qt.AlignVCenter
                implicitWidth: 30
                implicitHeight: 30
                radius: 15
                color: dock.tint
                LogoMark { anchors.centerIn: parent; size: 16; colors: ["#ffffff"] }
                HoverHandler { id: logoHover; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: dock.closeRequested() }
                ToolTip.visible: logoHover.hovered
                ToolTip.delay: 400
                ToolTip.text: I18n.t("Close full view")
            }
            Item { implicitWidth: 6 }
            Transport { visible: !dock.orbit }
            DockButton {
                iconName: dock.s.repeat === "track" ? "repeat-one" : "repeat"
                size: 15
                active: dock.s.repeat !== undefined && dock.s.repeat !== "off"
                tip: I18n.t("Repeat")
                onClicked: player.cycleRepeat()
            }
            Item { implicitWidth: 8 }
            LikeButton { visible: dock.orbit && !!dock.s.hasTrack }
            Item { visible: dock.orbit; Layout.fillWidth: true }

            // the song
            Item {
                visible: !dock.orbit
                Layout.fillWidth: true
                Layout.fillHeight: true
                Cover {
                    id: songCover
                    anchors.verticalCenter: parent.verticalCenter
                    width: 36
                    height: 36
                    radius: 7
                    source: dock.s.imageSmall || dock.s.image || ""
                }
                Column {
                    anchors.left: songCover.right
                    anchors.leftMargin: 10
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    Label {
                        width: parent.width
                        text: dock.s.hasTrack ? (dock.s.name || "") : I18n.t("Nothing is playing")
                        color: "#ffffff"
                        font.pixelSize: 13
                        font.weight: Font.Bold
                        elide: Text.ElideRight
                    }
                    Label {
                        width: parent.width
                        text: [dock.s.artists, dock.s.album].filter(x => !!x).join(" — ")
                        color: Qt.rgba(1, 1, 1, 0.62)
                        font.pixelSize: 11
                        elide: Text.ElideRight
                    }
                }
            }

            Item { implicitWidth: 6 }
            LikeButton { visible: !dock.orbit && !!dock.s.hasTrack }
            DockButton {
                iconName: "lyrics"
                active: dock.showPanel && dock.panel === "lyrics"
                tip: I18n.t("Lyrics")
                onClicked: dock.panelRequested("lyrics")
            }
            DockButton {
                iconName: "equalizer"
                active: dock.showPanel && dock.panel === "equalizer"
                tip: I18n.t("Equalizer")
                onClicked: dock.panelRequested("equalizer")
            }
            SleepTimerButton {
                Layout.alignment: Qt.AlignVCenter
                implicitWidth: 34
                implicitHeight: 34
                size: 16
                tint: Qt.rgba(1, 1, 1, 0.82)
            }
            ImmersiveVolume {
                visible: !dock.orbit
                // its bar fills what it is given: a fixed width, so the song keeps the room
                Layout.alignment: Qt.AlignVCenter
                Layout.fillWidth: false
                Layout.preferredWidth: 96
                Layout.maximumWidth: 96
                spacing: 8
            }
        }
        Transport {
            visible: dock.orbit
            anchors.centerIn: parent
        }
    }

    // ---- search results, over the search field ----
    Popup {
        id: results
        objectName: "deskResults"
        parent: searchBox
        x: searchBox.width - width
        y: -height - 10
        width: Math.min(420, dock.width - 40)
        height: Math.min(380, body.implicitHeight + 16)
        padding: 8
        closePolicy: Popup.CloseOnPressOutside
        property string query: ""
        property bool searching: false
        property string error: ""
        property var tracks: []

        function run(text) {
            const q = (text || "").trim()
            if (!q) { close(); return }
            query = q
            searching = true
            error = ""
            tracks = []
            open()
            library.search(q)
        }
        function play(index) {
            player.playUris(tracks.map(t => t.uri), index)
            close()
        }

        Connections {
            target: library
            function onSearchFinished(query, data) {
                if (query !== results.query) return
                results.searching = false
                results.error = data.error || ""
                results.tracks = (data.localTracks || []).concat(data.tracks || []).slice(0, 8)
            }
        }

        background: Rectangle {
            radius: 18
            color: Qt.rgba(0.07, 0.07, 0.09, 0.94)
            border.width: 1
            border.color: Qt.rgba(1, 1, 1, 0.16)
        }
        contentItem: ColumnLayout {
            id: body
            spacing: 0
            Label {
                visible: results.searching || results.error !== "" || results.tracks.length === 0
                Layout.fillWidth: true
                Layout.margins: 10
                text: results.searching ? I18n.t("Searching…")
                      : results.error !== "" ? results.error
                      : I18n.t("No results.")
                color: Qt.rgba(1, 1, 1, 0.65)
                font.pixelSize: 13
                wrapMode: Text.WordWrap
            }
            ListView {
                id: resultList
                Layout.fillWidth: true
                Layout.fillHeight: true
                implicitHeight: contentHeight
                visible: results.tracks.length > 0
                clip: true
                model: results.tracks
                keyNavigationEnabled: true
                boundsBehavior: Flickable.StopAtBounds
                Keys.onReturnPressed: results.play(currentIndex)
                Keys.onEnterPressed: results.play(currentIndex)
                Keys.onShortcutOverride: (e) => { if (e.key === Qt.Key_Escape) e.accepted = true }
                Keys.onEscapePressed: { results.close(); field.forceActiveFocus() }
                delegate: Rectangle {
                    id: hit
                    required property var modelData
                    required property int index
                    width: resultList.width
                    height: 52
                    radius: 10
                    color: hitHover.hovered || (resultList.activeFocus && resultList.currentIndex === index)
                           ? Qt.rgba(1, 1, 1, 0.1) : "transparent"
                    Cover {
                        id: hitCover
                        x: 6
                        anchors.verticalCenter: parent.verticalCenter
                        width: 40
                        height: 40
                        radius: 8
                        simple: true
                        keep: false
                        source: hit.modelData.imageSmall || hit.modelData.image || ""
                    }
                    Column {
                        anchors.left: hitCover.right
                        anchors.leftMargin: 10
                        anchors.right: hitTime.left
                        anchors.rightMargin: 8
                        anchors.verticalCenter: parent.verticalCenter
                        Label {
                            width: parent.width
                            text: hit.modelData.name || ""
                            color: "#ffffff"
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                            elide: Text.ElideRight
                        }
                        Label {
                            width: parent.width
                            text: hit.modelData.artists || ""
                            color: Qt.rgba(1, 1, 1, 0.55)
                            font.pixelSize: 11
                            elide: Text.ElideRight
                        }
                    }
                    Label {
                        id: hitTime
                        anchors.right: parent.right
                        anchors.rightMargin: 8
                        anchors.verticalCenter: parent.verticalCenter
                        text: hit.modelData.durationMs ? Theme.fmt(hit.modelData.durationMs) : ""
                        color: Qt.rgba(1, 1, 1, 0.5)
                        font.pixelSize: 11
                        font.features: { "tnum": 1 }
                    }
                    HoverHandler { id: hitHover; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: results.play(hit.index) }
                }
            }
        }
    }
}
