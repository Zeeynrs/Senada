import QtQuick
import QtQuick.Controls

// The sung line in the mini player (MiniPlayer.qml, IslandNotch.qml): when it changes, the old
// line slides up and away and the new one comes in from below.
Item {
    id: tk
    property string text
    property int fontSize: 13
    property int alignment: Text.AlignLeft
    clip: true
    onTextChanged: {
        slide.complete()
        outgoing.text = incoming.text
        incoming.text = tk.text
        slide.start()
    }
    component Line: Label {
        width: tk.width
        height: tk.height
        verticalAlignment: Text.AlignVCenter
        horizontalAlignment: tk.alignment
        elide: Text.ElideRight
        color: "#ffffff"
        font.pixelSize: tk.fontSize
        font.weight: Font.DemiBold
    }
    Line { id: outgoing; opacity: 0 }
    Line {
        id: incoming
        Component.onCompleted: text = tk.text
    }
    ParallelAnimation {
        id: slide
        NumberAnimation { target: outgoing; property: "y"; from: 0; to: -tk.height; duration: 320; easing.type: Easing.InCubic }
        NumberAnimation { target: outgoing; property: "opacity"; from: 1; to: 0; duration: 260 }
        NumberAnimation { target: incoming; property: "y"; from: tk.height; to: 0; duration: 380; easing.type: Easing.OutCubic }
        NumberAnimation { target: incoming; property: "opacity"; from: 0; to: 1; duration: 380 }
    }
}
