import QtQuick
import QtQuick.Controls

ApplicationWindow {
    id: win
    width: 1280
    height: 800
    minimumWidth: 900
    minimumHeight: 600
    // shown in Component.onCompleted: maximized from the start (no normal-size flash first),
    // or at its normal size if that is how it was left
    title: player.state.hasTrack ? player.state.name + " • " + player.state.artists : "Senada"
    // see-through only in the "Transparan" glass mode (the compositor / Windows acrylic shows behind)
    color: Theme.glassMode === "desktop" ? "transparent" : Theme.bgSolid

    // light / dark follows the system unless chosen in Settings
    Binding { target: Theme; property: "mode"; value: session.themeMode }
    Binding { target: Theme; property: "accentName"; value: session.accentColor }
    Binding { target: Theme; property: "accentStrength"; value: session.accentStrength }
    Binding { target: Theme; property: "glassMode"; value: session.glassMode }
    Binding { target: Theme; property: "glassOpacity"; value: session.glassOpacity }
    Binding { target: Theme; property: "lyricsSize"; value: session.lyricsSize }
    Binding { target: Theme; property: "lyricsFont"; value: session.lyricsFont }
    Binding { target: Theme; property: "lyricsAlign"; value: session.lyricsAlign }
    Binding { target: Theme; property: "lyricsHighlight"; value: session.lyricsHighlight }
    Binding { target: Theme; property: "lyricsWord"; value: session.lyricsWord }
    Binding { target: Theme; property: "lyricsMotion"; value: session.lyricsMotion }
    Binding { target: Theme; property: "lyricsDepth"; value: session.lyricsDepth }
    Binding { target: Theme; property: "lyricsInterlude"; value: session.lyricsInterlude }
    Binding { target: I18n; property: "table"; value: session.translations }
    Binding { target: I18n; property: "lang"; value: session.language }

    palette {
        window: Theme.bgSolid
        windowText: Theme.text
        text: Theme.text
        base: Theme.surface2
        alternateBase: Theme.surface3
        button: Theme.surface2
        buttonText: Theme.text
        highlight: Theme.primary
        highlightedText: Theme.primaryText
        placeholderText: Theme.faint
        toolTipBase: Theme.surface2
        toolTipText: Theme.text
        light: Theme.surface3
        midlight: Theme.surface3
        mid: Theme.surface2
        dark: Theme.surface
        shadow: "#000000"
    }

    // album-art colour for the immersive player, eased so it doesn't flash between tracks
    property color liveAccent: player.accent
    Behavior on liveAccent { ColorAnimation { duration: 900; easing.type: Easing.InOutQuad } }
    Binding { target: Theme; property: "accent"; value: win.liveAccent }

    // full-rate position updates only while someone can look at them: the focused window or
    // the mini player (it shows the ring, the time and the lyrics)
    readonly property bool watched: active || miniMode
    onWatchedChanged: player.setFastPolling(watched)
    Component.onCompleted: {
        player.setFastPolling(watched)
        if (session.windowMaximized) win.showMaximized()
        else win.show()
    }

    // ---- mini player ("dynamic island") while minimized ----------------------------------
    property bool miniMode: false
    property bool miniExpanded: false
    property bool wasMaximized: false
    readonly property bool hidesToMini: Qt.platform.pluginName.indexOf("wayland") === 0

    // Wayland compositors seldom minimize (Hyprland never does) and never say so, so there
    // the button and Ctrl+M hide the window instead
    function enterMiniPlayer() {
        if (!player.state.hasTrack)
            return
        miniMode = true
        if (hidesToMini) win.hide()
        else session.minimize(win)  // (stays maximized for the taskbar and Alt+Tab)
    }
    function leaveMiniPlayer() {
        miniMode = false
        if (win.wasMaximized) win.showMaximized()
        else win.showNormal()
        win.raise()
        win.requestActivate()
    }
    onVisibilityChanged: {
        if (visibility === Window.Minimized) {
            if (session.miniPlayer && player.state.hasTrack)
                miniMode = true
        } else if (visibility !== Window.Hidden) {
            miniMode = false
            wasMaximized = visibility === Window.Maximized
            // remembered for the next start (full screen is not a state to open in)
            if (visibility !== Window.FullScreen && session.windowMaximized !== wasMaximized)
                session.windowMaximized = wasMaximized
        }
    }
    // with the tray icon, closing the window leaves Senada playing in the tray (Ctrl+Q or the
    // tray menu quit); a desktop without a tray keeps the usual close
    onClosing: (close) => {
        miniMode = false
        if (tray.shown && session.closeToTray && !session.quitting) {
            close.accepted = false
            win.hide()
            if (!session.trayHintShown) {
                session.trayHintShown = true
                tray.item.showMessage("Senada", I18n.t("Senada keeps playing in the tray. Right-click the icon to quit."))
            }
        }
    }
    function showFromTray() {
        if (win.visible && win.visibility !== Window.Minimized && !miniMode) {
            win.raise()
            win.requestActivate()
        } else {
            leaveMiniPlayer()
        }
    }
    Connections {
        target: session
        function onShowRequested() { win.showFromTray() }
    }

    // ---- system tray (qml/TrayIcon.qml) -------------------------------------------------------
    Loader {
        id: tray
        source: "TrayIcon.qml"
        readonly property bool shown: status === Loader.Ready && item.shown
    }
    Connections {
        target: tray.item
        ignoreUnknownSignals: true
        function onShowWindow() { win.showFromTray() }
    }
    Loader {
        active: win.miniMode
        onLoaded: {
            item.expanded = win.miniExpanded
            item.place(win.screen)
            item.show()
        }
        sourceComponent: MiniPlayer {
            onExpandedChanged: win.miniExpanded = expanded
            onRestore: win.leaveMiniPlayer()
            // A compositor close restores the main window and releases the mini player.
            onVisibleChanged: if (!visible && win.miniMode) win.leaveMiniPlayer()
        }
    }

    // no account needed: the app opens straight into the library
    AppShell { anchors.fill: parent }

    Connections {
        target: session
        function onToast(msg) { toast.show(msg) }
    }
    Toast { id: toast }
}
