import QtQuick
import QtQuick.Controls

Item {
    id: footer
    property color tint: Theme.dim
    property color highlightTint: Theme.primary
    property color sourceHoverTint: Theme.text
    property color hoverFill: Theme.hover
    property int fontSize: 12
    property int minimumHeight: 0
    property bool showKaraoke: false

    readonly property bool hasSource: lyrics.status !== "idle"
    readonly property bool hasActions: lyrics.status === "ready"
    readonly property int gap: 6
    readonly property bool stacked: hasActions && sourceButton.implicitWidth + gap + actions.implicitWidth > width
    implicitHeight: !hasSource ? 0 : Math.max(minimumHeight, stacked
                    ? sourceButton.implicitHeight + gap + actions.implicitHeight
                    : Math.max(sourceButton.implicitHeight, hasActions ? actions.implicitHeight : 0))

    LyricsSourceButton {
        id: sourceButton
        width: Math.max(0, Math.min(implicitWidth, footer.stacked || !footer.hasActions
                                   ? footer.width : footer.width - actions.implicitWidth - footer.gap))
        y: footer.stacked ? 0 : (footer.height - height) / 2
        visible: footer.hasSource
        tint: footer.tint
        hoverTint: footer.sourceHoverTint
        fontSize: footer.fontSize
    }

    Row {
        id: actions
        anchors.right: parent.right
        y: footer.stacked ? footer.height - height : (footer.height - height) / 2
        spacing: 4
        visible: footer.hasActions

        Row {
            visible: lyrics.synced
            anchors.verticalCenter: parent.verticalCenter
            spacing: 2
            IconButton {
                iconName: "previous"
                size: 13
                tint: footer.tint
                tip: I18n.t("Lyrics earlier (-0.5s)")
                onClicked: lyrics.adjustOffset(-500)
            }
            AbstractButton {
                implicitHeight: 24
                implicitWidth: Math.max(42, offsetLabel.implicitWidth + 10)
                anchors.verticalCenter: parent.verticalCenter
                hoverEnabled: true
                onClicked: lyrics.resetOffset()
                ToolTip.visible: hovered
                ToolTip.text: I18n.t("Reset lyrics timing")
                background: Rectangle {
                    radius: 12
                    color: parent.hovered ? footer.hoverFill : "transparent"
                }
                contentItem: Label {
                    id: offsetLabel
                    text: (lyrics.offset > 0 ? "+" : "") + (lyrics.offset / 1000).toFixed(1) + "s"
                    font.pixelSize: 11
                    color: lyrics.offset === 0 ? footer.tint : footer.highlightTint
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }
            IconButton {
                iconName: "next"
                size: 13
                tint: footer.tint
                tip: I18n.t("Lyrics later (+0.5s)")
                onClicked: lyrics.adjustOffset(500)
            }
        }
        IconButton {
            readonly property bool available: typeof effects !== "undefined" && effects !== null
            visible: footer.showKaraoke && available
            iconName: "mic"
            size: 16
            active: visible && effects.karaoke
            tint: footer.tint
            tip: active ? I18n.t("Bring the vocals back") : I18n.t("Karaoke: take the vocals out")
            onClicked: effects.toggleKaraoke()
        }
        IconButton {
            iconName: "share"
            size: 16
            tint: footer.tint
            tip: I18n.t("Share lyrics as a picture")
            onClicked: Nav.shareLyrics(-1)
        }
    }
}
