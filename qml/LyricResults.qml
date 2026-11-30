import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Search → Lyrics (senada/lyric_search.py): the songs with the words typed, each with the line
// they are in (the words found stand out) and the line next to it. A click plays the song from
// just before that line when the lyrics are synced. Songs found only by their lyrics are matched
// to YouTube Music once they scroll into view (viewTop / viewHeight: the visible part of this
// item, in its own coordinates); until then their row shows what the lyrics know of them.
Column {
    id: root
    property real viewTop: 0
    property real viewHeight: 100000
    readonly property var hits: lyricSearch.results || []
    readonly property var matches: lyricSearch.matches || ({})
    readonly property string status: lyricSearch.status
    signal played()
    spacing: 10

    function escaped(text) {
        return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    }
    // a line with the words that were found in bold, brighter than the rest of it
    function marked(segments, ink) {
        let out = ""
        for (const s of segments || [])
            out += s.hit ? "<b><font color=\"" + ink + "\">" + escaped(s.text) + "</font></b>" : escaped(s.text)
        return out
    }
    function originLabel(origin) {
        return origin === "file" ? I18n.t("Local file")
             : origin === "download" ? I18n.t("Offline song")
             : origin === "recent" ? I18n.t("Played lately")
             : origin === "lrclib" ? "LRCLIB"
             : origin === "netease" ? "NetEase"
             : origin === "ytmusic" ? "YouTube Music" : ""
    }
    function play(hit) {
        root.played()
        lyricSearch.play(hit.key)
    }

    RowLayout {
        width: parent.width
        spacing: 10
        Label {
            text: I18n.t("Songs with these words")
            font.pixelSize: 18
            font.weight: Font.Bold
        }
        BusyIndicator {
            running: root.status === "loading"
            visible: running
            implicitWidth: 24; implicitHeight: 24
        }
        Item { Layout.fillWidth: true }
    }

    // how the search is going, or why there is nothing to show
    Column {
        width: parent.width
        spacing: 4
        visible: root.hits.length === 0 || lyricSearch.offline
        Label {
            width: parent.width
            wrapMode: Text.WordWrap
            font.pixelSize: 15
            color: root.hits.length > 0 ? Theme.dim : Theme.text
            text: root.hits.length > 0 ? I18n.t("Offline — showing lyrics already on this computer")
                : root.status === "loading" ? I18n.t("Looking through lyrics…")
                : root.status === "short" ? I18n.t("Type a few words from the song.")
                : root.status === "error" ? I18n.t("Could not search the lyrics online. Check your internet connection.")
                : root.status === "ready" ? I18n.t("No song found with these words.") : ""
        }
        Label {
            width: parent.width
            visible: root.hits.length === 0 && root.status !== "loading"
            wrapMode: Text.WordWrap
            font.pixelSize: 13
            color: Theme.dim
            text: root.status === "ready" ? I18n.t("Try another line you remember, or fewer words.")
                : I18n.t("Lyrics on this computer are searched first. The words are also looked up on LRCLIB, NetEase and YouTube Music.")
        }
    }

    Column {
        id: list
        width: parent.width
        spacing: 2
        Repeater {
            model: root.hits
            Item {
                id: hit
                required property var modelData
                required property int index
                readonly property var match: root.matches[modelData.key] || ({})
                readonly property var track: match.track || modelData.track || ({})
                readonly property bool ready: !!track.uri
                readonly property bool onScreen: list.y + y < root.viewTop + root.viewHeight
                                                 && list.y + y + height > root.viewTop
                readonly property color ink: Theme.text
                width: list.width
                height: body.implicitHeight + 6

                function lookUp() {
                    if (onScreen && !ready && !match.missing && !match.resolving)
                        lyricSearch.resolve(modelData.key)
                }
                onOnScreenChanged: lookUp()
                Component.onCompleted: lookUp()

                Column {
                    id: body
                    width: parent.width
                    Item {
                        width: parent.width
                        height: row.height
                        TrackRow {
                            id: row
                            width: parent.width
                            enabled: hit.ready
                            // until it is matched: what the lyrics say about the song
                            track: hit.ready ? hit.track : ({ name: hit.modelData.name, artists: hit.modelData.artists,
                                                              album: hit.modelData.album, durationMs: hit.modelData.durationMs })
                            onPlay: root.play(hit.modelData)
                        }
                        MouseArea {  // not matched yet: a click finds it on YouTube Music and plays it
                            anchors.fill: parent
                            visible: !hit.ready
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.play(hit.modelData)
                        }
                    }

                    // the line found, with the next one (or the one before it)
                    Item {
                        x: 68
                        width: parent.width - x - 16
                        height: snippet.implicitHeight
                        Rectangle {
                            width: 2
                            height: parent.height
                            radius: 1
                            color: Theme.accented ? Theme.alpha(Theme.primary, 0.7) : Theme.lineStrong
                        }
                        Column {
                            id: snippet
                            x: 12
                            width: parent.width - 12
                            spacing: 2
                            Label {
                                visible: !hit.modelData.contextAfter && !!hit.modelData.context
                                width: parent.width
                                wrapMode: Text.WordWrap
                                textFormat: Text.StyledText
                                text: root.marked(hit.modelData.contextSegments, hit.ink)
                                font.pixelSize: 13
                                color: Theme.faint
                            }
                            Label {
                                width: parent.width
                                wrapMode: Text.WordWrap
                                textFormat: Text.StyledText
                                text: root.marked(hit.modelData.lineSegments, hit.ink)
                                font.pixelSize: 14
                                color: Theme.dim
                            }
                            Label {
                                visible: hit.modelData.contextAfter && !!hit.modelData.context
                                width: parent.width
                                wrapMode: Text.WordWrap
                                textFormat: Text.StyledText
                                text: root.marked(hit.modelData.contextSegments, hit.ink)
                                font.pixelSize: 13
                                color: Theme.faint
                            }
                            Row {
                                topPadding: 4
                                spacing: 8
                                Label {
                                    visible: (hit.match.startMs || 0) > 0
                                    text: I18n.t("Plays from {time}", { time: Theme.fmt(hit.match.startMs || 0) })
                                    font.pixelSize: 12
                                    font.features: { "tnum": 1 }
                                    color: Theme.accented ? Theme.accentInk : Theme.text
                                }
                                Label {
                                    text: hit.match.resolving ? I18n.t("Finding it on YouTube Music…")
                                        : hit.match.missing ? I18n.t("Not on YouTube Music")
                                        : root.originLabel(hit.modelData.origin)
                                    font.pixelSize: 12
                                    color: hit.match.missing ? Theme.warn : Theme.faint
                                }
                            }
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.play(hit.modelData)
                        }
                    }
                }
            }
        }
    }
}
