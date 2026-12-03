"""The Desktop full view style: it can be chosen and kept, and its clock, queue, cover flow,
glowing frame, background (blurred cover or music video) and search work (qml/DeskPlayer.qml). Run: python -m unittest discover tests"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    import PySide6
    from PySide6.QtCore import QObject, Signal
except ImportError:  # pragma: no cover - the QML checks need Qt
    PySide6 = None

SCRIPT = r'''
import sys
import time
from PySide6.QtCore import Property, QCoreApplication, QEvent, QMetaObject, QObject, QPoint, QPointF, QTimer, Qt, Q_ARG, Q_RETURN_ARG, Signal, Slot
from PySide6.QtGui import QGuiApplication, QVector3D, QWheelEvent
from PySide6.QtQml import QQmlApplicationEngine, QQmlProperty
from PySide6.QtQuick import QQuickItem, QQuickWindow  # noqa: F401
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest

def song(n):
    return {"uri": f"yt:track:s{n}", "name": f"Song {n}", "artists": "Artist", "durationMs": 180000}

class Player(QObject):
    queueChanged = Signal()
    stateChanged = Signal()
    trackChanged = Signal()
    positionChanged = Signal()
    def __init__(self):
        super().__init__()
        self.started, self.skips, self.backs, self.moves = [], [], [], []
        self.toggles = 0
        self.current_uri = "yt:track:now"
        self.artist_id = ""
        self.contexts, self.seeks, self.volumes = [], [], []
        self._queue = [song(n) for n in range(1, 4)]
        self._autoplay = False
        self._sleep = Sleep()
    autoplayChanged = Signal()
    @Property("QVariantList", notify=queueChanged)
    def queue(self): return list(self._queue)
    @Property(bool, notify=autoplayChanged)
    def autoplay(self): return self._autoplay
    @Slot(bool)
    def setAutoplay(self, on):
        self._autoplay = on
        self.autoplayChanged.emit()
    @Slot(int, int)
    def moveInQueue(self, a, b):
        self.moves.append((a, b))
        self._queue.insert(b, self._queue.pop(a))
        self.queueChanged.emit()
    @Property("QVariantList", notify=queueChanged)
    def played(self): return [song(n) for n in (20, 21, 22)]
    @Property(QObject, constant=True)
    def sleep(self): return self._sleep
    @Property("QVariantMap", notify=stateChanged)
    def state(self):
        return {"uri": self.current_uri, "name": "Now Song", "artists": "Now Artist", "album": "Now Album",
                "isPlaying": True, "hasTrack": True, "durationMs": 200000, "volume": 70,
                "artistId": self.artist_id}
    @Property(int, notify=positionChanged)
    def position(self): return 30000
    @Slot()
    def refreshQueue(self): self.queueChanged.emit()
    @Slot(int)
    def skip(self, n): self.skips.append(n)
    @Slot(int)
    def back(self, n): self.backs.append(n)
    @Slot("QVariantList", int)
    def playUris(self, uris, index): self.started.append((list(uris), index))
    @Slot(str, str)
    def playContext(self, uri, offset): self.contexts.append(uri)
    @Slot()
    def togglePlay(self): self.toggles += 1
    @Slot(int)
    def seek(self, ms): self.seeks.append(ms)
    @Slot(int)
    def setVolume(self, v): self.volumes.append(v)

class Library(QObject):
    searchFinished = Signal(str, "QVariantMap")
    loaded = Signal(str, "QVariantMap")
    def __init__(self):
        super().__init__()
        self.queries = []
        self.pages = []
    @Slot(str, str)
    def load(self, kind, ident): self.pages.append((kind, ident))
    @Slot(str)
    def search(self, q):
        self.queries.append(q)
        found = {"tracks": [song(7), song(8)], "localTracks": [song(5)]}
        QTimer.singleShot(0, lambda: self.searchFinished.emit(q, found))

class Sleep(QObject):
    changed = Signal()
    @Property(str, notify=changed)
    def mode(self): return "off"
    @Property(float, notify=changed)
    def endsAt(self): return 0.0

def fixed(value):
    return Property("QVariant", lambda self: value, constant=True)

class Lyrics(QObject):
    """No lyrics for the song."""
    status = fixed("none")
    lines = fixed([])
    synced = fixed(False)
    current = fixed(-1)
    position = fixed(0)
    offset = fixed(0)
    source = fixed("")
    sourceName = fixed("")
    sources = fixed([])
    offline = fixed(False)

class Session(QObject):
    changed = Signal()
    immersiveStyle = fixed("orbit")
    def __init__(self):
        super().__init__()
        self._glow = True
    @Property(str, notify=changed)
    def seekStyle(self): return "line"
    _queue_pos = []
    def _get_queue_pos(self): return self._queue_pos
    def _set_queue_pos(self, pos):
        self._queue_pos = list(pos)
        self.changed.emit()
    deskQueuePos = Property("QVariantList", _get_queue_pos, _set_queue_pos, notify=changed)
    _lyrics_pos = []
    def _get_lyrics_pos(self): return self._lyrics_pos
    def _set_lyrics_pos(self, pos):
        self._lyrics_pos = list(pos)
        self.changed.emit()
    deskLyricsPos = Property("QVariantList", _get_lyrics_pos, _set_lyrics_pos, notify=changed)
    orbitQueuePos = fixed([])
    orbitLyricsPos = fixed([])
    _background = "cover"
    def _get_background(self): return self._background
    def _set_background(self, mode):
        self._background = mode
        self.changed.emit()
    deskBackground = Property(str, _get_background, _set_background, notify=changed)
    def _get_glow(self): return self._glow
    def _set_glow(self, on):
        self._glow = on
        self.changed.emit()
    deskGlow = Property(bool, _get_glow, _set_glow, notify=changed)

class Videos(QObject):
    found = Signal(str, str)
    def __init__(self):
        super().__init__()
        self.requests = []
        self.prefetch_enabled = False
        self.cached = {}
    @Slot("QVariantMap")
    def request(self, track):
        uri = track["uri"]
        self.requests.append(uri)
        if uri in self.cached:
            self.found.emit(uri, self.cached[uri])
    @Slot(bool)
    def setPrefetchEnabled(self, enabled): self.prefetch_enabled = enabled

class Effects(QObject):
    changed = Signal()
    @Property(bool, notify=changed)
    def karaoke(self): return False

QQuickStyle.setStyle("Basic")
app = QGuiApplication([])
engine = QQmlApplicationEngine()
# (kept in names: an object only the QML context holds is collected by Python and reads as null)
player, library, session, videos, lyrics, effects = Player(), Library(), Session(), Videos(), Lyrics(), Effects()
for name, obj in (("player", player), ("library", library), ("lyrics", lyrics),
                  ("session", session), ("effects", effects), ("videos", videos)):
    engine.rootContext().setContextProperty(name, obj)
orbit_test = len(sys.argv) > 2 and sys.argv[2] == "orbit"
engine.setInitialProperties({"orbitStyle": orbit_test})
problems = []
engine.warnings.connect(lambda ws: problems.extend(w.toString() for w in ws if "/Desk" in w.url().toString()
                                                   or "/Orbit" in w.url().toString()
                                                   or "Clock" in w.url().toString()))
engine.load(sys.argv[1])
assert engine.rootObjects(), "the desktop view failed to load"
window = engine.rootObjects()[0]

def find(name):
    found = window.findChild(QObject, name)
    assert found is not None, name
    return found

def wait_for(condition, message, timeout=4.0):
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, message
        QTest.qWait(20)

def visible_items(item):
    if item.isVisible():
        yield item
        for child in item.childItems():
            yield from visible_items(child)

def center(item, x=None):
    return item.mapToScene(QPointF(item.width() / 2 if x is None else x, item.height() / 2)).toPoint()

def double_click(point):
    for _ in range(2):
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, point, 15)
    QTest.qWait(50)

def wheel(point, delta=0, *, horizontal=False, pixels=0):
    angle = QPoint(delta, 0) if horizontal else QPoint(0, delta)
    pixel = QPoint(pixels, 0) if horizontal else QPoint(0, pixels)
    event = QWheelEvent(QPointF(point), QPointF(window.mapToGlobal(point)), pixel, angle,
                        Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
    QCoreApplication.sendEvent(window, event)

def flow_cards():
    return [card for card in find("deskFlow").childItems()
            if card.objectName() == "deskFlowCard" and card.isVisible()]

def center_card():
    return next(card for card in flow_cards() if card.scale() == 1)

def over_cover(point):
    return any(card.contains(card.mapFromScene(QPointF(point))) for card in flow_cards())

def drag_panel(panel, head, offset, dx, dy):
    start = center(head, offset)
    start_x, start_y = panel.x(), panel.y()
    flow = find("deskFlow")
    card = center_card()
    frame = next(item for item in card.childItems() if QQmlProperty(item, "border.width").isValid())
    def board_geometry():
        return (flow.position(), flow.size(), card.mapToScene(QPointF()), card.size(), card.scale(),
                QQmlProperty.read(frame, "border.width"), QQmlProperty.read(frame, "border.color"))
    board = board_geometry()
    crossed_cover = False
    QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, start)
    grip = head.mapFromScene(QPointF(start))
    for step in range(1, 7):
        pointer = start + QPoint(round(dx * step / 6), round(dy * step / 6))
        QTest.mouseMove(window, pointer, 20)
        if (pointer - start).manhattanLength() > 30:
            assert panel.z() < flow.z()
            actual = head.mapToScene(grip).toPoint()
            assert (actual - pointer).manhattanLength() <= 2, (actual, pointer)
            crossed_cover |= over_cover(actual)
        assert board_geometry() == board
    QTest.qWait(340)  # a turn during the drag would shift the heading away from the pointer
    actual = head.mapToScene(grip).toPoint()
    assert (actual - pointer).manhattanLength() <= 2, (actual, pointer)
    assert abs(panel.x() - start_x - dx) <= 1 and abs(panel.y() - start_y - dy) <= 1
    QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, pointer)
    QTest.qWait(340)
    assert panel.z() < flow.z()
    assert abs(panel.x() - start_x - dx) <= 1 and abs(panel.y() - start_y - dy) <= 1
    assert board_geometry() == board
    return crossed_cover

def verify():
    try:
        # the clock shows the time of day as a lock screen does in English: 12-hour, no leading zero
        shown = find("deskTime").property("text")
        def twelve(t):
            return f"{(t.tm_hour % 12) or 12}:{t.tm_min:02d}"
        assert shown in (twelve(time.localtime()), twelve(time.localtime(time.time() + 60))), shown

        # the queue on the left lists what comes next
        assert find("deskQueue").property("count") == 3

        # the songs in the queue can be dragged into another order, and clicked to play
        queue = find("deskQueue")
        def rows():
            # Walk only the ListView's contentItem and skip cache-buffer delegates
            # that are still incubating (0x0 geometry or unset modelData).
            out = []
            content = queue.property("contentItem")
            if content is None:
                return out
            for item in content.childItems():
                if item.objectName() != "deskQueueRow" or not item.isVisible() or item.height() <= 0:
                    continue
                track = item.property("track")
                if not isinstance(track, dict) or "name" not in track:
                    continue
                c = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
                out.append((track["name"], c.y(), c.x()))
            return sorted(out, key=lambda r: r[1])
        def row_named(name):
            wait_for(lambda: any(r[0] == name for r in rows()), f"queue row {name!r} not ready")
            return next(r for r in rows() if r[0] == name)
        def drag(x, y0, y1):
            QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, QPoint(int(x), int(y0)))
            for i in range(1, 13):
                QTest.mouseMove(window, QPoint(int(x), int(y0 + (y1 - y0) * i / 12)), 15)
            QTest.qWait(60)
            QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, QPoint(int(x), int(y1)), 15)
            QTest.qWait(250)
        wait_for(lambda: [r[0] for r in rows()] == ["Song 1", "Song 2", "Song 3"], "initial queue rows")
        before = rows()
        assert [r[0] for r in before] == ["Song 1", "Song 2", "Song 3"], before
        step = before[1][1] - before[0][1]
        drag(before[0][2], before[0][1], before[0][1] + 2 * step)
        assert player.moves == [(0, 2)], player.moves
        wait_for(lambda: [r[0] for r in rows()] == ["Song 2", "Song 3", "Song 1"], "reordered queue rows")
        assert [r[0] for r in rows()] == ["Song 2", "Song 3", "Song 1"], rows()
        # a small wobble is not a move; the rows are back in their places
        r = rows()[1]
        drag(r[2], r[1], r[1] + step * 0.3)
        assert len(player.moves) == 1, player.moves
        # (the shelf's tilt draws the rows a fraction of a pixel nearer or further apart by height)
        wait_for(lambda: all(abs((b[1] - a[1]) - step) < 1.5 for a, b in zip(rows(), rows()[1:])),
                 "rows did not settle after small drag")
        gaps = [b[1] - a[1] for a, b in zip(rows(), rows()[1:])]
        assert all(abs(g - step) < 1.5 for g in gaps), (gaps, step)
        r = rows()[1]
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, QPoint(int(r[2]), int(r[1])))
        wait_for(lambda: player.skips == [2], f"row click did not skip: {player.skips}")
        player.skips.clear()
        # The queue scrolls on exposed rows and gives the foreground album card its own clicks.
        shelf = find("deskShelf")
        short_h = shelf.height()
        player._queue = [song(n) for n in range(1, 25)]
        player.queueChanged.emit()

        # The reference is cropped. Measure the two panels from the middle card in the full view.
        desk = find("desk")
        window.resize(2560, 1377)
        wait_for(lambda: desk.width() == 2560 and desk.height() == 1377, "desk did not resize to 2560x1377")
        wait_for(lambda: find("deskSidePanel").height() == 816 and abs(queue.height() - (9 * 56 - 2)) <= 1,
                 (find("deskSidePanel").height(), queue.height()))
        card_top_left = center_card().mapToScene(QPointF())
        shelf_corner = shelf.mapToScene(QPointF(0, -10)) - card_top_left
        lyrics_grip = QPointF(center(find("deskLyricsHead"), 0)) - card_top_left
        assert (shelf_corner - QPointF(-803, -152)).manhattanLength() <= 10, shelf_corner
        assert (lyrics_grip - QPointF(846, -211)).manhattanLength() <= 10, lyrics_grip
        assert find("deskSidePanel").height() == 816, find("deskSidePanel").height()
        assert abs(queue.height() - (9 * 56 - 2)) <= 1, queue.height()
        window.resize(1280, 800)
        session.deskQueuePos = [0.52, 0.3]
        wait_for(lambda: desk.width() == 1280 and desk.height() == 800
                 and queue.property("count") == 24 and shelf.height() > short_h
                 and 0 < queue.height() <= 9 * 56 and shelf.x() < 1280,
                 (desk.width(), desk.height(), queue.property("count"), shelf.x(), shelf.height(), queue.height()))
        assert queue.property("count") == 24 and shelf.height() > short_h
        assert 0 < queue.height() <= 9 * 56
        flow = find("deskFlow")
        def song4_overlap():
            rs = [r for r in rows() if r[0] == "Song 4"]
            if not rs:
                return None
            pt = QPoint(int(rs[0][2]), int(rs[0][1]))
            card = center_card()
            if 0 <= pt.x() < 1280 and 0 <= pt.y() < 800 and card.contains(card.mapFromScene(QPointF(pt))):
                return pt
            return None
        wait_for(lambda: song4_overlap() is not None, "Song 4 did not overlap center card after resize")
        overlap = song4_overlap()
        main_card = center_card()
        assert main_card.contains(main_card.mapFromScene(QPointF(overlap))), overlap
        assert shelf.z() < flow.z()
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, overlap)
        assert player.skips == [] and player.toggles == 1, (player.skips, player.toggles)
        player.toggles = 0
        exposed = queue.mapToScene(QPointF(queue.width() - 10, queue.height() - 4)).toPoint()
        assert not over_cover(exposed), exposed
        wheel(exposed, -120)
        wait_for(lambda: queue.property("contentY") > queue.property("originY"), "queue did not scroll on exposed row")
        assert queue.property("contentY") > queue.property("originY") and center_card().property("offset") == 0
        session.deskQueuePos = []
        QTest.qWait(340)
        scroll_point = center(queue)
        for _ in range(12):
            wheel(scroll_point, -120)
        wait_for(lambda: queue.property("atYEnd"), f"queue did not reach end: {queue.property('contentY')}")
        assert queue.property("atYEnd"), queue.property("contentY")
        wheel(scroll_point, -120)
        assert player.skips == [] and player.backs == [], (player.skips, player.backs)
        r = row_named("Song 24")
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, QPoint(int(r[2]), int(r[1])))
        wait_for(lambda: player.skips == [24], f"Song 24 click did not skip: {player.skips}")
        player.skips.clear()
        r = row_named("Song 21")
        drag(r[2], r[1], r[1] + 56)
        assert player.moves[-1] == (20, 21), player.moves
        for _ in range(12):
            wheel(scroll_point, 120)
        wait_for(lambda: queue.property("atYBeginning"), f"queue did not reach top: {queue.property('contentY')}")
        assert queue.property("atYBeginning"), queue.property("contentY")
        wheel(scroll_point, 120)
        assert player.skips == [] and player.backs == [], (player.skips, player.backs)
        r = row_named("Song 4")
        start = QPoint(int(r[2]), int(r[1]))
        bottom = queue.mapToScene(QPointF(queue.width() / 2, queue.height() - 2)).toPoint()
        drop = QPoint(start.x(), bottom.y())
        QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, start)
        for step in range(1, 7):
            QTest.mouseMove(window, start + QPoint(0, round((drop.y() - start.y()) * step / 6)), 20)
        wait_for(lambda: queue.property("atYEnd"), "drag auto-scroll did not reach end")
        QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, drop)
        wait_for(lambda: player.moves[-1] == (3, 23) and player._queue[-1] == song(4), f"drop move failed: {player.moves}")
        session.deskQueuePos = []
        player._queue = [song(n) for n in (2, 3, 1)]
        player.queueChanged.emit()
        wait_for(lambda: queue.property("count") == 3, "queue did not shrink back to 3")

        # the round button turns autoplay on and off
        auto = find("deskAutoplay")
        c = auto.mapToScene(QPointF(auto.width() / 2, auto.height() / 2))
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, QPoint(int(c.x()), int(c.y())))
        wait_for(lambda: player.autoplay is True, "autoplay button did not toggle")

        # both panels return independently to their home at this window size too
        shelf = find("deskShelf")
        head = find("deskQueueHead")
        lyrics_box = find("deskSidePanel")
        lyrics_head = find("deskLyricsHead")
        shelf_home = (shelf.x(), shelf.y())
        lyrics_home = (lyrics_box.x(), lyrics_box.y())
        assert not shelf.property("mirrored")
        drag_panel(shelf, head, 140, 620, 20)
        assert len(session.deskQueuePos) == 2, session.deskQueuePos
        assert shelf.property("mirrored")
        assert (lyrics_box.x(), lyrics_box.y()) == lyrics_home

        # The lyrics cross behind the cards while held and can be grabbed by their exposed heading.
        assert drag_panel(lyrics_box, lyrics_head, 120, -250, 230)
        assert abs(lyrics_box.y() + lyrics_box.height() - find("deskDock").mapToScene(QPointF()).y()) <= 1
        grip = lyrics_head.width() - 12
        assert over_cover(center(lyrics_head, 120)) and not over_cover(center(lyrics_head, grip))
        drag_panel(lyrics_box, lyrics_head, grip, 22, -13)
        assert len(session.deskLyricsPos) == 2, session.deskLyricsPos
        double_click(center(lyrics_head, grip))
        assert session.deskLyricsPos == [] and (lyrics_box.x(), lyrics_box.y()) == lyrics_home
        assert player.skips == [] and player.backs == [], (player.skips, player.backs)
        assert len(session.deskQueuePos) == 2, session.deskQueuePos

        # dragged far past the edge it stops at the edge
        c = head.mapToScene(QPointF(30, head.height() / 2))
        QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, QPoint(int(c.x()), int(c.y())))
        for i in range(1, 13):
            QTest.mouseMove(window, QPoint(int(c.x() + 2000 * i / 12), int(c.y() - 2000 * i / 12)), 15)
        QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, QPoint(int(c.x() + 2000), int(c.y() - 2000)), 15)
        QTest.qWait(100)
        assert [round(v, 3) for v in session.deskQueuePos] == [1.0, 0.0], session.deskQueuePos
        assert abs(shelf.x() + shelf.width() - window.width()) < 2 and shelf.y() == 0, (shelf.x(), shelf.y())
        # and far down it goes as low as the dock, not only as far as its home bottom, shortened there
        full_h = shelf.height()
        c = head.mapToScene(QPointF(30, head.height() / 2))
        QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, QPoint(int(c.x()), int(c.y())))
        for i in range(1, 13):
            QTest.mouseMove(window, QPoint(int(c.x()), int(c.y() + 2000 * i / 12)), 15)
        QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, QPoint(int(c.x()), int(c.y() + 2000)), 15)
        QTest.qWait(100)
        assert round(session.deskQueuePos[1], 3) == 1.0, session.deskQueuePos
        floor = find("deskDock").mapToScene(QPointF()).y() - 12
        assert shelf.y() > shelf_home[1] and abs(shelf.y() + shelf.height() - floor) <= 1, (shelf.y(), shelf.height())
        assert 0 < shelf.height() < full_h, (shelf.height(), full_h)
        # a double-click puts the queue back even when the lyrics are elsewhere
        session.deskLyricsPos = [0.2, 0.4]
        double_click(center(head, 30))
        assert session.deskQueuePos == [], session.deskQueuePos
        assert (shelf.x(), shelf.y()) == shelf_home, (shelf.x(), shelf.y())
        assert player.toggles == 0, player.toggles
        assert not shelf.property("mirrored")
        assert session.deskLyricsPos == [0.2, 0.4], session.deskLyricsPos
        session.deskLyricsPos = []

        # the cover flow stays in the middle of the window, with the lyrics open or closed
        desk = find("desk")
        flow = find("deskFlow")
        for open_panel in (True, False, True):
            desk.setProperty("showPanel", open_panel)
            QTest.qWait(20)
            middle = flow.x() + flow.width() / 2
            assert abs(middle - window.width() / 2) < 1, (open_panel, flow.x(), flow.width())
            # and its cards stay inside it, clear of the shelf
            cards = [c for c in flow.childItems() if c.objectName() == "deskFlowCard"]
            def seen(c):  # the card as drawn: scaled about its middle
                inset = c.width() * (1 - c.scale()) / 2
                return c.x() + inset, c.x() + c.width() - inset
            assert cards and all(0 <= seen(c)[0] and seen(c)[1] <= flow.width() for c in cards),                 [seen(c) for c in cards] + [flow.width()]

        # moving a panel towards the cover flow leaves the cards at their original size
        flow_w = find("deskFlow").width()
        session.deskQueuePos = [0.3, 0.4]
        QTest.qWait(50)
        assert find("deskFlow").width() == flow_w, (find("deskFlow").width(), flow_w)
        session.deskQueuePos = []
        QTest.qWait(50)

        # the cover flow: the two songs played last, the one playing, the next two; a dot for each
        flow = find("deskFlow")
        assert [c["offset"] for c in flow.property("cards").toVariant()] == [-2, -1, 0, 1, 2]
        assert [c["track"]["uri"] for c in flow.property("cards").toVariant()][:2] == ["yt:track:s21", "yt:track:s22"]
        QMetaObject.invokeMethod(flow, "activate", Q_ARG("QVariant", 2))
        QMetaObject.invokeMethod(flow, "activate", Q_ARG("QVariant", -1))
        assert player.skips == [2] and player.backs == [1], (player.skips, player.backs)
        player.skips.clear()
        player.backs.clear()

        # A turn changes the perspective without moving either edge into the GPU's depth clip.
        for degrees in (-32, 32):
            projection = QMetaObject.invokeMethod(flow, "turned", Q_RETURN_ARG("QVariant"),
                                                  Q_ARG("QVariant", degrees),
                                                  Q_ARG("QVariant", 160), Q_ARG("QVariant", 189))
            left = projection.map(QVector3D(0, 0, 0))
            right = projection.map(QVector3D(320, 0, 0))
            assert left.z() == right.z() == 0, (left, right)
            assert abs(left.y() - right.y()) > 1, (left, right)

        # Cover scroll changes the centered choice, while only clicking changes playback.
        player._queue = [song(n) for n in range(1, 9)]
        player.queueChanged.emit()
        middle = center(center_card())
        for delta, horizontal, pixels, expected in ((-120, False, 0, 1), (120, False, 0, 0),
                                                     (-120, True, 0, 1), (120, True, 0, 0),
                                                     (0, True, -50, 1)):
            wheel(middle, delta, horizontal=horizontal, pixels=pixels)
            assert center_card().property("offset") == expected
        wheel(middle, -2400, horizontal=True)
        assert center_card().property("track")["uri"] == "yt:track:s8"
        assert player.skips == [] and player.backs == [] and player.toggles == 0
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, middle)
        assert player.skips == [8], player.skips
        wheel(middle, 2400, horizontal=True)
        assert center_card().property("track")["uri"] == "yt:track:s20"
        assert player.backs == []
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, middle)
        assert player.backs == [3], player.backs
        assert center_card().property("offset") == 0
        dots = [d for d in find("deskDots").childItems() if d.property("width")]
        assert len(dots) == 5, len(dots)
        # the dots start under the leftmost card, below the cards
        dots_row = find("deskDots")
        def drawn_left(c):
            return c.x() + c.width() * (1 - c.scale()) / 2
        cards = sorted((c for c in flow.childItems() if c.objectName() == "deskFlowCard"), key=lambda c: c.x())
        assert abs(dots_row.x() - (flow.x() + drawn_left(cards[0]))) < 2, (dots_row.x(), flow.x() + drawn_left(cards[0]))
        assert dots_row.y() > flow.y() + max(c.y() + c.height() for c in cards) - 1
        # and the seek bar is in the middle, over the dock
        seek = find("deskSeek")
        dock_pill = find("deskDock")
        pill_top = dock_pill.mapToScene(QPointF(0, 0)).y()
        assert abs(seek.x() + seek.width() / 2 - window.width() / 2) < 1
        assert seek.y() + seek.height() <= pill_top and seek.y() > dots_row.y()
        # in line with the round buttons over the dock, and short of them
        button = find("deskSearchButton")
        b = button.mapToScene(QPointF(0, button.height() / 2))
        assert abs(seek.y() + seek.height() / 2 - b.y()) < 1.5, (seek.y() + seek.height() / 2, b.y())
        assert seek.x() + seek.width() < b.x(), (seek.x() + seek.width(), b.x())

        # the background: the cover until the music video is chosen, with the camera button over the dock
        backdrop = find("deskBackdrop")
        assert backdrop.property("videoState") == "off" and videos.requests == []
        assert not videos.prefetch_enabled
        camera = find("deskVideoButton")
        c = camera.mapToScene(QPointF(camera.width() / 2, camera.height() / 2))
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, QPoint(int(c.x()), int(c.y())))
        QTest.qWait(20)
        assert session.deskBackground == "video", session.deskBackground
        assert videos.prefetch_enabled
        assert videos.requests == ["yt:track:now"], videos.requests
        assert backdrop.property("videoState") == "loading"
        videos.found.emit("yt:track:other", "file:///elsewhere.mp4")   # an answer for another song
        assert backdrop.property("videoState") == "loading"
        videos.found.emit("yt:track:now", "")                          # this song has no music video
        QTest.qWait(20)
        assert backdrop.property("videoState") == "none"
        assert window.findChild(QObject, "deskVideo") is None
        # an address that does not play is asked for once more, then the cover stays
        session.deskBackground = "cover"
        QTest.qWait(20)
        backdrop.setProperty("asked", "")
        backdrop.setProperty("videoFor", "")
        session.deskBackground = "video"
        QTest.qWait(20)
        videos.found.emit("yt:track:now", "file:///no/such/video.mp4")
        for _ in range(100):
            QTest.qWait(30)
            if len(videos.requests) >= 3:
                break
        assert len(videos.requests) == 3, videos.requests
        videos.found.emit("yt:track:now", "file:///no/such/video.mp4")
        for _ in range(100):
            QTest.qWait(30)
            if backdrop.property("videoState") == "none":
                break
        assert backdrop.property("videoState") == "none", backdrop.property("videoState")
        assert len(videos.requests) == 3, videos.requests
        backdrop.setProperty("active", False)
        assert not videos.prefetch_enabled
        backdrop.setProperty("active", True)
        assert videos.prefetch_enabled
        session.deskBackground = "cover"
        QTest.qWait(20)
        assert backdrop.property("videoState") == "off"
        assert not videos.prefetch_enabled

        # a cached answer can arrive before request() returns, including for a new song
        videos.cached["yt:track:warmed"] = ""
        session.deskBackground = "video"
        player.current_uri = "yt:track:warmed"
        player.stateChanged.emit()
        assert videos.requests[-1] == "yt:track:warmed", videos.requests
        assert backdrop.property("videoState") == "none"
        session.deskBackground = "cover"

        # the glowing frame follows its setting, and only moves while it shows
        glow = find("deskGlow")
        assert glow.property("visible") and glow.property("running")
        session.deskGlow = False
        QTest.qWait(20)
        assert not glow.property("visible") and not glow.property("running")

        # searching asks the library and lists what it finds, songs on this computer first
        results = find("deskResults")
        QMetaObject.invokeMethod(results, "run", Q_ARG("QVariant", "  some song "))
        wait_for(lambda: results.property("visible") and len(results.property("tracks").toVariant()) == 3,
                 "search results did not load")
        assert library.queries == ["some song"], library.queries
        assert results.property("visible")
        assert [t["uri"] for t in results.property("tracks").toVariant()] == ["yt:track:s5", "yt:track:s7", "yt:track:s8"]

        # picking one plays the list from there and closes the results
        QMetaObject.invokeMethod(results, "play", Q_ARG("QVariant", 1))
        wait_for(lambda: not results.property("visible"), "search results did not close")
        assert player.started == [(["yt:track:s5", "yt:track:s7", "yt:track:s8"], 1)], player.started
        assert not results.property("visible")

        # Escape clears the field before it reaches the shell (which would close the full view)
        field = find("deskSearch")
        field.forceActiveFocus()
        field.setProperty("text", "abc")
        QTest.keyClick(window, Qt.Key_Escape)
        wait_for(lambda: field.property("text") == "", f"Escape did not clear search: {field.property('text')}")
        assert window.property("escapes") == 0
        # with nothing left to clear, Escape goes on to the shell
        QTest.keyClick(window, Qt.Key_Escape)
        wait_for(lambda: window.property("escapes") == 1, f"Escape did not reach shell: {window.property('escapes')}")
        assert not problems, problems  # no QML warnings from the desktop view's own files
        print("DESK_OK")
        app.quit()
    except Exception:
        import traceback
        traceback.print_exc()
        app.exit(1)

def verify_orbit():
    try:
        immersive = find("immersive")
        assert not immersive.property("showPanel")
        assert not find("deskFlow").isVisible()
        assert find("orbitBackdrop").isVisible()
        clock = find("deskTime")
        assert clock.isVisible() and clock.property("pixelSize") == 168
        assert clock.property("backdrop") == find("deskBackdrop")
        shelf = find("deskShelf")
        assert shelf.isVisible() and find("deskGlow").isVisible()
        shelf_right = shelf.mapToScene(QPointF(shelf.width(), 0)).x()
        assert shelf_right < clock.mapToScene(QPointF()).x()
        deck = find("orbitDeck")
        disc = find("orbitDisc")
        assert abs(center(clock).x() - center(disc).x()) <= 1
        middle = center(disc)
        focus = deck.property("selected")
        wheel(middle, -120)
        assert deck.property("selected") != focus
        assert player.skips == [] and player.contexts == []

        player.artist_id = "artist-1"
        player.stateChanged.emit()
        assert library.pages == [("artist", "artist-1")], library.pages
        albums = [{"id": f"album-{n}", "uri": f"senada:album:album-{n}", "name": f"Album {n}"}
                  for n in range(8)]
        library.loaded.emit("artist:old", {"albums": albums[:2]})
        assert deck.property("entryCount") == 3
        library.loaded.emit("artist:artist-1", {"albums": albums})
        QTest.qWait(60)
        assert deck.property("entryCount") == 8
        focus = deck.property("selected")
        wheel(middle, -120, horizontal=True)
        selected = deck.property("selected")
        assert selected == focus + 1 and player.contexts == []
        QTest.qWait(300)
        hit = next(item for item in visible_items(window.contentItem())
                   if item.objectName() == "orbitAlbum" and item.property("entryIndex") == selected)
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, center(hit))
        assert player.contexts == [albums[selected]["uri"]], player.contexts

        seek = find("orbitSeek")
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier,
                         center(seek) + QPoint(round(seek.property("arcRadius")), 0))
        assert abs(player.seeks[-1] - 50000) < 1000, player.seeks
        volume = find("orbitVolume")
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier,
                         center(volume) - QPoint(round(volume.property("arcRadius")), 0))
        assert player.volumes[-1] == 50, player.volumes
        assert not problems, problems
        print("ORBIT_OK")
        app.quit()
    except Exception:
        import traceback
        traceback.print_exc()
        app.exit(1)

QTimer.singleShot(200, verify_orbit if orbit_test else verify)
ret = app.exec()
window.close()
del window
del engine
sys.exit(ret)
'''


@unittest.skipIf(PySide6 is None, "PySide6 is not installed")
class DeskStyleSetting(unittest.TestCase):
    def setUp(self):
        from senada.config import Settings
        from senada.session import Session

        self.Settings, self.Session = Settings, Session
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        config = patch("senada.config.SETTINGS_FILE", Path(self.tmp.name) / "settings.json")
        config.start()
        self.addCleanup(config.stop)
        theme = patch.object(Session, "_apply_theme")
        theme.start()
        self.addCleanup(theme.stop)

        class Worker(QObject):
            error = Signal(str)

        self.worker = Worker()

    def test_desk_style_is_kept_across_restarts(self):
        session = self.Session(self.Settings(), self.worker)
        session.immersiveStyle = "desk"
        self.assertEqual(session.immersiveStyle, "desk")
        self.assertEqual(self.Session(self.Settings(), self.worker).immersiveStyle, "desk")

    def test_saved_cinema_choice_opens_orbit_and_orbit_persists(self):
        settings = self.Settings()
        settings["immersive_style"] = "cinema"
        session = self.Session(self.Settings(), self.worker)
        self.assertEqual(session.immersiveStyle, "orbit")
        session.immersiveStyle = "orbit"
        self.assertEqual(self.Settings()["immersive_style"], "orbit")
        session.deskQueuePos = [0.7, 0.2]
        session.orbitQueuePos = [0.1, 0.3]
        self.assertEqual(self.Session(self.Settings(), self.worker).deskQueuePos, [0.7, 0.2])
        self.assertEqual(self.Session(self.Settings(), self.worker).orbitQueuePos, [0.1, 0.3])

    def test_glowing_frame_is_on_by_default_and_kept_when_turned_off(self):
        session = self.Session(self.Settings(), self.worker)
        self.assertTrue(session.deskGlow)
        session.deskGlow = False
        self.assertFalse(self.Session(self.Settings(), self.worker).deskGlow)

    def test_background_is_the_cover_until_the_music_video_is_chosen(self):
        session = self.Session(self.Settings(), self.worker)
        self.assertEqual(session.deskBackground, "cover")
        session.deskBackground = "video"
        self.assertEqual(self.Session(self.Settings(), self.worker).deskBackground, "video")
        session.deskBackground = "hologram"
        self.assertEqual(session.deskBackground, "cover")

    def test_queue_shelf_is_in_its_own_place_until_moved_and_then_kept(self):
        session = self.Session(self.Settings(), self.worker)
        self.assertEqual(session.deskQueuePos, [])
        session.deskQueuePos = [0.75, 0.2]
        self.assertEqual(self.Session(self.Settings(), self.worker).deskQueuePos, [0.75, 0.2])

    def test_queue_shelf_place_stays_on_screen_and_ignores_nonsense(self):
        session = self.Session(self.Settings(), self.worker)
        session.deskQueuePos = [1.7, -0.4]
        self.assertEqual(session.deskQueuePos, [1.0, 0.0])
        session.deskQueuePos = ["left", 3]
        self.assertEqual(session.deskQueuePos, [])
        session.deskQueuePos = []
        self.assertEqual(session.deskQueuePos, [])

    def test_lyrics_panel_keeps_the_place_it_was_moved_to(self):
        session = self.Session(self.Settings(), self.worker)
        self.assertEqual(session.deskLyricsPos, [])
        session.deskLyricsPos = [0.1, 1.4]
        self.assertEqual(self.Session(self.Settings(), self.worker).deskLyricsPos, [0.1, 1.0])
        session.deskLyricsPos = None
        self.assertEqual(session.deskLyricsPos, [])

    def test_unknown_style_falls_back_to_the_visualizer(self):
        session = self.Session(self.Settings(), self.worker)
        session.immersiveStyle = "hologram"
        self.assertEqual(session.immersiveStyle, "visualizer")


@unittest.skipIf(PySide6 is None, "PySide6 is not installed")
class PlayedSongs(unittest.TestCase):
    """The cover flow shows the songs of the queue before the one playing and can go back to them."""

    def setUp(self):
        from senada.player import Player
        from tests.test_playback_extras import FakeResolver, FakeStore, FakeStreams, IdleEngine, SyncWorker, song
        from tests.test_queue_autoplay import FakeCatalog

        self.song = song
        tracks = [song(n) for n in range(1, 7)]
        matches = {f"spotify:track:{n}": {"v": f"v{n}", "s": 100} for n in range(1, 10)}
        self.player = Player(SyncWorker(), IdleEngine(), FakeResolver(matches), {}, FakeStore(), FakeCatalog(tracks))
        self.player.streams = FakeStreams({f"v{n}": f"https://audio/{n}" for n in range(1, 10)})
        self.player.cache_tracks(tracks)
        self.tracks = tracks

    def uris(self, tracks):
        return [t["uri"] for t in tracks]

    def test_nothing_was_played_before_the_first_song(self):
        self.player._start_queue(self.tracks, index=0)
        self.assertEqual(self.player.played, [])

    def test_played_lists_the_nearest_songs_before_the_current_one(self):
        self.player._start_queue(self.tracks, index=4)
        self.assertEqual(self.uris(self.player.played),
                         ["spotify:track:2", "spotify:track:3", "spotify:track:4"])

    def test_back_plays_a_song_that_was_played(self):
        self.player._start_queue(self.tracks, index=4)
        self.player.back(2)
        self.assertEqual(self.player.state["uri"], "spotify:track:3")
        self.assertEqual(self.uris(self.player.queue)[:2], ["spotify:track:4", "spotify:track:5"])

    def test_back_past_the_start_stays_on_the_current_song(self):
        self.player._start_queue(self.tracks, index=1)
        self.player.back(5)
        self.assertEqual(self.player.state["uri"], "spotify:track:2")


@unittest.skipIf(PySide6 is None, "PySide6 is not installed")
class DeskView(unittest.TestCase):
    def test_clock_queue_cover_flow_background_glow_search_and_escape(self):
        self.check_view("desk", "DESK_OK")

    def test_orbit_draws_the_deck_and_browses_albums_without_playing(self):
        self.check_view("orbit", "ORBIT_OK")

    def check_view(self, view, expected):
        fixture = Path(__file__).parent / "qml" / "desk_smoke.qml"
        result = subprocess.run(
            [sys.executable, "-c", SCRIPT, str(fixture), view],
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software"},
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(expected, result.stdout)


if __name__ == "__main__":
    unittest.main()
