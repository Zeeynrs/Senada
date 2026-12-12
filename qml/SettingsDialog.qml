import QtQuick
import QtQuick.Dialogs as Dialogs
import QtQuick.Controls
import QtQuick.Effects
import QtQuick.Layouts

// Settings as a dialog over the app: sections (with search) on the left, the chosen
// section on the right. Opened with Nav.go("settings" [, section]) or Ctrl+,
Popup {
    id: dlg
    objectName: "settingsDialog"
    property string section: "appearance"
    property string query: ""

    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(1060, parent ? parent.width - 48 : 1060)
    height: Math.min(744, parent ? parent.height - 48 : 744)
    modal: true
    focus: true
    padding: 0
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside

    function openAt(key) {
        const target = key === "whatsnew" ? "updates" : key
        if (target && sections.some(s => s.key === target))
            section = target
        searchField.text = ""
        open()
    }

    readonly property int sidebarWidth: Math.max(236, Math.min(248, Math.round(width * 0.24)))
    readonly property int contentGutter: width < 940 ? 20 : 28
    readonly property color paneLeft: Theme.liquid ? Theme.glassFill
                                       : Theme.dark ? Theme.mix(Theme.sidebarSolid, Theme.bgSolid, 0.6) : Theme.sidebarSolid
    readonly property int followGap: 6   // above an option that belongs to the setting over it
    readonly property color cardColor: Theme.liquid ? Theme.surface : Theme.surface2

    // `words` are English labels inside the section, searched in both languages
    readonly property var sections: [
        { group: "Playback", key: "audio", icon: "speaker", title: "Audio",
          desc: "Audio engine and streaming quality.",
          words: ["Engine status", "Device name", "Audio quality", "MPV", "Audio engine & streaming (MPV)",
                  "Even out loudness", "Normalize", "Loudness", "Volume", "Skip silence", "Silence", "Crossfade", "Gapless",
                  "Autoplay", "Similar music"] },
        { group: "Playback", key: "lyrics", icon: "lyrics", title: "Lyrics",
          desc: "Where synced lyrics come from.",
          words: ["Lyrics source", "Automatic", "BetterLyrics", "LyricsPlus", "LRCLIB", "KuGou", "QQ Music", "YouTube Music", "NetEase", "Synced lyrics",
                  "Under each line", "Romanization", "Translation", "Translate with Google Translate", "Romaji",
                  "Appearance", "Size", "Font", "Alignment", "Sung line", "Karaoke", "Glow", "Serif",
                  "Word effect", "Wipe", "Rise", "Pop", "Line motion", "Slide", "Spring", "Depth blur", "Dots in breaks"] },
        { group: "Playback", key: "shortcuts", icon: "keyboard", title: "Shortcuts",
          desc: "Keyboard shortcuts that work anywhere in the app.",
          words: ["Keyboard shortcuts", "Play / pause", "Search", "Volume up / down", "Next / previous song", "Mini player"] },
        { group: "Interface", key: "appearance", icon: "palette", title: "Appearance",
          desc: "Language, theme, colors and glass.",
          words: ["Interface language", "Language", "Theme", "Color mode", "Dark", "Light", "Follow system",
                  "Accent color", "Accent strength", "Color", "Logo", "Follow the song",
                  "Glass effect", "Glass thickness", "Liquid Glass", "Transparent", "Album cover"] },
        { group: "Interface", key: "player", icon: "play", title: "Player",
          desc: "The full view, the seek bar and the player bar.",
          words: ["Full view style", "Full view", "Visualizer", "Vinyl record", "Turntable", "Poster", "Magazine",
                  "Orbit", "Circular", "Albums", "Desktop", "Clock", "Wallpaper", "Desktop background", "Music video",
                  "Seek bar", "Progress bar", "Wave", "Waveform", "Dots", "Player bar", "Docked", "Floating"] },
        { group: "Interface", key: "miniplayer", icon: "mini-player", title: "Mini player & tray",
          desc: "The small player while Senada is minimized, and the icon next to the clock.",
          words: ["Mini player", "Dynamic island", "Minimize", "Mini player style", "Classic", "Sound wave",
                  "Vinyl notch", "Tuck into the top edge", "Notch",
                  "System tray", "Tray", "Icon in the system tray", "Keep playing when closed"] },
        { group: "Integrations", key: "discord", icon: "presence", title: "Discord",
          desc: "Show what you are listening to on your Discord profile.",
          words: ["Rich Presence", "Discord", "Listening to", "Show the song on Discord", "While paused", "Status"] },
        { group: "Integrations", key: "scrobble", icon: "stats", title: "Scrobbling",
          desc: "Add the songs you play to your Last.fm or Libre.fm profile.",
          words: ["Scrobbling", "Scrobble", "Last.fm", "Libre.fm", "Connect", "Disconnect"] },
        { group: "Integrations", key: "remote", icon: "smartphone", title: "Phone remote",
          desc: "Control Senada from your phone's browser.",
          words: ["Phone", "Remote", "QR", "Phone remote", "Control from your phone", "New link", "Copy link",
                  "Listen together", "Friends", "Party", "Guests"] },
        { group: "Your music", key: "profile", icon: "person", title: "Profile",
          desc: "Your name, and the music kept on this device without an account.",
          words: ["Display name", "Name", "Account"] },
        { group: "Your music", key: "library", icon: "library", title: "Library",
          desc: "Playlists from other services and music folders on this computer.",
          words: ["Import a playlist", "Import from Spotify", "Spotify", "YouTube Music", "YouTube", "Import", "Playlist",
                  "Apple Music", "Deezer", "TIDAL", "SoundCloud",
                  "Music folders", "Local files", "Add folder", "Scan again"] },
        { group: "Your music", key: "backup", icon: "backup", title: "Backup",
          desc: "Keep a copy of your library, or move it to another computer.",
          words: ["Backup", "Back up", "Restore", "Automatic backups"] },
        { group: "App", key: "storage", icon: "storage", title: "Cache & storage",
          desc: "Offline songs and the cache on this device.",
          words: ["Storage", "Offline songs", "Download", "Downloads", "Offline", "Open folder", "Cache", "Saved covers", "Clear cache"] },
        { group: "App", key: "updates", icon: "refresh", title: "Updates & what's new",
          desc: "Check for updates and see what changed in each version.",
          words: ["Updates", "What's new", "App updates (GitHub)", "Check for updates", "Update & restart", "Sync again",
                  "GitHub", "Changelog", "Log", "Release", "Version", "On this device", "Version history",
                  "New versions of Senada from GitHub.", "What changed in each version, and which version is on this device."] },
        { group: "App", key: "about", icon: "info", title: "About",
          desc: "About Senada.",
          words: ["Version", "License", "Senada"] }
    ]
    readonly property var groups: ["Playback", "Interface", "Integrations", "Your music", "App"]

    function matches(s) {
        const q = query.trim().toLowerCase()
        if (!q)
            return true
        const words = [s.title, s.desc].concat(s.words)
        return words.some(w => w.toLowerCase().indexOf(q) >= 0 || I18n.t(w).toLowerCase().indexOf(q) >= 0)
    }
    readonly property var shown: sections.filter(s => matches(s))
    readonly property var current: sections.find(s => s.key === section) || sections[0]
    onShownChanged: if (shown.length > 0 && !shown.some(s => s.key === section)) section = shown[0].key
    onSectionChanged: body.contentY = 0

    enter: Transition {
        ParallelAnimation {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 160 }
            NumberAnimation { property: "scale"; from: 0.97; to: 1; duration: 220; easing.type: Easing.OutCubic }
        }
    }
    exit: Transition {
        ParallelAnimation {
            NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 120 }
            NumberAnimation { property: "scale"; from: 1; to: 0.98; duration: 120 }
        }
    }

    Overlay.modal: Rectangle {
        color: Qt.rgba(0, 0, 0, 0.55)
        Behavior on opacity { NumberAnimation { duration: 160 } }
    }
    background: Rectangle {
        radius: 20
        color: Theme.liquid ? "transparent" : Theme.bgSolid
        Loader {
            anchors.fill: parent
            active: Theme.liquid
            sourceComponent: GlassSurface {
                radius: 20
                materialColor: Theme.alpha(Theme.glassTint, Theme.dark ? 0.85 : 0.8)
            }
        }
        Rectangle {
            width: dlg.sidebarWidth
            height: parent.height
            radius: 20
            topRightRadius: 0
            bottomRightRadius: 0
            color: dlg.paneLeft
        }
        Rectangle {
            x: dlg.sidebarWidth - 1
            width: 1
            height: parent.height
            color: Theme.line
        }
        Rectangle {
            anchors.fill: parent
            radius: 20
            color: "transparent"
            border.color: Theme.line
        }
    }

    // ---- building blocks ---------------------------------------------------------------
    // label + hint on the left, controls (the children) on the right
    component SettingRow: RowLayout {
        id: sr
        property string label
        property string hint
        property string iconName
        Layout.fillWidth: true
        Layout.topMargin: 14
        Layout.bottomMargin: 14
        spacing: 16
        Rectangle {
            visible: sr.iconName !== ""
            implicitWidth: 36
            implicitHeight: 36
            radius: 10
            color: Theme.surface3
            Icon {
                anchors.centerIn: parent
                glyph: sr.iconName
                size: 18
                color: Theme.dim
            }
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 3
            Label {
                Layout.fillWidth: true
                text: sr.label
                font.pixelSize: 14
                font.weight: Font.DemiBold
                wrapMode: Text.Wrap
            }
            Label {
                visible: text !== ""
                Layout.fillWidth: true
                text: sr.hint
                color: Theme.dim
                font.pixelSize: 12
                wrapMode: Text.Wrap
            }
        }
    }
    // label + hint on top, wide content (the children) below
    component SettingBlock: ColumnLayout {
        id: sb
        default property alias content: sbBody.data
        property string label
        property string hint
        Layout.fillWidth: true
        Layout.topMargin: 14
        Layout.bottomMargin: 14
        spacing: 3
        Label { text: sb.label; font.pixelSize: 14; font.weight: Font.DemiBold }
        Label {
            visible: text !== ""
            Layout.fillWidth: true
            text: sb.hint
            color: Theme.dim
            font.pixelSize: 12
            wrapMode: Text.WordWrap
        }
        ColumnLayout {
            id: sbBody
            Layout.fillWidth: true
            Layout.topMargin: 12
            spacing: 10
        }
    }
    // the line between two settings, with room around it: a setting's content stays close
    // to its own title and further from the next one
    component Divider: Rectangle {
        Layout.fillWidth: true
        Layout.topMargin: 6
        Layout.bottomMargin: 6
        implicitHeight: 1
        color: Theme.line
    }
    component SettingsCard: Rectangle {
        radius: 14
        color: dlg.cardColor
        border.color: Theme.line
    }
    component StorageLegend: RowLayout {
        id: legend
        property color swatch
        property alias text: legendLabel.text
        spacing: 6
        Rectangle {
            implicitWidth: 8
            implicitHeight: 8
            radius: 4
            color: legend.swatch
        }
        Label {
            id: legendLabel
            color: Theme.dim
            font.pixelSize: 13
            font.features: { "tnum": 1 }
        }
    }
    component Note: Label {
        Layout.fillWidth: true
        Layout.topMargin: 14
        Layout.bottomMargin: 14
        wrapMode: Text.WordWrap
        color: Theme.dim
        font.pixelSize: 13
    }
    component Pill: Rectangle {
        property alias text: pl.text
        implicitWidth: pl.implicitWidth + 16
        implicitHeight: 22
        radius: 11
        color: Theme.selected
        border.color: Theme.accented ? Theme.alpha(Theme.primary, 0.45) : Theme.line
        Label {
            id: pl
            anchors.centerIn: parent
            font.pixelSize: 11
            font.weight: Font.Bold
            color: Theme.accentInk
        }
    }
    component Bullet: RowLayout {
        property alias text: bl.text
        Layout.fillWidth: true
        spacing: 10
        Rectangle {
            Layout.alignment: Qt.AlignTop
            Layout.topMargin: 7
            implicitWidth: 5; implicitHeight: 5; radius: 2.5
            color: Theme.accented ? Theme.primary : Theme.dim
        }
        Label {
            id: bl
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            font.pixelSize: 13
            lineHeight: 1.15
        }
    }
    component Keycap: Rectangle {
        property alias text: kl.text
        implicitWidth: kl.implicitWidth + 16
        implicitHeight: 26
        radius: 7
        color: Theme.subtle
        border.color: Theme.line
        Label {
            id: kl
            anchors.centerIn: parent
            font.family: Theme.mono
            font.pixelSize: 12
        }
    }

    // a tiny drawing of the app window in one theme, for the theme cards
    component MiniApp: Item {
        id: mini
        property bool darkLook
        readonly property color block: darkLook ? "#2e2e2e" : "#dedede"
        readonly property color bar: darkLook ? "#3a3a3a" : "#cfcfcf"
        Row {
            x: 10; y: 9
            spacing: 4
            Repeater {
                model: ["#ff5f57", "#febc2e", "#28c840"]
                Rectangle { width: 6; height: 6; radius: 3; color: modelData }
            }
        }
        Column {
            x: 10; y: 24
            spacing: 6
            Repeater {
                model: [0.22, 0.17, 0.2]
                Rectangle { width: mini.width * modelData; height: 5; radius: 2.5; color: mini.bar }
            }
        }
        Rectangle {
            x: 10
            y: mini.height - 22
            width: mini.width * 0.22
            height: 12
            radius: 3
            color: mini.block
        }
        Grid {
            x: mini.width * 0.36
            y: 24
            columns: 2
            spacing: 6
            Repeater {
                model: 4
                Rectangle {
                    width: (mini.width * 0.64 - 16) / 2
                    height: (mini.height - 24 - 16) / 2
                    radius: 4
                    color: mini.block
                }
            }
        }
    }

    // one accent colour: the logo in that colour and its name
    component AccentChip: AbstractButton {
        id: ac
        property var accent
        readonly property bool selected: Theme.accentName === accent.key
        implicitHeight: 36
        implicitWidth: acRow.implicitWidth + 22
        hoverEnabled: true
        focusPolicy: Qt.NoFocus
        onClicked: session.accentColor = accent.key
        background: Rectangle {
            radius: 9
            color: ac.selected ? Theme.pressed : ac.hovered ? Theme.hover : "transparent"
            border.width: ac.selected ? 1 : 0
            border.color: Theme.line
            Behavior on color { ColorAnimation { duration: 120 } }
        }
        contentItem: Item {
            Row {
                id: acRow
                anchors.centerIn: parent
                spacing: 8
                LogoMark {
                    anchors.verticalCenter: parent.verticalCenter
                    size: 22
                    // "Follow the song": the colour of the song playing now (grey without one)
                    colors: ac.accent.key === "song" ? (Theme.songHasColor ? [Theme.accent] : ["#9aa0a6"])
                                                     : Theme.accentColors(ac.accent)
                }
                Label {
                    anchors.verticalCenter: parent.verticalCenter
                    text: I18n.t(ac.accent.label)
                    font.pixelSize: 13
                    font.weight: ac.selected ? Font.Bold : Font.Normal
                    color: ac.selected || ac.hovered ? Theme.text : Theme.dim
                }
            }
        }
    }

    component ThemeCard: AbstractButton {
        id: tc
        property string mode
        property string label
        readonly property bool selected: session.themeMode === mode
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        implicitHeight: shot.height + 28
        hoverEnabled: true
        focusPolicy: Qt.NoFocus
        onClicked: session.themeMode = mode

        contentItem: Item {}
        background: Item {
            Rectangle {
                id: shot
                width: parent.width
                height: Math.round(width * 0.5)
                radius: 10
                color: tc.mode === "dark" ? "#1b1b1b" : "#f6f6f6"
                // "system": the right half shows the dark theme
                Rectangle {
                    visible: tc.mode === "system"
                    x: parent.width / 2
                    width: parent.width / 2
                    height: parent.height
                    radius: 10
                    color: "#1b1b1b"
                    Rectangle { width: 10; height: parent.height; color: parent.color }
                }
                Item {
                    width: tc.mode === "system" ? parent.width / 2 : parent.width
                    height: parent.height
                    clip: true
                    MiniApp { width: parent.width; height: parent.height; darkLook: tc.mode === "dark" }
                }
                Item {
                    visible: tc.mode === "system"
                    x: parent.width / 2
                    width: parent.width / 2
                    height: parent.height
                    clip: true
                    MiniApp { width: parent.width; height: parent.height; darkLook: true }
                }
                // frame drawn on top so the halves stay inside it
                Rectangle {
                    anchors.fill: parent
                    radius: 10
                    color: "transparent"
                    border.width: tc.selected ? 2 : 1
                    border.color: tc.selected ? Theme.primary : tc.hovered ? Theme.lineStrong : Theme.line
                }
                Rectangle {
                    visible: tc.selected
                    anchors.top: parent.top
                    anchors.right: parent.right
                    anchors.margins: 8
                    width: 20; height: 20; radius: 10
                    color: Theme.primary
                    Icon { anchors.centerIn: parent; glyph: "check"; size: 14; color: Theme.primaryText }
                }
            }
            Label {
                anchors.top: shot.bottom
                anchors.topMargin: 8
                text: tc.label
                font.pixelSize: 13
                font.weight: tc.selected ? Font.Bold : Font.Normal
                color: tc.selected || tc.hovered ? Theme.text : Theme.dim
            }
        }
    }

    // a full view style with a small drawing of it, picked like the theme cards
    component ViewStyleCard: AbstractButton {
        id: vc
        property string viewStyle
        property string label
        readonly property bool selected: session.immersiveStyle === viewStyle
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        implicitHeight: preview.height + 28
        hoverEnabled: true
        focusPolicy: Qt.NoFocus
        onClicked: session.immersiveStyle = viewStyle

        contentItem: Item {}
        background: Item {
            Item {
                id: preview
                width: parent.width
                height: Math.round(width * 0.5)
                // rounded corners for the drawing
                layer.enabled: true
                layer.effect: MultiEffect {
                    maskEnabled: true
                    maskSource: previewMask
                    maskThresholdMin: 0.5
                    maskSpreadAtMin: 1.0
                }
                FullViewPreview { anchors.fill: parent; style: vc.viewStyle }
            }
            Rectangle {
                id: previewMask
                width: preview.width
                height: preview.height
                radius: 10
                visible: false
                layer.enabled: true
            }
            Rectangle {
                width: preview.width
                height: preview.height
                radius: 10
                color: "transparent"
                border.width: vc.selected ? 2 : 1
                border.color: vc.selected ? Theme.primary : vc.hovered ? Theme.lineStrong : Theme.line
            }
            Rectangle {
                visible: vc.selected
                x: preview.width - width - 8
                y: 8
                width: 20; height: 20; radius: 10
                color: Theme.primary
                Icon { anchors.centerIn: parent; glyph: "check"; size: 14; color: Theme.primaryText }
            }
            Label {
                y: preview.height + 8
                text: vc.label
                font.pixelSize: 13
                font.weight: vc.selected ? Font.Bold : Font.Normal
                color: vc.selected || vc.hovered ? Theme.text : Theme.dim
            }
        }
    }

    // a seek bar style, shown live (moving and rippling) on a small card
    component IslandStyleCard: AbstractButton {
        id: ic
        property string islandStyle
        property string label
        readonly property bool selected: session.islandStyle === islandStyle
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        implicitHeight: islandFrame.height + 28
        hoverEnabled: true
        focusPolicy: Qt.NoFocus
        onClicked: session.islandStyle = islandStyle

        contentItem: Item {}
        background: Item {
            Rectangle {
                id: islandFrame
                width: parent.width
                height: 58
                radius: 10
                color: Theme.dark ? "#1a1a1d" : "#d9dadf"   // a strip of screen behind the island
                border.width: ic.selected ? 2 : 1
                border.color: ic.selected ? Theme.primary : ic.hovered ? Theme.lineStrong : Theme.line
                IslandPreview {
                    anchors.fill: parent
                    anchors.margins: 12
                    style: ic.islandStyle
                    topInset: 12
                    live: ic.hovered || ic.selected
                }
            }
            Label {
                y: islandFrame.height + 8
                text: ic.label
                font.pixelSize: 13
                font.weight: ic.selected ? Font.Bold : Font.Normal
                color: ic.selected || ic.hovered ? Theme.text : Theme.dim
            }
        }
    }

    // a label and a row of chips, one of which is picked
    component ChoiceRow: RowLayout {
        id: cr
        property string label
        property string value
        property var options: []      // [{ key, label }]
        signal picked(string key)
        Layout.fillWidth: true
        spacing: 14
        Label {
            Layout.preferredWidth: 150
            text: cr.label
            color: Theme.dim
            font.pixelSize: 13
        }
        Flow {
            Layout.fillWidth: true
            spacing: 6
            Repeater {
                model: cr.options
                Chip {
                    required property var modelData
                    text: modelData.label
                    checked: cr.value === modelData.key
                    onClicked: cr.picked(modelData.key)
                }
            }
        }
    }

    component BarStyleCard: AbstractButton {
        id: bc
        property string barStyle
        property string label
        readonly property bool selected: session.playerBarStyle === barStyle
        readonly property bool floats: barStyle === "floating"
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        implicitHeight: barFrame.height + 28
        hoverEnabled: true
        focusPolicy: Qt.NoFocus
        onClicked: session.playerBarStyle = barStyle

        contentItem: Item {}
        background: Item {
            Rectangle {  // a window, with its bar along the bottom
                id: barFrame
                width: parent.width
                height: 74
                radius: 10
                clip: true
                color: Theme.subtle
                border.width: bc.selected ? 2 : 1
                border.color: bc.selected ? Theme.primary : bc.hovered ? Theme.lineStrong : Theme.line
                Column {  // a page of rows above the bar
                    x: 14; y: 12
                    spacing: 6
                    Repeater {
                        model: [0.5, 0.36, 0.44]
                        Rectangle { required property var modelData; width: barFrame.width * modelData; height: 4; radius: 2; color: Theme.alpha(Theme.text, 0.18) }
                    }
                }
                Rectangle {
                    x: bc.floats ? 10 : 1
                    width: parent.width - 2 * x
                    height: 22
                    y: parent.height - height - (bc.floats ? 8 : 1)
                    radius: bc.floats ? 9 : 0
                    color: Theme.surface2
                    border.width: bc.floats ? 1 : 0
                    border.color: Theme.line
                    Rectangle { visible: !bc.floats; width: parent.width; height: 1; color: Theme.line }
                    Rectangle {  // cover, title and the play button
                        x: 8; anchors.verticalCenter: parent.verticalCenter
                        width: 12; height: 12; radius: 3
                        color: Theme.accented ? Theme.primary : Theme.alpha(Theme.text, 0.5)
                    }
                    Rectangle { x: 26; anchors.verticalCenter: parent.verticalCenter; width: parent.width * 0.22; height: 3; radius: 1.5; color: Theme.alpha(Theme.text, 0.45) }
                    Rectangle {
                        anchors.centerIn: parent
                        width: 10; height: 10; radius: 5
                        color: Theme.text
                    }
                }
            }
            Label {
                y: barFrame.height + 8
                text: bc.label
                font.pixelSize: 13
                font.weight: bc.selected ? Font.Bold : Font.Normal
                color: bc.selected || bc.hovered ? Theme.text : Theme.dim
            }
        }
    }

    component SeekStyleCard: AbstractButton {
        id: sc
        property string seekStyle
        property string label
        readonly property bool selected: session.seekStyle === seekStyle
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        implicitHeight: frame.height + 28
        hoverEnabled: true
        focusPolicy: Qt.NoFocus
        onClicked: session.seekStyle = seekStyle

        contentItem: Item {}
        background: Item {
            Rectangle {
                id: frame
                width: parent.width
                height: 58
                radius: 10
                color: Theme.subtle
                border.width: sc.selected ? 2 : 1
                border.color: sc.selected ? Theme.primary : sc.hovered ? Theme.lineStrong : Theme.line
                SeekTrack {
                    anchors.verticalCenter: parent.verticalCenter
                    x: 16
                    width: parent.width - 32
                    height: 22
                    trackStyle: sc.seekStyle
                    progress: 0.42
                    fill: Theme.accented ? Theme.primary : Theme.text
                    rest: Theme.alpha(Theme.text, 0.16)
                    knob: Theme.text
                    engaged: sc.hovered
                    playing: true
                    seed: "senada-preview"
                }
            }
            Label {
                y: frame.height + 8
                text: sc.label
                font.pixelSize: 13
                font.weight: sc.selected ? Font.Bold : Font.Normal
                color: sc.selected || sc.hovered ? Theme.text : Theme.dim
            }
        }
    }

    contentItem: Item {
        // ---- left: search + sections + profile ------------------------------------------
        ColumnLayout {
            id: left
            anchors.left: parent.left
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.margins: 16
            width: dlg.sidebarWidth - 32
            spacing: 8

            NTextField {
                id: searchField
                objectName: "settingsSearch"
                Layout.fillWidth: true
                implicitHeight: 40
                iconName: "search"
                placeholderText: I18n.t("Search settings…")
                placeholderTextColor: Theme.dim
                Accessible.name: placeholderText
                onTextChanged: dlg.query = text
            }

            // the sections scroll on their own when the dialog is shorter than the list
            Flickable {
                id: sectionList
                objectName: "sectionList"
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                contentHeight: sectionColumn.implicitHeight
                flickableDirection: Flickable.VerticalFlick
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: NScrollBar {}
                ColumnLayout {
                    id: sectionColumn
                    width: sectionList.width - 6
                    spacing: 40   // a group's last section stays well clear of the next group's name
                    Repeater {
                        model: dlg.groups
                        ColumnLayout {
                            id: grp
                            required property string modelData
                            readonly property var items: dlg.shown.filter(s => s.group === grp.modelData)
                            visible: items.length > 0
                            Layout.fillWidth: true
                            spacing: 1
                            Label {
                                Layout.bottomMargin: 3
                                leftPadding: 10
                                text: I18n.t(grp.modelData)
                                color: Theme.dim
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                            }
                            Repeater {
                                model: grp.items
                                AbstractButton {
                                    id: entry
                                    required property var modelData
                                    objectName: "section-" + modelData.key
                                    readonly property bool current: dlg.section === modelData.key
                                    text: I18n.t(modelData.title)
                                    Layout.fillWidth: true
                                    implicitHeight: 30
                                    hoverEnabled: true
                                    focusPolicy: Qt.TabFocus
                                    onClicked: dlg.section = modelData.key
                                    // the chosen section scrolls into view, also when Settings opens
                                    // on one further down (e.g. Nav.go("settings", "about"))
                                    function reveal() {
                                        if ((!current && !activeFocus) || sectionList.height <= 0)
                                            return
                                        const top = Math.round(entry.mapToItem(sectionColumn, 0, 0).y)
                                        const above = 28   // room for the group name
                                        const below = 4
                                        const maxY = Math.max(0, sectionList.contentHeight - sectionList.height)
                                        if (top - above < sectionList.contentY)
                                            sectionList.contentY = Math.max(0, top - above)
                                        else if (top + height + below > sectionList.contentY + sectionList.height)
                                            sectionList.contentY = Math.min(maxY, top + height + below - sectionList.height)
                                    }
                                    onCurrentChanged: if (current) revealTimer.restart()
                                    onActiveFocusChanged: if (activeFocus) revealTimer.restart()
                                    Component.onCompleted: if (current) revealTimer.restart()
                                    Timer {
                                        id: revealTimer
                                        interval: 0
                                        onTriggered: entry.reveal()
                                    }
                                    Connections {
                                        target: sectionList
                                        enabled: entry.current
                                        function onHeightChanged() { entry.reveal() }
                                        function onContentHeightChanged() { revealTimer.restart() }
                                    }
                                    background: Rectangle {
                                        radius: 9
                                        color: entry.current ? (Theme.accented ? Theme.selected : Theme.pressed)
                                                             : entry.down ? Theme.pressed : entry.hovered ? Theme.hover : "transparent"
                                        border.width: entry.visualFocus ? 1 : 0
                                        border.color: Theme.lineStrong
                                        Behavior on color { ColorAnimation { duration: 120 } }
                                        Rectangle {
                                            visible: entry.current && Theme.accented
                                            anchors.verticalCenter: parent.verticalCenter
                                            width: 3; height: 16; radius: 1.5
                                            color: Theme.primary
                                        }
                                    }
                                    contentItem: RowLayout {
                                        spacing: 9
                                        Icon {
                                            Layout.leftMargin: 10
                                            glyph: entry.modelData.icon
                                            size: 18
                                            color: entry.current ? Theme.accentInk : entry.hovered ? Theme.text : Theme.dim
                                        }
                                        Label {
                                            Layout.fillWidth: true
                                            Layout.rightMargin: 8
                                            text: entry.text
                                            font.pixelSize: 13
                                            font.weight: entry.current ? Font.DemiBold : Font.Normal
                                            color: entry.current ? Theme.accentInk : Theme.text
                                            elide: Text.ElideRight
                                        }
                                    }
                                }
                            }
                        }
                    }

                    Label {
                        visible: dlg.shown.length === 0
                        Layout.fillWidth: true
                        Layout.topMargin: 12
                        leftPadding: 10
                        rightPadding: 10
                        text: I18n.t("No settings match “{q}”.", { q: dlg.query.trim() })
                        color: Theme.dim
                        font.pixelSize: 13
                        wrapMode: Text.WordWrap
                    }
                }
            }

            // who is listening: name and device, opens the profile section
            AbstractButton {
                id: me
                Layout.fillWidth: true
                implicitHeight: 52
                hoverEnabled: true
                focusPolicy: Qt.TabFocus
                Accessible.name: I18n.t("Profile")
                onClicked: {
                    searchField.clear()
                    dlg.section = "profile"
                }
                background: Rectangle {
                    radius: 12
                    color: me.down || dlg.section === "profile" ? Theme.pressed : me.hovered ? Theme.pressed : Theme.hover
                    border.color: me.visualFocus ? Theme.lineStrong : Theme.line
                }
                contentItem: RowLayout {
                    spacing: 10
                    Rectangle {
                        Layout.leftMargin: 10
                        implicitWidth: 32; implicitHeight: 32; radius: 10
                        color: Theme.surface3
                        Label {
                            anchors.centerIn: parent
                            text: (session.displayName || "S").charAt(0).toUpperCase()
                            font.pixelSize: 14
                            font.weight: Font.Bold
                        }
                        Rectangle {
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom
                            width: 10; height: 10; radius: 5
                            color: Theme.ok
                            border.width: 2
                            border.color: dlg.paneLeft
                        }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 0
                        Label {
                            Layout.fillWidth: true
                            text: session.displayName || "Senada"
                            font.pixelSize: 14
                            font.weight: Font.Bold
                            elide: Text.ElideRight
                        }
                        Label {
                            Layout.fillWidth: true
                            text: session.deviceName
                            color: Theme.dim
                            font.pixelSize: 12
                            elide: Text.ElideRight
                        }
                    }
                    Icon {
                        Layout.rightMargin: 10
                        glyph: "chevron-right"
                        size: 16
                        color: Theme.dim
                    }
                }
            }
        }

        // ---- right: the chosen section ---------------------------------------------------
        Item {
            anchors.left: parent.left
            anchors.leftMargin: dlg.sidebarWidth
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.bottom: parent.bottom

            ColumnLayout {
                id: head
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.leftMargin: dlg.contentGutter
                anchors.rightMargin: dlg.contentGutter + 44
                anchors.topMargin: 24
                spacing: 4
                Label {
                    Layout.fillWidth: true
                    text: I18n.t(dlg.current.title)
                    font.pixelSize: 24
                    font.weight: Font.Bold
                    wrapMode: Text.WordWrap
                }
                Label {
                    Layout.fillWidth: true
                    text: I18n.t(dlg.current.desc)
                    color: Theme.dim
                    font.pixelSize: 14
                    wrapMode: Text.WordWrap
                }
            }
            IconButton {
                anchors.top: parent.top
                anchors.right: parent.right
                anchors.margins: 16
                width: 40
                height: 40
                iconName: "close"
                size: 18
                tip: I18n.t("Close")
                focusPolicy: Qt.TabFocus
                outlined: visualFocus
                Accessible.name: tip
                onClicked: dlg.close()
            }

            Flickable {
                id: body
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: head.bottom
                anchors.bottom: parent.bottom
                anchors.topMargin: 20
                anchors.bottomMargin: 2
                clip: true
                contentHeight: page.implicitHeight + 24
                flickableDirection: Flickable.VerticalFlick
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: NScrollBar {}
                SmoothScroll { flickable: body }

                SettingsCard {
                    x: dlg.contentGutter
                    width: body.width - 2 * x
                    height: page.implicitHeight
                    visible: page.item !== null && dlg.section !== "storage"
                }

                Loader {
                    id: page
                    x: dlg.contentGutter + (dlg.section === "storage" ? 0 : 16)
                    width: body.width - 2 * x
                    sourceComponent: dlg.section === "player" ? playerPage
                                   : dlg.section === "miniplayer" ? miniPlayerPage
                                   : dlg.section === "audio" ? audioPage
                                   : dlg.section === "lyrics" ? lyricsPage
                                   : dlg.section === "discord" ? discordPage
                                   : dlg.section === "scrobble" ? scrobblePage
                                   : dlg.section === "remote" ? remotePage
                                   : dlg.section === "shortcuts" ? shortcutsPage
                                   : dlg.section === "profile" ? profilePage
                                   : dlg.section === "library" ? libraryPage
                                   : dlg.section === "storage" ? storagePage
                                   : dlg.section === "backup" ? backupPage
                                   : dlg.section === "updates" ? updatesPage
                                   : dlg.section === "about" ? aboutPage
                                   : appearancePage
                }
            }
        }
    }

    // ---- sections --------------------------------------------------------------------------
    Component {
        id: appearancePage
        ColumnLayout {
            objectName: "page-appearance"
            spacing: 0
            SettingRow {
                label: I18n.t("Interface language")
                hint: I18n.t("Changes right away. Home shelves from YouTube Music follow it too.")
                NCombo {
                    // each language is named in its own language
                    model: [
                        { key: "en", label: "English" },
                        { key: "id", label: "Bahasa Indonesia" }
                    ]
                    value: session.language
                    onPicked: (key) => session.language = key
                }
            }
            Divider {}
            SettingBlock {
                label: I18n.t("Theme")
                hint: I18n.t("Follow system uses the light/dark theme of Windows, KDE or GNOME.")
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 14
                    ThemeCard { mode: "system"; label: I18n.t("Follow system") }
                    ThemeCard { mode: "light"; label: I18n.t("Light") }
                    ThemeCard { mode: "dark"; label: I18n.t("Dark") }
                }
            }
            Divider {}
            SettingBlock {
                label: I18n.t("Accent color")
                hint: Theme.accentName === "song"
                      ? I18n.t("The color of the cover of the song that is playing, changing with every song: logo, play buttons, seek bar and other details.")
                      : I18n.t("Color of the logo, play buttons, seek bar and other details.")
                Flow {
                    Layout.fillWidth: true
                    spacing: 6
                    Repeater {
                        model: Theme.accents
                        AccentChip { required property var modelData; accent: modelData }
                    }
                }
            }
            SettingRow {
                visible: Theme.accented
                Layout.topMargin: dlg.followGap
                label: I18n.t("Accent strength")
                hint: session.accentStrength === "subtle"
                      ? I18n.t("Only the current song, the open page and the controls take the color.")
                      : I18n.t("Also lights the top of the pages with a soft glow of the color.")
                NCombo {
                    model: [
                        { key: "subtle", label: I18n.t("Subtle") },
                        { key: "vivid", label: I18n.t("Vivid") }
                    ]
                    value: session.accentStrength
                    onPicked: (key) => session.accentStrength = key
                }
            }
            Divider {}
            SettingRow {
                label: I18n.t("Glass effect")
                hint: (session.glassMode === "desktop"
                      ? I18n.t("See-through window. The blur behind it comes from the system: acrylic on Windows 11, blur on Windows 10, Hyprland blur or the KDE blur effect. Without a compositor the background can turn black.")
                      : session.glassMode === "cover"
                      ? I18n.t("See-through panels over the blurred cover of the song. Works on every system.")
                      : I18n.t("Panels are not see-through."))
                      + "\n" + I18n.t("Liquid Glass is temporarily disabled while it is being reworked.")
                NCombo {
                    model: [
                        { key: "off", label: I18n.t("Off") },
                        { key: "cover", label: I18n.t("Album cover") },
                        { key: "desktop", label: I18n.t("Transparent") }
                    ]
                    value: session.glassMode
                    onPicked: (key) => session.glassMode = key
                }
            }
            SettingRow {
                visible: session.glassMode !== "off"
                Layout.topMargin: dlg.followGap
                label: I18n.t("Glass thickness")
                hint: I18n.t("Slide left for more see-through, right for more solid.")
                NSlider {
                    Layout.preferredWidth: 160
                    from: 0.3; to: 0.9
                    value: session.glassOpacity
                    onMoved: session.glassOpacity = value
                }
                Label {
                    Layout.preferredWidth: 36
                    text: Math.round(session.glassOpacity * 100) + "%"
                    color: Theme.dim
                    font.pixelSize: 13
                    font.features: { "tnum": 1 }
                }
            }
        }
    }

    Component {
        id: playerPage
        ColumnLayout {
            objectName: "page-player"
            spacing: 0
            SettingBlock {
                label: I18n.t("Full view style")
                hint: ({
                    "vinyl": I18n.t("A spinning record on the left edge with a tonearm that follows the song (drag it to seek); the lyrics fan out around the record."),
                    "poster": I18n.t("A magazine poster: the cover large and sharp, the title huge and upright beside it, the sung line as a pull quote."),
                    "orbit": I18n.t("A circular cover with playback and volume rings, the artist's albums in an arc, a movable queue, and a desktop background."),
                    "desk": I18n.t("A desktop: the music video or the cover is the wallpaper in a frame glowing in its colour, a large frosted-glass clock at the top, the queue on a shelf you can move, the songs as a cover flow in the middle, and a dock with the controls and search along the bottom.")
                })[session.immersiveStyle] || I18n.t("The cover large on the left, the music's spectrum on the seek bar under it, the lyrics next to it.")
                GridLayout {
                    Layout.fillWidth: true
                    columns: 5
                    rowSpacing: 10
                    columnSpacing: 12
                    ViewStyleCard { viewStyle: "visualizer"; label: I18n.t("Visualizer") }
                    ViewStyleCard { viewStyle: "vinyl"; label: I18n.t("Vinyl record") }
                    ViewStyleCard { viewStyle: "poster"; label: I18n.t("Poster") }
                    ViewStyleCard { viewStyle: "orbit"; label: I18n.t("Orbit") }
                    ViewStyleCard { viewStyle: "desk"; label: I18n.t("Desktop") }
                }
            }
            Divider { visible: session.immersiveStyle === "desk" || session.immersiveStyle === "orbit" }
            SettingRow {
                visible: session.immersiveStyle === "desk" || session.immersiveStyle === "orbit"
                label: I18n.t("Desktop background")
                hint: session.deskBackground === "video"
                      ? I18n.t("The song's music video plays silently in step with the song (up to 720p, about 7 MB a minute). Songs without one show the cover.")
                      : I18n.t("The cover, blurred and slowly drifting. Light: nothing more to download.")
                NCombo {
                    objectName: "deskBackgroundCombo"
                    Layout.preferredWidth: 220
                    model: [
                        { key: "cover", label: I18n.t("Blurred cover") },
                        { key: "video", label: I18n.t("Music video") }
                    ]
                    value: session.deskBackground
                    onPicked: (key) => session.deskBackground = key
                }
            }
            Divider {}
            SettingBlock {
                label: I18n.t("Seek bar")
                hint: I18n.t("How the song's progress is drawn in the player bar, the mini player and the full view.")
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 14
                    SeekStyleCard { seekStyle: "line"; label: I18n.t("Line") }
                    SeekStyleCard { seekStyle: "wave"; label: I18n.t("Wave") }
                    SeekStyleCard { seekStyle: "bars"; label: I18n.t("Waveform") }
                    SeekStyleCard { seekStyle: "dots"; label: I18n.t("Dots") }
                }
            }
            Divider {}
            SettingBlock {
                label: I18n.t("Player bar")
                hint: Theme.liquid ? I18n.t("Liquid Glass uses a floating player. Your player bar choice returns with the other glass modes.")
                      : session.playerBarStyle === "floating"
                      ? I18n.t("A rounded card floating above the bottom of the window, with a soft shadow.")
                      : I18n.t("Along the whole bottom edge of the window.")
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 14
                    BarStyleCard { barStyle: "docked"; label: I18n.t("Docked") }
                    BarStyleCard { barStyle: "floating"; label: I18n.t("Floating") }
                    Item { Layout.fillWidth: true; Layout.preferredWidth: 1 }
                    Item { Layout.fillWidth: true; Layout.preferredWidth: 1 }
                }
            }
            SettingRow {
                visible: session.immersiveStyle === "visualizer"  // only that style draws the spectrum
                Layout.topMargin: dlg.followGap
                label: I18n.t("Visualizer")
                hint: visualizer.available ? I18n.t("The music's spectrum on the seek bar in full view (uses cava).")
                                           : I18n.t("The music's spectrum on the seek bar in full view (install cava to follow the audio live).")
                NSwitch {
                    checked: session.visualizerEnabled
                    onToggled: session.visualizerEnabled = checked
                }
            }
        }
    }

    Component {
        id: miniPlayerPage
        ColumnLayout {
            objectName: "page-miniplayer"
            spacing: 0
            SettingRow {
                label: I18n.t("Mini player")
                hint: I18n.t("A small player at the top of the screen while Senada is minimized: arrow down for the lyrics. Ctrl+M opens it any time.")
                NSwitch {
                    checked: session.miniPlayer
                    onToggled: session.miniPlayer = checked
                }
            }
            SettingBlock {
                Layout.topMargin: dlg.followGap
                opacity: session.miniPlayer ? 1 : 0.5
                label: I18n.t("Mini player style")
                hint: ({
                    "wave": I18n.t("Sound bars in the song's colour move with the music (live with cava, otherwise to a steady rhythm)."),
                    "notch": I18n.t("Always tucked into the top edge: the cover, the sung line and a spinning record, with sound bars under it. Point at it to open the controls and the lyrics.")
                })[session.islandStyle] || I18n.t("A black island with the time and play / pause in a ring that fills up as the song plays.")
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 14
                    IslandStyleCard { islandStyle: "classic"; label: I18n.t("Classic") }
                    IslandStyleCard { islandStyle: "wave"; label: I18n.t("Sound wave") }
                    IslandStyleCard { islandStyle: "notch"; label: I18n.t("Vinyl notch") }
                }
            }
            SettingRow {
                Layout.topMargin: dlg.followGap
                // the notch style is always tucked in
                opacity: session.miniPlayer && session.islandStyle !== "notch" ? 1 : 0.5
                label: I18n.t("Tuck into the top edge")
                hint: session.islandDock > 0
                      ? I18n.t("After {n} seconds without the pointer on it, the island rises into the top edge of the screen like a notch. Point at it to bring it back.", { n: session.islandDock })
                      : I18n.t("The island stays where it is.")
                NSlider {
                    id: dockSlider
                    Layout.preferredWidth: 150
                    enabled: session.islandDock > 0
                    opacity: enabled ? 1 : 0.4
                    from: 5
                    to: 15
                    stepSize: 1
                    snapMode: Slider.SnapAlways
                    value: session.islandDock > 0 ? session.islandDock : 10
                    onMoved: session.islandDock = Math.round(value)
                }
                Label {
                    Layout.preferredWidth: 34
                    text: Math.round(dockSlider.value) + " s"
                    color: session.islandDock > 0 ? Theme.text : Theme.dim
                    font.pixelSize: 13
                    font.features: { "tnum": 1 }
                }
                NSwitch {
                    checked: session.islandDock > 0
                    onToggled: session.islandDock = checked ? Math.round(dockSlider.value) : 0
                }
            }
            Divider {}
            SettingRow {
                label: I18n.t("Icon in the system tray")
                hint: I18n.t("Play, pause, skip and quit from the icon next to the clock. Click it to bring Senada back.")
                NSwitch {
                    checked: session.trayIcon
                    onToggled: session.trayIcon = checked
                }
            }
            SettingRow {
                Layout.topMargin: dlg.followGap
                opacity: session.trayIcon ? 1 : 0.5
                enabled: session.trayIcon
                label: I18n.t("Keep playing when closed")
                hint: I18n.t("Closing the window leaves Senada playing in the tray. Quit with Ctrl+Q or from the tray icon.")
                NSwitch {
                    checked: session.closeToTray
                    onToggled: session.closeToTray = checked
                }
            }
        }
    }

    Component {
        id: audioPage
        ColumnLayout {
            spacing: 0
            SettingRow {
                label: I18n.t("Engine status")
                hint: I18n.t("Local audio player, ad-free and without Spotify Premium")
                Rectangle { implicitWidth: 8; implicitHeight: 8; radius: 4; color: Theme.ok }
                Label { text: I18n.t("Active (local / MPV)"); color: Theme.dim; font.pixelSize: 13 }
            }
            Divider {}
            SettingRow {
                label: I18n.t("Device name")
                hint: I18n.t("Display name of this local audio device.")
                NTextField {
                    Layout.preferredWidth: 220
                    implicitHeight: 36
                    text: session.deviceName
                    onEditingFinished: if (text.trim()) session.deviceName = text.trim()
                }
            }
            Divider {}
            SettingRow {
                label: I18n.t("Audio quality")
                hint: I18n.t("Streaming quality of YouTube Music audio.")
                NCombo {
                    Layout.preferredWidth: 220
                    model: [
                        { key: "best", label: I18n.t("Automatic (best)") },
                        { key: "high", label: I18n.t("High (160 kbps Opus)") },
                        { key: "medium", label: I18n.t("Medium (128 kbps)") }
                    ]
                    value: session.audioQuality === "auto" ? "best" : (session.audioQuality || "best")
                    onPicked: (key) => session.audioQuality = key
                }
            }
            Divider {}
            SettingRow {
                label: I18n.t("Even out loudness")
                hint: I18n.t("Plays every song at about the same loudness, so a loud song does not jump out after a quiet one.")
                NSwitch {
                    checked: effects.normalize
                    onToggled: effects.setNormalize(checked)
                }
            }
            Divider {}
            SettingRow {
                label: I18n.t("Autoplay")
                hint: I18n.t("Keep playing similar music automatically when the queue reaches the end.")
                NSwitch {
                    checked: player ? player.autoplay : false
                    onToggled: if (player) player.setAutoplay(checked)
                }
            }
            SettingRow {
                Layout.topMargin: dlg.followGap
                label: I18n.t("Crossfade")
                hint: effects.crossfade > 0
                      ? I18n.t("The next song fades in over the last {n} seconds of the one playing.", { n: effects.crossfade })
                      : I18n.t("Off: songs follow each other without a gap.")
                NSlider {
                    id: fadeSlider
                    Layout.preferredWidth: 150
                    from: 0
                    to: 12
                    stepSize: 1
                    snapMode: Slider.SnapAlways
                    value: effects.crossfade
                    onMoved: effects.setCrossfade(Math.round(value))
                }
                Label {
                    Layout.preferredWidth: 34
                    text: Math.round(fadeSlider.value) > 0 ? Math.round(fadeSlider.value) + " s" : I18n.t("Off")
                    color: Math.round(fadeSlider.value) > 0 ? Theme.text : Theme.dim
                    font.pixelSize: 13
                }
            }
            SettingRow {
                Layout.topMargin: dlg.followGap
                label: I18n.t("Skip silence")
                hint: I18n.t("Long silences (at the start or end of a song, or before a hidden track) go by in a flash. The lyrics stay in time.")
                NSwitch {
                    checked: effects.skipSilence
                    onToggled: effects.setSkipSilence(checked)
                }
            }
            Divider {}
            Note {
                text: I18n.t("Senada plays music without Spotify Premium and without ads, using a local MPV backend and a YouTube Music resolver.")
            }
        }
    }

    Component {
        id: lyricsPage
        ColumnLayout {
            spacing: 0
            SettingRow {
                label: I18n.t("Lyrics source")
                hint: lyrics.source === "auto"
                      ? I18n.t("Tries BetterLyrics, LyricsPlus, LRCLIB, KuGou, QQ Music, YouTube Music and NetEase in turn and shows the first lyrics timed word by word, otherwise the first synced lyrics found.")
                      : I18n.t("Only this source is used. If a song has no lyrics there, pick another one here or under the lyrics.")
                NCombo {
                    Layout.preferredWidth: 220
                    model: lyrics.sources.map(s => ({ key: s.key, label: s.key === "auto" ? I18n.t("Automatic") : s.name }))
                    value: lyrics.source
                    onPicked: (key) => lyrics.source = key
                }
            }
            Divider {}
            SettingBlock {
                label: I18n.t("Appearance")
                hint: I18n.t("Size applies wherever lyrics are shown; font, alignment and the highlight to the lyric lists (side panel, Visualizer full view and the open mini player).")
                // a few lines on the dark of the full view, the middle one being sung
                Rectangle {
                    id: lyricsPreview
                    Layout.fillWidth: true
                    implicitHeight: previewLines.implicitHeight + 36
                    radius: 12
                    color: "#16161a"
                    border.color: Theme.line
                    property real clock: 0
                    readonly property var sample: [
                        { t: 0, text: I18n.t("The night is young and so are we") },
                        { t: 1000, text: I18n.t("Sing it louder, let the city hear") },
                        { t: 4200, text: I18n.t("Every word a light across the sky") }
                    ]
                    // the sung line fills up over three seconds, then starts again
                    NumberAnimation on clock {
                        from: 1000; to: 4200; duration: 3200
                        loops: Animation.Infinite
                        running: lyricsPreview.visible
                    }
                    Column {
                        id: previewLines
                        x: 22
                        y: 18
                        width: parent.width - 44
                        spacing: 8
                        Repeater {
                            model: 3
                            LyricLine {
                                required property int index
                                width: previewLines.width
                                line: lyricsPreview.sample[index]
                                nextT: index < 2 ? lyricsPreview.sample[index + 1].t : -1
                                position: lyricsPreview.clock
                                current: index === 1
                                past: index === 0
                                baseSize: 20
                                font.weight: Font.Bold
                                activeColor: "#ffffff"
                                restColor: Qt.rgba(1, 1, 1, 0.36)
                                pastColor: Qt.rgba(1, 1, 1, 0.42)
                            }
                        }
                    }
                }
                ChoiceRow {
                    label: I18n.t("Size")
                    value: session.lyricsSize
                    options: [{ key: "small", label: I18n.t("Small") }, { key: "medium", label: I18n.t("Medium") },
                              { key: "large", label: I18n.t("Large") }]
                    onPicked: (key) => session.lyricsSize = key
                }
                ChoiceRow {
                    label: I18n.t("Font")
                    value: session.lyricsFont
                    options: [{ key: "sans", label: I18n.t("Sans") }, { key: "serif", label: I18n.t("Serif") }]
                    onPicked: (key) => session.lyricsFont = key
                }
                ChoiceRow {
                    label: I18n.t("Alignment")
                    value: session.lyricsAlign
                    options: [{ key: "left", label: I18n.t("Left") }, { key: "center", label: I18n.t("Center") }]
                    onPicked: (key) => session.lyricsAlign = key
                }
                ChoiceRow {
                    label: I18n.t("Sung line")
                    value: session.lyricsHighlight
                    options: [{ key: "bright", label: I18n.t("Bright") }, { key: "glow", label: I18n.t("Glow") },
                              { key: "karaoke", label: I18n.t("Karaoke") }]
                    onPicked: (key) => session.lyricsHighlight = key
                }
                ChoiceRow {
                    visible: session.lyricsHighlight === "karaoke"
                    label: I18n.t("Word effect")
                    value: session.lyricsWord
                    options: [{ key: "wipe", label: I18n.t("Wipe") }, { key: "rise", label: I18n.t("Rise") },
                              { key: "pop", label: I18n.t("Pop") }]
                    onPicked: (key) => session.lyricsWord = key
                }
                ChoiceRow {
                    label: I18n.t("Line motion")
                    value: session.lyricsMotion
                    options: [{ key: "slide", label: I18n.t("Slide") }, { key: "spring", label: I18n.t("Spring") },
                              { key: "none", label: I18n.t("No motion") }]
                    onPicked: (key) => session.lyricsMotion = key
                }
                ChoiceRow {
                    label: I18n.t("Under each line")
                    value: lyrics.extra
                    options: [{ key: "off", label: I18n.t("Nothing") }, { key: "roman", label: I18n.t("Romanization") },
                              { key: "trans", label: I18n.t("Translation") }]
                    onPicked: (key) => lyrics.extra = key
                }
            }
            SettingRow {
                Layout.topMargin: dlg.followGap
                label: I18n.t("Depth blur")
                hint: I18n.t("Lines away from the sung one are a little blurred, the further away the more (side panel and full view).")
                NSwitch {
                    checked: session.lyricsDepth
                    onToggled: session.lyricsDepth = checked
                }
            }
            SettingRow {
                Layout.topMargin: dlg.followGap
                label: I18n.t("Dots in breaks")
                hint: I18n.t("Three dots under the sung line while the music plays on without singing for 3.5 seconds or more, and before the first line.")
                NSwitch {
                    checked: session.lyricsInterlude
                    onToggled: session.lyricsInterlude = checked
                }
            }
            SettingRow {
                visible: lyrics.extra !== "off"
                Layout.topMargin: dlg.followGap
                label: lyrics.extra === "roman" ? I18n.t("Romanization") : I18n.t("Translate with Google Translate")
                hint: lyrics.extra === "roman"
                      ? I18n.t("Japanese, Korean and Chinese lines in Latin letters where the lyrics come with them (often from BetterLyrics). Korean is also romanized by Senada itself.")
                      : I18n.t("BetterLyrics comes with English translations for many songs. Switched on, Google Translate translates the lyrics into the interface language: the text of the lyrics is sent to Google.")
                NSwitch {
                    visible: lyrics.extra === "trans"
                    checked: lyrics.onlineTranslation
                    onToggled: lyrics.onlineTranslation = checked
                }
            }
            Divider {}
            Note {
                text: I18n.t("BetterLyrics and LyricsPlus time many songs word by word, often with a romanization or translation. LRCLIB is a free, open lyrics database. KuGou, QQ Music and NetEase Cloud Music have many synced lyrics, also for Asian songs. YouTube Music shows the lyrics of the exact song being played. You can also switch the source for the song that is playing with the button under the lyrics.")
            }
        }
    }

    Component {
        id: shortcutsPage
        ColumnLayout {
            spacing: 0
            Repeater {
                model: [
                    { keys: [I18n.t("Space")], what: I18n.t("Play / pause") },
                    { keys: ["Ctrl", "→ / ←"], what: I18n.t("Next / previous song") },
                    { keys: ["Ctrl", "↑ / ↓"], what: I18n.t("Volume up / down") },
                    { keys: ["Ctrl", "F"], what: I18n.t("Search") },
                    { keys: ["Ctrl", "L"], what: I18n.t("Full view + lyrics") },
                    { keys: ["Alt", "←"], what: I18n.t("Back / close full view") },
                    { keys: ["Alt", "→"], what: I18n.t("Forward") },
                    { keys: ["Ctrl", "B"], what: I18n.t("Show / hide sidebar") },
                    { keys: ["Ctrl", "M"], what: I18n.t("Mini player") },
                    { keys: ["Ctrl", ","], what: I18n.t("Open / close Settings") }
                ]
                ColumnLayout {
                    id: sc
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    spacing: 0
                    Divider { visible: sc.index > 0; Layout.topMargin: 0; Layout.bottomMargin: 0 }  // one table, not separate settings
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.topMargin: 11
                        Layout.bottomMargin: 11
                        spacing: 6
                        Label {
                            Layout.fillWidth: true
                            text: sc.modelData.what
                            font.pixelSize: 14
                        }
                        Repeater {
                            model: sc.modelData.keys
                            Keycap { text: modelData }
                        }
                    }
                }
            }
        }
    }

    Component {
        id: remotePage
        ColumnLayout {
            spacing: 0
            Component.onCompleted: remote.refresh()
            SettingRow {
                label: I18n.t("Control from your phone")
                hint: I18n.t("Scan a code with your phone's camera and a remote opens in its browser: play, pause, skip, seek, volume and like. The phone has to be on the same Wi-Fi.")
                NSwitch {
                    checked: remote.enabled
                    onToggled: remote.enabled = checked
                }
            }
            SettingBlock {
                visible: remote.enabled
                Layout.topMargin: dlg.followGap
                label: I18n.t("Scan with your phone")
                hint: I18n.t("Only this code or link opens the remote. A new link stops the old one, also on phones that kept it.")
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 22
                    Rectangle {
                        visible: remote.qr !== ""
                        implicitWidth: 196
                        implicitHeight: 196
                        radius: 14
                        color: "#ffffff"
                        Image {
                            anchors.fill: parent
                            anchors.margins: 8
                            source: remote.qr
                            sourceSize: Qt.size(180, 180)
                            smooth: false
                        }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        Label {
                            id: remoteUrlLabel
                            Layout.fillWidth: true
                            text: remote.url
                            wrapMode: Text.WrapAnywhere
                            font.pixelSize: 13
                            font.underline: urlHover.hovered
                            color: urlHover.hovered ? Theme.text : Theme.dim
                            HoverHandler { id: urlHover; cursorShape: Qt.PointingHandCursor }
                            TapHandler { onTapped: if (remote.url) Qt.openUrlExternally(remote.url) }
                        }
                        Flow {
                            Layout.fillWidth: true
                            spacing: 10
                            NButton { text: I18n.t("Open link"); onClicked: if (remote.url) Qt.openUrlExternally(remote.url) }
                            NButton { text: I18n.t("Copy link"); onClicked: session.copy(remote.url) }
                            NButton { text: I18n.t("Refresh IP"); onClicked: remote.refresh() }
                            NButton { text: I18n.t("New link"); onClicked: remote.newLink() }
                        }
                    }
                }
            }
            SettingRow {
                Layout.topMargin: dlg.followGap
                label: I18n.t("Listen together")
                hint: I18n.t("Friends on the same Wi-Fi scan a code of their own and add songs to the queue with their name. They cannot pause, skip or change the volume, and each phone has at most 3 songs waiting.")
                NSwitch {
                    checked: remote.party
                    onToggled: remote.party = checked
                }
            }
            SettingBlock {
                visible: remote.party
                Layout.topMargin: dlg.followGap
                label: I18n.t("Code for your friends")
                hint: I18n.t("Show this code to the people listening with you. A new link stops the old one.")
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 22
                    Rectangle {
                        visible: remote.guestQr !== ""
                        implicitWidth: 196
                        implicitHeight: 196
                        radius: 14
                        color: "#ffffff"
                        Image {
                            anchors.fill: parent
                            anchors.margins: 8
                            source: remote.guestQr
                            sourceSize: Qt.size(180, 180)
                            smooth: false
                        }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        Label {
                            Layout.fillWidth: true
                            text: remote.guestUrl
                            wrapMode: Text.WrapAnywhere
                            font.pixelSize: 13
                            color: Theme.dim
                        }
                        Flow {
                            Layout.fillWidth: true
                            spacing: 10
                            NButton { text: I18n.t("Copy link"); onClicked: session.copy(remote.guestUrl) }
                            NButton { text: I18n.t("Refresh IP"); onClicked: remote.refresh() }
                            NButton { text: I18n.t("New link"); onClicked: remote.newGuestLink() }
                        }
                    }
                }
            }
            Divider {}
            Note {
                text: I18n.t("The first time, your firewall may ask whether Senada may accept connections on port 8765. Note that public or campus Wi-Fi often enables AP/client isolation (blocking phone-to-PC links) — if the page cannot load on your phone, try a home Wi-Fi or your phone's hotspot.")
            }
        }
    }

    Component {
        id: scrobblePage
        ColumnLayout {
            spacing: 0
            SettingRow {
                label: scrobbler.connected ? scrobbler.serviceName : I18n.t("Your account")
                hint: scrobbler.connected
                      ? I18n.t("Scrobbling as {user}.", { user: scrobbler.user })
                        + (scrobbler.waiting > 0 ? " " + I18n.n("{n} scrobble waits to be sent.", "{n} scrobbles wait to be sent.", scrobbler.waiting) : "")
                      : scrobbler.connecting
                        ? I18n.t("Allow Senada on the page that opened in your browser. This page updates by itself.")
                        : I18n.t("Not connected. Connect an account to add the songs you play to your profile.")
                Rectangle {
                    implicitWidth: 8; implicitHeight: 8; radius: 4
                    color: scrobbler.connected ? Theme.ok : scrobbler.connecting ? Theme.warn : Theme.dim
                }
                NButton {
                    visible: scrobbler.connected
                    text: I18n.t("Disconnect")
                    onClicked: scrobbler.disconnect()
                }
                NButton {
                    visible: scrobbler.connecting
                    text: I18n.t("Cancel")
                    onClicked: scrobbler.cancelConnect()
                }
            }
            SettingRow {
                visible: !scrobbler.connected && !scrobbler.connecting
                Layout.topMargin: dlg.followGap
                label: I18n.t("Connect")
                hint: scrobbler.lastfmAvailable
                      ? I18n.t("Opens the service's page in your browser to allow Senada. Your password stays with the service.")
                      : I18n.t("Opens the service's page in your browser to allow Senada. Last.fm is not available in this version of Senada; Libre.fm is.")
                NButton {
                    text: "Last.fm"
                    enabled: scrobbler.lastfmAvailable
                    onClicked: scrobbler.connectTo("lastfm")
                }
                NButton {
                    text: "Libre.fm"
                    onClicked: scrobbler.connectTo("librefm")
                }
            }
            Divider {}
            Note {
                text: I18n.t("A song is scrobbled once heard for half its length or 4 minutes, and shows as playing now while it plays. Senada sends the service the title, artist, album and length; scrobbles made without internet are sent later.")
            }
        }
    }

    Component {
        id: discordPage
        ColumnLayout {
            id: discordCol
            spacing: 0
            readonly property var statusText: ({
                "off": I18n.t("Off"),
                "searching": I18n.t("Looking for Discord…"),
                "connected": I18n.t("Connected: your profile shows the song"),
                "missing": I18n.t("Discord is not open. Senada connects by itself once it is."),
                "rejected": I18n.t("Discord did not accept Senada's application id.")
            })
            SettingRow {
                label: I18n.t("Show the song on Discord")
                hint: discord.available
                      ? I18n.t("Your Discord profile shows \"Listening to Senada\" with the title, artist, cover, a progress bar and a button that opens the song. Needs the Discord app on this computer.")
                      : I18n.t("Not available in this version of Senada.")
                NSwitch {
                    enabled: discord.available
                    checked: discord.enabled
                    onToggled: discord.enabled = checked
                }
            }
            Divider {}
            SettingRow {
                label: I18n.t("While paused")
                hint: I18n.t("Keep showing the song while it is paused. Off: it disappears from your profile until you play again.")
                opacity: discord.enabled ? 1 : 0.5
                NSwitch {
                    enabled: discord.enabled
                    checked: discord.showPaused
                    onToggled: discord.showPaused = checked
                }
            }
            Divider {}
            SettingRow {
                visible: discord.available
                label: I18n.t("Status")
                hint: discordCol.statusText[discord.status] || ""
                Rectangle {
                    implicitWidth: 8; implicitHeight: 8; radius: 4
                    color: discord.status === "connected" ? Theme.ok
                         : discord.status === "off" ? Theme.dim : Theme.warn
                }
                NButton {
                    visible: discord.enabled && discord.status !== "connected"
                    text: I18n.t("Try again")
                    iconName: "refresh"
                    onClicked: discord.retry()
                }
            }
            Divider { visible: discord.available }
            Note {
                text: I18n.t("Others see the button; Discord does not show it on your own profile. Turning this off clears the status at once.")
            }
        }
    }

    Component {
        id: profilePage
        ColumnLayout {
            objectName: "page-profile"
            spacing: 0
            SettingRow {
                label: I18n.t("Display name")
                hint: I18n.t("Used for the greeting on Home.")
                NTextField {
                    Layout.preferredWidth: 220
                    implicitHeight: 36
                    text: session.displayName
                    onEditingFinished: session.displayName = text
                }
            }
            Divider {}
            Note {
                text: I18n.t("Senada needs no account. Music comes from YouTube Music; liked songs, playlists and history are stored on this device ({path}).", { path: session.libraryPath })
            }
        }
    }

    Component {
        id: libraryPage
        ColumnLayout {
            objectName: "page-library"
            spacing: 0
            SettingBlock {
                label: I18n.t("Import a playlist")
                hint: I18n.t("Paste a link to a public (or unlisted) playlist or album from Spotify, Apple Music, Deezer, TIDAL, SoundCloud or YouTube Music. No login needed; each song is matched on YouTube Music.")
                      + " " + I18n.t("Paste the same link again later to add the songs that are new in it.")
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    NTextField {
                        id: importField
                        Layout.fillWidth: true
                        implicitHeight: 38
                        placeholderText: "open.spotify.com/playlist/…  ·  music.youtube.com/playlist?list=…"
                        onAccepted: if (text.trim()) { library.importLink(text.trim()); text = "" }
                    }
                    NButton {
                        text: I18n.t("Import")
                        iconName: "download"
                        enabled: importField.text.trim().length > 0
                        onClicked: { library.importLink(importField.text.trim()); importField.text = "" }
                    }
                }
            }
            Divider {}
            SettingBlock {
                label: I18n.t("Music folders")
                hint: (localfiles.folders.length
                       ? I18n.n("{n} song found. ", "{n} songs found. ", localfiles.count)
                       : "")
                      + I18n.t("The music files in these folders play in Senada next to YouTube Music, under Your Library → Local files.")
                      + (localfiles.readsTags ? "" : " " + I18n.t("Titles come from the file names (install mutagen to read the tags)."))
                Repeater {
                    model: localfiles.folders
                    delegate: RowLayout {
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: 10
                        Icon { glyph: "library"; size: 16; color: Theme.dim }
                        Label { Layout.fillWidth: true; text: modelData; elide: Text.ElideMiddle; font.pixelSize: 13 }
                        IconButton { iconName: "close"; size: 14; tint: Theme.dim; tip: I18n.t("Remove"); onClicked: localfiles.removeFolder(modelData) }
                    }
                }
                RowLayout {
                    spacing: 10
                    NButton { text: I18n.t("Add folder…"); iconName: "add"; onClicked: musicFolder.open() }
                    NButton {
                        visible: localfiles.folders.length > 0
                        text: localfiles.scanning ? I18n.t("Looking for songs…") : I18n.t("Scan again")
                        enabled: !localfiles.scanning
                        onClicked: localfiles.rescan()
                    }
                }
            }
            Dialogs.FolderDialog {
                id: musicFolder
                title: I18n.t("Add a music folder")
                onAccepted: localfiles.addFolder(selectedFolder)
            }
        }
    }

    Component {
        id: storagePage
        ColumnLayout {
            id: storage
            objectName: "page-storage"
            spacing: 10
            readonly property real cacheBytes: cacheRow.phase === "idle" ? images.sizeBytes : cacheRow.shownBytes
            readonly property real totalBytes: downloads.sizeBytes + cacheBytes
            readonly property string cacheSize: formatSize(cacheBytes)
            readonly property color cacheColor: Theme.alpha(Theme.text, 0.38)

            // Same units as human_size() in senada/downloads.py.
            function formatSize(n) {
                for (const unit of ["B", "KB", "MB"]) {
                    if (n < 1024)
                        return unit === "MB" ? n.toFixed(1) + " MB" : Math.round(n) + " " + unit
                    n /= 1024
                }
                return n.toFixed(2) + " GB"
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 6
                Label {
                    text: I18n.t("Total used")
                    color: Theme.dim
                    font.pixelSize: 13
                }
                Label {
                    objectName: "storageTotal"
                    text: storage.formatSize(storage.totalBytes)
                    font.pixelSize: 34
                    font.weight: Font.Bold
                    font.features: { "tnum": 1 }
                }
            }
            Rectangle {
                Layout.fillWidth: true
                implicitHeight: 8
                radius: 4
                color: storage.totalBytes > 0 ? storage.cacheColor : Theme.pressed
                Rectangle {
                    width: storage.totalBytes > 0 ? parent.width * downloads.sizeBytes / storage.totalBytes : 0
                    height: parent.height
                    radius: parent.radius
                    color: Theme.primary
                }
            }
            RowLayout {
                Layout.alignment: Qt.AlignLeft
                spacing: 20
                StorageLegend {
                    swatch: Theme.primary
                    text: I18n.t("Downloads") + "  " + downloads.sizeText
                }
                StorageLegend {
                    swatch: storage.cacheColor
                    text: I18n.t("Cache") + "  " + storage.cacheSize
                }
            }
            Label {
                Layout.topMargin: 12
                text: I18n.t("Downloads")
                font.pixelSize: 16
                font.weight: Font.Bold
            }
            Pane {
                Layout.fillWidth: true
                padding: 16
                background: SettingsCard {}
                contentItem: SettingRow {
                    iconName: "download"
                    label: I18n.t("Offline songs")
                    hint: I18n.n("{n} song", "{n} songs", downloads.count) + " · " + I18n.t("plays without internet")
                    Pill { text: downloads.sizeText }
                    NButton {
                        text: I18n.t("Open folder")
                        ToolTip.visible: hovered
                        ToolTip.delay: 600
                        ToolTip.text: downloads.folderPath
                        onClicked: downloads.openFolder()
                    }
                }
            }
            Label {
                Layout.topMargin: 12
                text: I18n.t("Cache")
                font.pixelSize: 16
                font.weight: Font.Bold
            }
            Pane {
                Layout.fillWidth: true
                padding: 16
                background: SettingsCard {}
                contentItem: SettingRow {
                    id: cacheRow
                    objectName: "cacheRow"
                    property string phase: "idle"   // "spinning" while clearing, "celebrate" after
                    property real startBytes: 0
                    property real shownBytes: 0
                    property double spinSince: 0
                    function startClear() {
                        startBytes = images.sizeBytes
                        shownBytes = startBytes
                        spinSince = Date.now()
                        phase = "spinning"
                        images.clear()
                    }
                    function celebrate() {
                        phase = "celebrate"
                        const p = cacheVinyl.mapToItem(noteBurst, cacheVinyl.width / 2, cacheVinyl.height / 2)
                        cacheVinyl.pop()
                        noteBurst.play(p.x, p.y)
                        countDown.restart()
                    }
                    iconName: "album"
                    label: I18n.t("Saved covers")
                    hint: I18n.t("Artwork saved for quicker loading.")
                    Component.onCompleted: images.measure()
                    Connections {
                        target: images
                        function onCleared() {
                            if (cacheRow.phase !== "spinning")
                                return
                            // even a cache that empties at once gets to spin for a moment
                            celebrateTimer.interval = Math.max(0, 750 - (Date.now() - cacheRow.spinSince))
                            celebrateTimer.restart()
                        }
                    }
                    Timer { id: celebrateTimer; onTriggered: cacheRow.celebrate() }
                    NumberAnimation {
                        id: countDown
                        target: cacheRow
                        property: "shownBytes"
                        to: 0
                        duration: 650
                        easing.type: Easing.OutCubic
                    }
                    VinylSpinner {
                        id: cacheVinyl
                        objectName: "cacheVinyl"
                        visible: cacheRow.phase !== "idle"
                        spinning: cacheRow.phase === "spinning"
                        onPopped: cacheRow.phase = "idle"
                    }
                    Pill { text: storage.cacheSize }
                    NButton {
                        objectName: "clearCacheButton"
                        text: cacheRow.phase === "spinning" || images.busy ? I18n.t("Clearing…") : I18n.t("Clear cache…")
                        enabled: cacheRow.phase === "idle" && !images.busy
                        onClicked: clearCacheDialog.open()
                    }
                }
            }
            // the notes fly over the whole dialog, not only this page
            MusicNoteBurst {
                id: noteBurst
                objectName: "noteBurst"
                parent: dlg.parent   // the overlay (this page is made before it is in a window)
                anchors.fill: parent
                z: 10000
            }
            Popup {
                id: clearCacheDialog
                objectName: "clearCacheDialog"
                parent: Overlay.overlay
                anchors.centerIn: parent
                width: Math.min(440, parent ? parent.width - 48 : 440)
                modal: true
                focus: true
                padding: 24
                background: Rectangle { radius: 16; color: Theme.surface2; border.color: Theme.line }
                Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.45) }
                contentItem: ColumnLayout {
                    spacing: 16
                    Label {
                        text: I18n.t("Clear the cache?")
                        font.pixelSize: 20
                        font.weight: Font.Bold
                    }
                    Label {
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                        color: Theme.dim
                        text: I18n.t("Saved covers ({size}) are deleted and download again when you see them. Offline songs, your library and settings stay.",
                                     { size: images.sizeText })
                    }
                    RowLayout {
                        Layout.alignment: Qt.AlignRight
                        spacing: 8
                        NButton { text: I18n.t("Cancel"); onClicked: clearCacheDialog.close() }
                        NButton {
                            objectName: "confirmClearCache"
                            primary: true
                            text: I18n.t("Clear cache")
                            onClicked: { cacheRow.startClear(); clearCacheDialog.close() }
                        }
                    }
                }
            }
        }
    }

    Component {
        id: backupPage
        ColumnLayout {
            objectName: "page-backup"
            spacing: 0
            SettingRow {
                label: I18n.t("Backup")
                hint: I18n.t("Liked songs, playlists, saved albums and artists, history and settings in one file, to keep safe or to move to another computer. Offline songs are not in it.")
                NButton {
                    text: I18n.t("Back up…")
                    onClicked: saveBackup.open()
                }
                NButton {
                    text: I18n.t("Restore…")
                    onClicked: openBackup.open()
                }
            }
            SettingRow {
                Layout.topMargin: dlg.followGap
                label: I18n.t("Automatic backups")
                hint: I18n.t("Once a week, and before every restore, Senada keeps a copy of your library (the last 5).")
                NButton {
                    text: I18n.t("Open folder")
                    onClicked: backup.openAutoFolder()
                }
            }
            Dialogs.FileDialog {
                id: saveBackup
                title: I18n.t("Back up")
                fileMode: Dialogs.FileDialog.SaveFile
                nameFilters: [I18n.t("Senada backup") + " (*.json)"]
                defaultSuffix: "json"
                currentFolder: backup.suggestedFolder
                selectedFile: backup.suggestedFolder + "/" + backup.suggestedName
                onAccepted: backup.exportTo(selectedFile)
            }
            Dialogs.FileDialog {
                id: openBackup
                title: I18n.t("Restore a backup")
                fileMode: Dialogs.FileDialog.OpenFile
                nameFilters: [I18n.t("Senada backup") + " (*.json)"]
                currentFolder: backup.suggestedFolder
                onAccepted: restoreDialog.openFor(selectedFile)
            }
            RestoreDialog { id: restoreDialog }
        }
    }

    Component {
        id: updatesPage
        ColumnLayout {
            id: updates
            objectName: "page-updates"
            readonly property var info: updater.versionInfo
            spacing: 0

            // ---- the version on this device
            Rectangle {
                Layout.fillWidth: true
                Layout.topMargin: 10
                Layout.bottomMargin: 8
                implicitHeight: here.implicitHeight + 36
                radius: 14
                color: Theme.accented ? Theme.alpha(Theme.primary, Theme.dark ? 0.09 : 0.07) : Theme.subtle
                border.color: Theme.accented ? Theme.alpha(Theme.primary, 0.35) : Theme.line
                ColumnLayout {
                    id: here
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 18
                    spacing: 12
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 14
                        LogoMark { size: 44; colors: Theme.accentColors(Theme.accentInfo) }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2
                            Label {
                                text: I18n.t("On this device")
                                color: Theme.dim
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                            }
                            RowLayout {
                                spacing: 8
                                Label { text: "Senada " + updates.info.version; font.pixelSize: 22; font.weight: Font.Black }
                                Pill {
                                    visible: updates.info.ahead > 0
                                    text: I18n.n("+{n} change", "+{n} changes", updates.info.ahead)
                                }
                            }
                        }
                    }
                    Label {
                        Layout.fillWidth: true
                        text: updates.info.summary
                        wrapMode: Text.WordWrap
                        font.pixelSize: 13
                    }
                    GridLayout {
                        Layout.fillWidth: true
                        columns: 2
                        columnSpacing: 18
                        rowSpacing: 6
                        Repeater {
                            model: [
                                { k: I18n.t("Installed from"), v: updates.info.source },
                                { k: I18n.t("Commit"), v: updates.info.commit },
                                { k: I18n.t("Latest change"), v: updates.info.commitMessage },
                                { k: I18n.t("Update status"), v: updater.statusText },
                                { k: I18n.t("Last checked"), v: updater.lastChecked },
                                { k: I18n.t("System"), v: updates.info.system }
                            ].filter(r => r.v)
                            delegate: Item {
                                id: cell
                                required property var modelData
                                required property int index
                                Layout.columnSpan: 2
                                Layout.fillWidth: true
                                implicitHeight: Math.max(kLabel.implicitHeight, vLabel.implicitHeight)
                                Label {
                                    id: kLabel
                                    width: 130
                                    text: cell.modelData.k
                                    color: Theme.dim
                                    font.pixelSize: 12
                                }
                                Label {
                                    id: vLabel
                                    x: 148
                                    width: cell.width - x
                                    text: cell.modelData.v
                                    font.pixelSize: 12
                                    wrapMode: Text.WordWrap
                                }
                            }
                        }
                    }
                    RowLayout {
                        spacing: 10
                        NButton {
                            objectName: "checkForUpdatesButton"
                            text: updater.checking ? I18n.t("Checking…") : I18n.t("Check for updates")
                            iconName: "refresh"
                            enabled: !updater.checking && !updater.updating
                            onClicked: updater.check(false)
                        }
                        NButton {
                            objectName: "applyUpdateButton"
                            visible: !updater.releaseMode || updater.updateAvailable || updater.updating
                            text: updater.updating ? I18n.t("Updating…")
                                  : updater.updateAvailable ? I18n.t("Update & restart") : I18n.t("Sync again")
                            iconName: "download"
                            primary: updater.updateAvailable
                            enabled: !updater.updating && !updater.checking
                            onClicked: updater.applyUpdate()
                        }
                    }
                }
            }

            Rectangle {
                objectName: "availableUpdateNotes"
                visible: updater.updateAvailable && updater.changelog !== ""
                Layout.fillWidth: true
                Layout.topMargin: 4
                implicitHeight: updateNotes.implicitHeight + 24
                radius: 10
                color: Theme.subtle
                border.color: Theme.line
                ColumnLayout {
                    id: updateNotes
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 12
                    spacing: 6
                    Label {
                        text: I18n.t("Changes in this update")
                        font.pixelSize: 14
                        font.weight: Font.DemiBold
                    }
                    Label {
                        Layout.fillWidth: true
                        text: updater.changelog
                        textFormat: Text.PlainText
                        font.family: Theme.mono
                        font.pixelSize: 12
                        wrapMode: Text.Wrap
                    }
                }
            }

            // ---- what changed in each version
            Label {
                objectName: "versionHistoryHeading"
                Layout.topMargin: 18
                Layout.bottomMargin: 4
                text: I18n.t("Version history")
                font.pixelSize: 16
                font.weight: Font.Bold
            }
            Repeater {
                model: updater.history
                ColumnLayout {
                    id: rel
                    required property var modelData
                    required property int index
                    readonly property bool upcoming: modelData.version === "next"
                    readonly property bool installed: upcoming || (modelData.version === updates.info.version && updates.info.ahead <= 0)
                    Layout.fillWidth: true
                    spacing: 8
                    Divider { visible: rel.index > 0; Layout.topMargin: 6; Layout.bottomMargin: 6 }
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.topMargin: rel.index > 0 ? 0 : 8
                        spacing: 8
                        Label {
                            text: rel.upcoming ? I18n.t("Not released yet") : "Senada " + rel.modelData.version
                            font.pixelSize: 15
                            font.weight: Font.Bold
                        }
                        Pill { visible: rel.installed; text: I18n.t("On this device") }
                        Pill {
                            visible: !rel.upcoming && rel.modelData.version === updates.info.version && updates.info.ahead > 0
                            text: I18n.t("Latest release")
                        }
                        Item { Layout.fillWidth: true }
                        Label { text: rel.modelData.date; color: Theme.dim; font.pixelSize: 12 }
                    }
                    Label {
                        visible: rel.upcoming
                        Layout.fillWidth: true
                        text: I18n.t("Already on this device; everyone else gets it with the next release.")
                        color: Theme.dim
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                    }
                    Label {
                        visible: rel.modelData.new.length > 0
                        Layout.topMargin: 2
                        text: I18n.t("New").toUpperCase()
                        color: Theme.faint
                        font.pixelSize: 11
                        font.weight: Font.Bold
                        font.letterSpacing: 0.6
                    }
                    Repeater {
                        model: rel.modelData.new
                        Bullet { required property string modelData; text: modelData }
                    }
                    Label {
                        visible: rel.modelData.fixed.length > 0
                        Layout.topMargin: 2
                        text: I18n.t("Fixes").toUpperCase()
                        color: Theme.faint
                        font.pixelSize: 11
                        font.weight: Font.Bold
                        font.letterSpacing: 0.6
                    }
                    Repeater {
                        model: rel.modelData.fixed
                        Bullet { required property string modelData; text: modelData }
                    }
                }
            }
        }
    }

    Component {
        id: aboutPage
        ColumnLayout {
            spacing: 0
            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 14
                Layout.bottomMargin: 18
                spacing: 16
                LogoMark {
                    size: 52
                    colors: Theme.accentColors(Theme.accentInfo)
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Label { text: "Senada " + updater.versionInfo.version; font.pixelSize: 22; font.weight: Font.Black }
                    Label {
                        Layout.fillWidth: true
                        text: updater.versionInfo.summary
                        color: Theme.dim
                        font.pixelSize: 13
                        wrapMode: Text.WordWrap
                    }
                    LinkLabel {
                        objectName: "aboutWhatsNewLink"
                        text: I18n.t("See what's new")
                        font.pixelSize: 13
                        onClicked: dlg.section = "updates"
                    }
                }
            }
            Divider {}
            Note {
                text: I18n.t("Senada plays music without Spotify Premium and without ads, using a local MPV backend and a YouTube Music resolver.")
            }
            Divider {}
            SettingRow {
                label: I18n.t("License")
                hint: "GNU GPL v3"
            }
            Divider {}
            SettingRow {
                label: I18n.t("Logs")
                hint: I18n.t("If music does not play or something else goes wrong, these files show what happened. Attach them when you report a problem.")
                      + "\n" + session.logPath
                NButton {
                    text: I18n.t("Open folder")
                    iconName: "library"
                    onClicked: session.openLogFolder()
                }
            }
        }
    }
}
