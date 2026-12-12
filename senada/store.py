"""Local library kept on disk: liked songs, own playlists, saved albums/playlists, history
and the favorite parts of songs.

Everything lives in ~/.config/senada/library.json, so Senada needs no account.
Thread-safe: worker threads and the UI thread both read and write it.
"""

import copy
import threading
import time
import uuid

from . import parts as favorite_parts
from .config import LIBRARY_FILE, read_json, write_private
from .i18n import tr

HISTORY_LIMIT = 200
TRACK_KEYS = ("uri", "id", "name", "artists", "artistId", "album", "albumId",
              "imageSmall", "image", "imageLarge", "durationMs", "explicit")
OPTIONAL_KEYS = ("matchScore",)  # how sure the YouTube Music match of an imported track is (0-100)
PATCHABLE = ("imageSmall", "image", "imageLarge", "matchScore")
IMAGE_KEYS = ("imageSmall", "image", "imageLarge")


def _clean_track(track: dict) -> dict:
    out = {k: track.get(k, "" if k not in ("durationMs", "explicit") else (0 if k == "durationMs" else False))
           for k in TRACK_KEYS}
    out.update({k: track[k] for k in OPTIONAL_KEYS if track.get(k) is not None})
    return out


class LocalStore:
    def __init__(self, path=LIBRARY_FILE):
        self.path = path
        self._lock = threading.RLock()
        data = read_json(path)
        self._data = {
            "liked": data.get("liked") or [],
            "playlists": data.get("playlists") or [],
            "saved": data.get("saved") or [],
            "history": data.get("history") or [],
            "searchHistory": data.get("searchHistory") or [],
            "parts": favorite_parts.clean_all(data.get("parts")),  # uri -> [{startMs, endMs}]
        }

    def _save(self):
        write_private(self.path, self._data)

    # ---- backup (see backup.py) --------------------------------------------

    def snapshot(self) -> dict:
        """A copy of the whole library."""
        with self._lock:
            return copy.deepcopy(self._data)

    def replace(self, data: dict):
        """Swap the whole library for `data` (a restored backup) and save it."""
        with self._lock:
            self._data = {k: copy.deepcopy(data.get(k) or [])
                          for k in ("liked", "playlists", "saved", "history", "searchHistory")}
            self._data["parts"] = favorite_parts.clean_all(data.get("parts"))
            self._save()

    # ---- liked songs -----------------------------------------------------

    def liked(self) -> list[dict]:
        with self._lock:
            return copy.deepcopy(self._data["liked"])

    def is_liked(self, uri: str) -> bool:
        with self._lock:
            return any(t["uri"] == uri for t in self._data["liked"])

    def set_liked(self, track: dict, liked: bool) -> bool:
        """Returns True when something changed."""
        uri = track.get("uri") if track else ""
        if not uri:
            return False
        with self._lock:
            had = self.is_liked(uri)
            if liked == had:
                return False
            if liked:
                self._data["liked"].insert(0, {**_clean_track(track), "addedAt": int(time.time())})
            else:
                self._data["liked"] = [t for t in self._data["liked"] if t["uri"] != uri]
            self._save()
            return True

    # ---- favorite parts (see parts.py) ------------------------------------------

    def parts(self, uri: str) -> list[dict]:
        """The song's favorite parts, in order ([] for none)."""
        with self._lock:
            return copy.deepcopy(self._data["parts"].get(uri) or [])

    def set_parts(self, uri: str, items: list[dict]) -> bool:
        """Keep `items` as the song's parts (cleaned; none: forgotten). True when something changed."""
        if not uri:
            return False
        found = favorite_parts.clean(items)
        with self._lock:
            if found == (self._data["parts"].get(uri) or []):
                return False
            if found:
                self._data["parts"][uri] = found
            else:
                self._data["parts"].pop(uri, None)
            self._save()
            return True

    def count_with_parts(self, uris) -> int:
        """How many of these songs have favorite parts."""
        with self._lock:
            have = self._data["parts"]
            return sum(1 for u in set(uris or []) if u in have)

    # ---- own playlists -----------------------------------------------------

    def playlists(self) -> list[dict]:
        """Own playlists without their track lists (for menus and the sidebar)."""
        with self._lock:
            return [{k: v for k, v in p.items() if k not in ("tracks", "sourceUris")} | {"count": len(p["tracks"])}
                    for p in self._data["playlists"]]

    def playlist(self, pid: str) -> dict | None:
        with self._lock:
            p = next((p for p in self._data["playlists"] if p["id"] == pid), None)
            return copy.deepcopy(p) if p else None

    def create_playlist(self, name: str, tracks: list[dict] | None = None, source: str = "",
                        description: str = "") -> str:
        """`source`: the link it was imported from. Such a playlist remembers the songs seen there
        ("sourceUris"), so that a later import of the link adds only new ones (add_source_tracks)."""
        pid = "local-" + uuid.uuid4().hex[:12]
        playlist = {
            "id": pid,
            "name": (name or "").strip() or tr("New playlist"),
            "description": description,
            "source": source,
            "created": int(time.time()),
            "tracks": [_clean_track(t) for t in tracks or [] if t.get("uri")],
        }
        if source:
            playlist["sourceUris"] = list(dict.fromkeys(t["uri"] for t in playlist["tracks"]))
        with self._lock:
            self._data["playlists"].insert(0, playlist)
            self._save()
        return pid

    def rename_playlist(self, pid: str, name: str) -> bool:
        name = (name or "").strip()
        with self._lock:
            for p in self._data["playlists"]:
                if p["id"] == pid and name and p["name"] != name:
                    p["name"] = name
                    self._save()
                    return True
        return False

    def delete_playlist(self, pid: str) -> bool:
        with self._lock:
            before = len(self._data["playlists"])
            self._data["playlists"] = [p for p in self._data["playlists"] if p["id"] != pid]
            if len(self._data["playlists"]) != before:
                self._save()
                return True
        return False

    def add_to_playlist(self, pid: str, tracks: list[dict]) -> int:
        """Append tracks that are not in the playlist yet; returns how many were added."""
        with self._lock:
            p = next((p for p in self._data["playlists"] if p["id"] == pid), None)
            if not p:
                return 0
            have = {t["uri"] for t in p["tracks"]}
            new = [_clean_track(t) for t in tracks if t.get("uri") and t["uri"] not in have]
            if new:
                p["tracks"].extend(new)
                self._save()
            return len(new)

    def add_source_tracks(self, pid: str, tracks: list[dict]) -> list[dict] | None:
        """Append the songs its source has now and never had before; returns them (None: no such
        playlist). Songs removed here stay out, and the memory of the source only grows: a read of
        just its first songs forgets nothing. A playlist imported before there was a memory is
        compared with its own songs only, the first time."""
        with self._lock:
            p = next((p for p in self._data["playlists"] if p["id"] == pid), None)
            if not p:
                return None
            have = dict.fromkeys(t["uri"] for t in p["tracks"])
            remembered = "sourceUris" in p
            seen = dict.fromkeys(p["sourceUris"] or []) if remembered else have
            fresh = {}
            for t in tracks:
                if t.get("uri"):
                    fresh.setdefault(t["uri"], t)
            new = [_clean_track(t) for uri, t in fresh.items() if uri not in seen and uri not in have]
            if not remembered or fresh.keys() - seen.keys():
                p["tracks"].extend(new)
                p["sourceUris"] = list(seen | dict.fromkeys(fresh))
                self._save()
            return copy.deepcopy(new)

    def remove_from_playlist(self, pid: str, uri: str) -> bool:
        with self._lock:
            p = next((p for p in self._data["playlists"] if p["id"] == pid), None)
            if not p:
                return False
            before = len(p["tracks"])
            p["tracks"] = [t for t in p["tracks"] if t["uri"] != uri]
            if len(p["tracks"]) != before:
                self._save()
                return True
        return False

    def move_in_playlist(self, pid: str, from_idx: int, to_idx: int) -> bool:
        with self._lock:
            p = next((p for p in self._data["playlists"] if p["id"] == pid), None)
            if not p:
                return False
            tracks = p["tracks"]
            if not (0 <= from_idx < len(tracks)) or not (0 <= to_idx < len(tracks)) or from_idx == to_idx:
                return False
            tracks.insert(to_idx, tracks.pop(from_idx))
            self._save()
            return True

    def remove_playlist_duplicates(self, pid: str) -> int:
        with self._lock:
            p = next((p for p in self._data["playlists"] if p["id"] == pid), None)
            if not p:
                return 0
            seen_uris, seen_keys, unique = set(), set(), []
            for t in p["tracks"]:
                uri = t.get("uri", "")
                key = (t.get("name", "").strip().lower(), t.get("artists", "").strip().lower())
                if (uri and uri in seen_uris) or (any(key) and key in seen_keys):
                    continue
                if uri:
                    seen_uris.add(uri)
                if any(key):
                    seen_keys.add(key)
                unique.append(t)
            removed = len(p["tracks"]) - len(unique)
            if removed > 0:
                p["tracks"] = unique
                self._save()
            return removed

    def replace_playlist_tracks(self, pid: str, tracks: list[dict], **meta) -> bool:
        with self._lock:
            p = next((p for p in self._data["playlists"] if p["id"] == pid), None)
            if not p:
                return False
            p["tracks"] = [_clean_track(t) for t in tracks if isinstance(t, dict) and t.get("uri")]
            for k in ("imageSmall", "image", "imageLarge", "name"):
                if meta.get(k):
                    p[k] = meta[k]
            self._save()
            return True

    # ---- saved albums / playlists (bookmarks of catalog pages) -----------------

    def saved(self) -> list[dict]:
        with self._lock:
            return copy.deepcopy(self._data["saved"])

    def is_saved(self, kind: str, cid: str) -> bool:
        with self._lock:
            return any(s["kind"] == kind and s["id"] == cid for s in self._data["saved"])

    def set_saved(self, card: dict, saved: bool) -> bool:
        kind, cid = card.get("kind", ""), card.get("id", "")
        if not kind or not cid:
            return False
        with self._lock:
            if saved == self.is_saved(kind, cid):
                return False
            if saved:
                keep = ("kind", "id", "uri", "name", "subtitle", "imageSmall", "image", "imageLarge")
                self._data["saved"].insert(0, {k: card.get(k, "") for k in keep})
            else:
                self._data["saved"] = [s for s in self._data["saved"] if not (s["kind"] == kind and s["id"] == cid)]
            self._save()
            return True

    # ---- match results ---------------------------------------------------------

    def patch_tracks(self, patches: dict[str, dict]) -> int:
        """Apply {uri: {imageSmall, image, imageLarge, matchScore}} wherever the track is stored.
        Covers only fill in missing ones: an imported track's own Spotify album art is kept.
        Returns how many stored entries changed."""
        if not patches:
            return 0
        changed = 0
        with self._lock:
            lists = [self._data["liked"], self._data["history"]] + [p["tracks"] for p in self._data["playlists"]]
            for tracks in lists:
                for t in tracks:
                    patch = patches.get(t.get("uri"))
                    if not patch:
                        continue
                    for k in PATCHABLE:
                        if k in IMAGE_KEYS and t.get(k):
                            continue
                        if patch.get(k) is not None and t.get(k) != patch[k]:
                            t[k] = patch[k]
                            changed += 1
            if changed:
                self._save()
        return changed

    # ---- history -------------------------------------------------------------

    def add_history(self, track: dict):
        uri = track.get("uri") if track else ""
        if not uri:
            return
        with self._lock:
            hist = [t for t in self._data["history"] if t["uri"] != uri]
            hist.insert(0, {**_clean_track(track), "playedAt": int(time.time())})
            self._data["history"] = hist[:HISTORY_LIMIT]
            self._save()

    def history(self, limit: int = 50) -> list[dict]:
        with self._lock:
            return copy.deepcopy(self._data["history"][:limit])

    # ---- search history ----------------------------------------------------

    def search_history(self, limit: int = 12) -> list[str]:
        with self._lock:
            return list(self._data.get("searchHistory", [])[:limit])

    def add_search_history(self, query: str, limit: int = 12) -> list[str]:
        q = (query or "").strip()
        if not q or q.startswith(("http://", "https://", "spotify:", "apple:", "deezer:", "tidal:", "soundcloud:", "yt:",
                                  "local:", "senada:")):
            return self.search_history(limit)
        with self._lock:
            items = [x for x in self._data.get("searchHistory", [])
                     if isinstance(x, str) and x.lower() != q.lower()]
            items.insert(0, q)
            self._data["searchHistory"] = items[:limit]
            self._save()
            return list(self._data["searchHistory"])

    def remove_search_history(self, query: str) -> list[str]:
        q = (query or "").strip().lower()
        with self._lock:
            items = [x for x in self._data.get("searchHistory", [])
                     if isinstance(x, str) and x.lower() != q]
            if len(items) != len(self._data.get("searchHistory", [])):
                self._data["searchHistory"] = items
                self._save()
            return list(items)

    def clear_search_history(self):
        with self._lock:
            if self._data.get("searchHistory"):
                self._data["searchHistory"] = []
                self._save()
