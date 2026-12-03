import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: page
    readonly property string pageKey: "home"
    readonly property var home: library.home
    readonly property var sections: home.sections || []
    property var expandedShelves: Object.create(null)
    property var carouselOffsets: Object.create(null)
    readonly property bool wide: width > 1000
    readonly property bool compactGlass: Theme.liquid && width < 440
    readonly property var liked: (library.likedRevision, library.likedPreview)
    // what the "now playing" card offers: the current track, else the last one played
    readonly property bool live: !!player.state.hasTrack
    readonly property var resume: live ? player.state : (library.recent.length > 0 ? library.recent[0] : null)
    // today's Daily Mixes; none (no shelf) until there is enough listening history
    readonly property var mixes: typeof dailyMixes === "undefined" ? [] : dailyMixes.mixes
    readonly property bool mixesLoading: typeof dailyMixes !== "undefined" && dailyMixes.loading

    ListView {
        id: flick
        SmoothScroll { flickable: flick }
        anchors.fill: parent
        model: page.sections
        topMargin: 24
        bottomMargin: Theme.dockSpace + 24
        spacing: 28
        cacheBuffer: 240
        keyNavigationEnabled: false
        currentIndex: -1
        onCountChanged: currentIndex = -1
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: NScrollBar {}

        header: Column {
            x: 28
            width: flick.width - 56
            spacing: 28
            bottomPadding: page.sections.length > 0 ? spacing : 0

            // ---- title + stats --------------------------------------------------------
            Column {
                width: parent.width
                spacing: 12
                RowLayout {
                    width: parent.width
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 0
                        Label { Layout.fillWidth: true; text: I18n.t("Home"); font.pixelSize: 34; font.weight: Font.Black; font.letterSpacing: -0.6 }
                        Label {
                            Layout.fillWidth: true
                            text: Theme.greeting() + (library.me.name ? ", " + library.me.name.split(" ")[0] : "")
                            color: Theme.dim
                            font.pixelSize: 14
                        }
                    }
                    NButton { text: I18n.t("Reload"); iconName: "refresh"; onClicked: library.refreshAll() }
                }
                Flow {
                    width: parent.width
                    spacing: 8
                    Chip { iconName: "heart"; text: I18n.n("{n} liked song", "{n} liked songs", library.likedCount); onClicked: Nav.go("liked") }
                    Chip { iconName: "list"; text: I18n.n("{n} playlist", "{n} playlists", library.ownPlaylists.length); onClicked: Nav.go("library") }
                    Chip {
                        iconName: "album"
                        text: I18n.t("{n} saved", { n: library.playlists.length - library.ownPlaylists.length })
                        onClicked: Nav.go("library")
                    }
                    Chip { iconName: "clock"; text: I18n.t("{n} recently played", { n: library.recent.length }); enabled: false }
                }
            }

            // ---- now playing / resume card --------------------------------------------
            Rectangle {
                width: parent.width
                height: 104
                radius: 16
                color: Theme.surface
                border.color: Theme.line

                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 16
                    spacing: 16

                    Cover {
                        Layout.preferredWidth: page.compactGlass ? 48 : 72
                        Layout.preferredHeight: page.compactGlass ? 48 : 72
                        radius: 8
                        source: page.resume ? (page.resume.image || page.resume.imageSmall || "") : ""
                        fallbackIcon: "music"
                        HoverHandler { cursorShape: page.live ? Qt.PointingHandCursor : Qt.ArrowCursor }
                        TapHandler { onTapped: if (page.live) Nav.immersive(true) }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        spacing: 2
                        Label {
                            Layout.fillWidth: true
                            elide: Text.ElideRight
                            text: page.resume ? (page.live ? I18n.t("Now playing") : I18n.t("Last played")) : I18n.t("Welcome to Senada")
                            color: Theme.dim
                            font.pixelSize: 12
                        }
                        Label {
                            Layout.fillWidth: true
                            text: page.resume ? page.resume.name : I18n.t("Music with no account and no ads")
                            font.pixelSize: 17
                            font.weight: Font.Bold
                            elide: Text.ElideRight
                        }
                        Label {
                            Layout.fillWidth: true
                            text: page.resume ? page.resume.artists + (page.resume.album ? " • " + page.resume.album : "")
                                              : I18n.t("Search songs, open albums or import a playlist from Spotify, Apple Music, Deezer and more.")
                            color: Theme.dim
                            font.pixelSize: 13
                            elide: Text.ElideRight
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            Layout.topMargin: 6
                            visible: page.live
                            spacing: 10
                            Label {
                                text: Theme.fmt(player.position)
                                color: Theme.faint
                                font.pixelSize: 11
                                font.features: { "tnum": 1 }
                            }
                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: 2
                                radius: 1
                                color: Theme.surface3
                                Rectangle {
                                    height: parent.height
                                    radius: 1
                                    color: Theme.primary
                                    width: player.state.durationMs > 0
                                           ? parent.width * Math.min(1, player.position / player.state.durationMs) : 0
                                }
                            }
                            Label {
                                text: Theme.fmt(player.state.durationMs)
                                color: Theme.faint
                                font.pixelSize: 11
                                font.features: { "tnum": 1 }
                            }
                        }
                    }
                    IconButton {
                        visible: !!page.resume
                        iconName: page.live && player.state.isPlaying === true ? "pause" : "play"
                        size: 20
                        outlined: true
                        implicitWidth: 46
                        tip: page.live ? I18n.t("Play/Pause") : I18n.t("Resume")
                        onClicked: page.live ? player.togglePlay() : player.playUris(library.recent.map(t => t.uri), 0)
                    }
                    NButton {
                        visible: !page.resume
                        text: page.compactGlass ? "" : I18n.t("Search songs")
                        Accessible.name: I18n.t("Search songs")
                        iconName: "search"
                        primary: true
                        onClicked: Nav.go("search")
                    }
                }
            }

            // ---- quick actions --------------------------------------------------------
            Column {
                width: parent.width
                spacing: 12
                Label { text: I18n.t("Quick actions"); font.pixelSize: 18; font.weight: Font.Bold }
                GridLayout {
                    width: parent.width
                    columns: page.wide ? 3 : 1
                    columnSpacing: 12
                    rowSpacing: 10
                    QuickAction {
                        iconName: "play"
                        title: I18n.t("Liked Songs")
                        subtitle: I18n.n("{n} song", "{n} songs", library.likedCount)
                        enabled: library.likedCount > 0
                        onClicked: player.playContext("senada:liked:", "")
                    }
                    QuickAction {
                        iconName: "shuffle"
                        title: I18n.t("Shuffle")
                        subtitle: I18n.t("Liked songs in random order")
                        enabled: library.likedCount > 0
                        onClicked: player.shufflePlay("senada:liked:")
                    }
                    QuickAction {
                        iconName: "download"
                        title: I18n.t("Import a playlist")
                        subtitle: I18n.t("From Spotify, Apple Music, Deezer and more")
                        onClicked: Nav.go("library")
                    }
                }
            }

            // ---- liked + recently played, side by side ----------------------------------
            GridLayout {
                width: parent.width
                visible: page.liked.length > 0 || library.recent.length > 0
                columns: page.wide ? 2 : 1
                columnSpacing: 24
                rowSpacing: 24
                TrackColumn {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    Layout.alignment: Qt.AlignTop
                    title: I18n.t("Liked")
                    showAllLink: true
                    tracks: page.liked
                    emptyText: I18n.t("Tap ♡ on any song to keep it here.")
                    onShowAll: Nav.go("liked")
                }
                TrackColumn {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    Layout.alignment: Qt.AlignTop
                    title: I18n.t("Recently played")
                    tracks: library.recent.slice(0, 6)
                    allTracks: library.recent
                    emptyText: I18n.t("Songs you play show up here.")
                }
            }

            // ---- Daily Mixes: made each day from what the user plays most (senada/dailymix.py) ----
            Column {
                id: mixShelf
                objectName: "dailyMixShelf"
                width: parent.width
                visible: page.mixes.length > 0 || page.mixesLoading
                spacing: 6
                Carousel {
                    width: parent.width
                    visible: page.mixes.length > 0
                    title: I18n.t("Your daily mixes")
                    subtitle: I18n.t("Made from what you play most, new every day")
                    items: page.mixes
                    cardDelegate: Component { MixCard { width: 188; item: modelData } }
                }
                RowLayout {
                    visible: page.mixes.length === 0
                    spacing: 12
                    BusyIndicator {
                        running: mixShelf.visible && page.mixes.length === 0
                        visible: running
                        implicitWidth: 28; implicitHeight: 28
                    }
                    Label {
                        text: I18n.t("Loading your daily mixes…")
                        color: Theme.dim
                        font.pixelSize: 14
                    }
                }
            }

            // ---- YouTube Music shelves -----------------------------------------------------
            Column {
                width: parent.width
                visible: page.sections.length === 0
                spacing: 12
                RowLayout {
                    spacing: 12
                    BusyIndicator {
                        running: !!page.home.loading
                        visible: running
                        implicitWidth: 28; implicitHeight: 28
                    }
                    Label {
                        text: page.home.loading ? I18n.t("Loading music from YouTube Music…") : (page.home.error || "")
                        color: page.home.loading ? Theme.dim : Theme.danger
                        font.pixelSize: 14
                        wrapMode: Text.WordWrap
                    }
                }
                NButton {
                    visible: !page.home.loading && !!page.home.error
                    text: I18n.t("Try again")
                    iconName: "refresh"
                    onClicked: library.refreshAll()
                }
            }
        }

        delegate: Column {
            id: shelf
            required property var modelData
            readonly property string key: modelData.title
            x: 28
            width: flick.width - 56
            spacing: 12

            TrackSection {
                width: parent.width
                wide: page.wide
                title: shelf.key
                tracks: shelf.modelData.tracks || []
                expanded: page.expandedShelves[shelf.key] || false
                onExpandedChanged: page.expandedShelves[shelf.key] = expanded
            }
            Carousel {
                width: parent.width
                title: (shelf.modelData.tracks || []).length > 0 ? "" : shelf.key
                items: shelf.modelData.cards || []
                Component.onCompleted: scrollOffset = page.carouselOffsets[shelf.key] || 0
                onScrollOffsetChanged: page.carouselOffsets[shelf.key] = scrollOffset
            }
        }
    }

    // outlined action tile: icon in a ring, title and a hint
    component QuickAction: AbstractButton {
        id: qa
        property string iconName
        property string title
        property string subtitle
        Layout.fillWidth: true
        implicitHeight: 62
        hoverEnabled: true
        focusPolicy: Qt.NoFocus
        opacity: enabled ? 1 : 0.45
        background: Rectangle {
            radius: 14
            color: qa.hovered ? Theme.hover : "transparent"
            border.color: qa.hovered ? Theme.lineStrong : Theme.line
            Behavior on color { ColorAnimation { duration: 120 } }
        }
        contentItem: RowLayout {
            spacing: 14
            Rectangle {
                Layout.leftMargin: 12
                implicitWidth: 36; implicitHeight: 36; radius: 18
                color: Theme.hover
                Icon { anchors.centerIn: parent; glyph: qa.iconName; size: 18; color: Theme.text }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 1
                Label { Layout.fillWidth: true; text: qa.title; font.pixelSize: 14; font.weight: Font.Bold; elide: Text.ElideRight }
                Label { Layout.fillWidth: true; text: qa.subtitle; color: Theme.dim; font.pixelSize: 12; elide: Text.ElideRight }
            }
        }
    }

    // a Daily Mix on the Home shelf: its cover collage, name and main artists; opens like a playlist
    component MixCard: Item {
        id: mc
        property var item: ({})
        readonly property real side: width - 24
        implicitHeight: mcCol.implicitHeight + 26

        HoverHandler { id: mcHover; cursorShape: Qt.PointingHandCursor }
        MouseArea { anchors.fill: parent; onClicked: Nav.go("dailymix", mc.item.id) }
        Accessible.role: Accessible.Button
        Accessible.name: (mc.item.name || "") + ", " + (mc.item.subtitle || "")

        Rectangle {
            anchors.fill: parent
            anchors.margins: 4
            radius: 16
            color: mcHover.hovered ? Theme.hover : "transparent"
            border.color: mcHover.hovered ? Theme.lineStrong : Theme.line
            Behavior on color { ColorAnimation { duration: 120 } }
        }

        Column {
            id: mcCol
            x: 12; y: 12
            width: mc.side
            spacing: 3

            Item {
                width: parent.width
                height: width
                DailyMixCover {
                    anchors.fill: parent
                    covers: mc.item.covers || []
                    fallback: mc.item.image || ""
                    number: mc.item.number || 1
                }
                AbstractButton {
                    id: mixPlay
                    visible: mcHover.hovered
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    anchors.margins: 8
                    implicitWidth: 40; implicitHeight: 40
                    hoverEnabled: true
                    focusPolicy: Qt.NoFocus
                    onClicked: player.playContext(mc.item.uri, "")
                    background: Rectangle {
                        radius: 20
                        color: mixPlay.hovered ? (Theme.accented ? Theme.primary : "#ffffff") : Qt.rgba(0, 0, 0, 0.7)
                        Behavior on color { ColorAnimation { duration: 100 } }
                    }
                    contentItem: Item {
                        Icon {
                            anchors.centerIn: parent
                            glyph: "play"
                            size: 20
                            color: mixPlay.hovered ? (Theme.accented ? Theme.primaryText : "#000000") : "#ffffff"
                        }
                    }
                    ToolTip.visible: hovered
                    ToolTip.text: I18n.t("Play")
                    ToolTip.delay: 500
                }
            }
            Item { width: 1; height: 8 }
            Label {
                width: parent.width
                text: mc.item.name || ""
                elide: Text.ElideRight
                font.pixelSize: 14
                font.weight: Font.Bold
            }
            Label {
                width: parent.width
                height: Math.ceil(fontMetrics.lineSpacing * 2)  // two lines, so the cards line up
                text: mc.item.subtitle || ""
                wrapMode: Text.WordWrap
                maximumLineCount: 2
                elide: Text.ElideRight
                color: Theme.dim
                font.pixelSize: 12
                FontMetrics { id: fontMetrics; font.pixelSize: 12 }
            }
        }
    }

    // a titled, numbered list of a few tracks with an "All →" link
    component TrackColumn: Column {
        id: tcol
        property string title
        property var tracks: []
        property var allTracks: tracks
        property string emptyText
        property bool showAllLink: false
        signal showAll()
        spacing: 6
        Item {
            width: parent.width
            height: 32
            Label {
                anchors.verticalCenter: parent.verticalCenter
                text: tcol.title
                font.pixelSize: 18
                font.weight: Font.Bold
            }
            LinkLabel {
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                visible: tcol.showAllLink && tcol.tracks.length > 0
                text: I18n.t("All →")
                font.weight: Font.Bold
                onClicked: tcol.showAll()
            }
        }
        Label {
            visible: tcol.tracks.length === 0
            width: parent.width
            text: tcol.emptyText
            color: Theme.faint
            font.pixelSize: 13
            wrapMode: Text.WordWrap
        }
        Repeater {
            model: tcol.tracks
            TrackRow {
                width: tcol.width
                track: modelData
                number: index + 1
                showAlbum: false
                onPlay: player.playUris(tcol.allTracks.map(x => x.uri), index)
            }
        }
    }
}
