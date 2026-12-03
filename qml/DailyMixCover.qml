import QtQuick
import QtQuick.Controls

// A Daily Mix's cover: four of its artists' covers in a grid (the first song's cover alone
// when there are fewer) with the mix's name on a badge in the corner.
Item {
    id: root
    property var covers: []
    property url fallback          // shown when the mix has no covers
    property int number: 1
    property real radius: 10
    readonly property bool grid: covers.length >= 4
    readonly property real gap: Math.max(2, Math.round(width * 0.012))

    Cover {
        anchors.fill: parent
        visible: !root.grid
        radius: root.radius
        source: root.covers.length > 0 ? root.covers[0] : root.fallback
        fallbackIcon: "note"
    }
    Grid {
        anchors.fill: parent
        visible: root.grid
        columns: 2
        spacing: root.gap
        Repeater {
            model: root.grid ? root.covers.slice(0, 4) : []
            Cover {
                required property var modelData
                width: (root.width - root.gap) / 2
                height: (root.height - root.gap) / 2
                radius: root.radius * 0.6
                source: modelData
                fallbackIcon: "note"
            }
        }
    }
    Rectangle {
        anchors.left: parent.left
        anchors.bottom: parent.bottom
        anchors.margins: Math.max(6, Math.round(root.width * 0.045))
        width: badge.implicitWidth + height
        height: badge.implicitHeight + Math.max(6, Math.round(root.width * 0.03))
        radius: height / 2
        color: Theme.primary
        border.color: Qt.rgba(0, 0, 0, 0.18)
        Label {
            id: badge
            anchors.centerIn: parent
            text: I18n.t("Daily Mix {n}", { n: root.number })
            color: Theme.primaryText
            font.pixelSize: Math.max(11, Math.min(18, Math.round(root.width * 0.07)))
            font.weight: Font.Bold
        }
    }
}
