import QtQuick
import QtQuick.Window
import "../../qml"

// The desktop full view (DeskPlayer) on its own, with an Escape shortcut like the shell's
// (it closes the full view) to check the search field keeps Escape while it has text.
Window {
    id: window
    visible: true
    width: 1280
    height: 800
    color: "#000000"
    property int escapes: 0
    property bool orbitStyle: false

    Shortcut { sequence: "Escape"; onActivated: window.escapes += 1 }

    Loader {
        anchors.fill: parent
        sourceComponent: window.orbitStyle ? immersiveView : desktopView
    }
    Component {
        id: immersiveView
        ImmersivePlayer { open: true }
    }
    Component {
        id: desktopView
        DeskPlayer { objectName: "desk"; active: true }
    }
}
