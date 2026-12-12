# Playlist Re-import Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Pasting the link of an already imported playlist adds only its new songs to that playlist.

**Architecture:** Each imported playlist remembers in `sourceUris` every song uri ever seen at its source. `LocalStore` adds the unseen songs and updates that memory in one save. `Library` finds the playlist by its source and uses the same path for pasting a link, "Import to Library" and "Sync from source".

**Tech Stack:** Python 3, PySide6/QML, `unittest`. No new dependencies.

**Spec:** `docs/superpowers/specs/2026-12-13-playlist-reimport-design.md`

## Global Constraints

- Songs, their order and the playlist name already in Senada never change; new songs go at the end, in source order.
- New song = its uri is neither in `sourceUris` nor in the playlist. `sourceUris` only grows.
- Several playlists from one source: the newest is updated. "Sync from source" updates the open one.
- A source that fails or is empty changes nothing.
- All new text has English and Indonesian versions (`senada/translations.py`, keyed by the plural form).
- Work on `main`; commits are `type(scope): summary` with no attribution lines. Stage files by name (`.claude/` stays untracked).

## Review Focus

1. The pasted link carries extras (`?si=…`) or is a short link: the same playlist is updated (Task 2).
2. The link is pasted twice quickly: one playlist, no doubled songs (Task 2).
3. The playlist is deleted while its source is being read by a sync: no error, nothing recreated (Tasks 1 and 2).
4. A song taken out by "Remove duplicate songs" stays out after an update (Task 1).
5. A partial first import (100 songs) followed by a full read adds all the rest (Task 1).

---

### Task 1: Remember the source's songs

**Files:**
- Modify: `senada/store.py` (`playlists`, `create_playlist`, `replace_playlist_tracks`)
- Modify: `senada/backup.py` (`merge_library`)
- Test: `tests/test_stage4.py` (`LocalStoreStage4Tests`), `tests/test_backup.py` (`Merge`)

**Interfaces:**
- Produces: `LocalStore.add_source_tracks(pid: str, tracks: list[dict]) -> list[dict] | None`: the songs added (cleaned, in order), `[]` when none are new, `None` when the playlist is gone.
- Produces: playlist key `sourceUris: list[str]`, present only on playlists with a `source`.

- [ ] **Step 1: Write the failing store tests**

```python
SOURCE = "https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M"

def songs(*ids):
    return [make_track(f"spotify:track:{i}", f"Song {i}") for i in ids]

# in LocalStoreStage4Tests
def uris(self, pid):
    return [t["uri"].rsplit(":", 1)[-1] for t in self.store.playlist(pid)["tracks"]]

def test_source_songs_are_added_once_and_the_rest_is_left_alone(self):
    pid = self.store.create_playlist("Mine", songs("a", "b", "c"), source=SOURCE)
    self.store.add_to_playlist(pid, [make_track("yt:track:own", "Own")])
    self.store.move_in_playlist(pid, 2, 0)
    self.store.remove_from_playlist(pid, "spotify:track:b")
    added = self.store.add_source_tracks(pid, songs("a", "b", "c", "d", "e", "e"))
    self.assertEqual([t["id"] for t in added], ["d", "e"])
    self.assertEqual(self.uris(pid), ["c", "a", "own", "d", "e"])
    self.assertEqual(self.store.add_source_tracks(pid, songs("a", "b", "c", "d", "e")), [])

def test_a_partial_read_forgets_nothing(self):
    pid = self.store.create_playlist("Mine", songs("a", "b", "c"), source=SOURCE)
    self.store.remove_from_playlist(pid, "spotify:track:c")
    self.assertEqual(self.store.add_source_tracks(pid, songs("a")), [])
    added = self.store.add_source_tracks(pid, songs("a", "b", "c", "d"))
    self.assertEqual([t["id"] for t in added], ["d"])

def test_a_removed_duplicate_stays_out(self):
    tracks = songs("a", "b")
    tracks[1]["name"] = tracks[0]["name"]
    pid = self.store.create_playlist("Mine", tracks, source=SOURCE)
    self.assertEqual(self.store.remove_playlist_duplicates(pid), 1)
    self.assertEqual(self.store.add_source_tracks(pid, tracks), [])

def test_a_playlist_from_before_the_source_was_remembered(self):
    pid = self.store.create_playlist("Old", songs("a"), source=SOURCE)
    del self.store._data["playlists"][0]["sourceUris"]
    self.assertEqual(len(self.store.add_source_tracks(pid, songs("a", "b"))), 1)  # b comes back once
    self.store.remove_from_playlist(pid, "spotify:track:b")
    self.assertEqual(self.store.add_source_tracks(pid, songs("a", "b")), [])

def test_source_memory_is_saved_and_kept_out_of_the_short_list(self):
    pid = self.store.create_playlist("Mine", songs("a"), source=SOURCE)
    self.store.remove_from_playlist(pid, "spotify:track:a")
    again = LocalStore(self.tmp / "library.json")
    self.assertEqual(again.add_source_tracks(pid, songs("a")), [])
    self.assertNotIn("sourceUris", again.playlists()[0])

def test_a_deleted_playlist_is_not_made_again(self):
    self.assertIsNone(self.store.add_source_tracks("local-gone", songs("a")))
```

- [ ] **Step 2: Write the failing backup test** in `Merge`

```python
def test_source_memory_is_joined(self):
    mine = {"playlists": [{"id": "local-a", "created": 1, "tracks": [], "sourceUris": ["x", "y"]},
                          {"id": "local-b", "created": 2, "tracks": []}]}
    current = {**LIBRARY, **mine}
    incoming = {"liked": [], "saved": [], "history": [],
                "playlists": [{"id": "local-a", "tracks": [], "sourceUris": ["y", "z"]},
                              {"id": "local-b", "tracks": []}]}
    out = {p["id"]: p for p in backup.merge_library(current, incoming)["playlists"]}
    self.assertEqual(out["local-a"]["sourceUris"], ["x", "y", "z"])
    self.assertNotIn("sourceUris", out["local-b"])
```

- [ ] **Step 3: Run them and see them fail**

Run: `python -m unittest tests.test_stage4 tests.test_backup`
Expected: errors for the missing `add_source_tracks` and `sourceUris`.

- [ ] **Step 4: Implement.** `create_playlist` sets `sourceUris` when `source` is given; `playlists()` leaves it out; `add_source_tracks` adds and remembers under the lock with one `_save()`, also saving when only the memory grew; `merge_library` joins both lists in order without doubles. An existing playlist without the key counts as an empty memory. Leave `replace_playlist_tracks` for Task 2.

- [ ] **Step 5: Run them and see them pass** (same command, expected `OK`).

- [ ] **Step 6: Commit**

```bash
git add senada/store.py senada/backup.py tests/test_stage4.py tests/test_backup.py
git commit -m "feat(library): remember which songs an imported playlist's source had"
```

### Task 2: Update the playlist when its link is pasted again

**Files:**
- Modify: `senada/library.py` (`syncImportedPlaylist`, `importCollection`)
- Modify: `senada/import_common.py` (`collection`), `senada/spotify_import.py` (`fetch`)
- Modify: `senada/store.py` (remove `replace_playlist_tracks`, no longer used)
- Modify: `senada/translations.py`
- Test: `tests/test_stage4.py` (`LibraryStage4Tests`), `tests/test_service_imports.py`

**Interfaces:**
- Consumes: `LocalStore.add_source_tracks` from Task 1.
- Produces: `complete: bool` on every page from `import_common.collection` and `spotify_import.fetch`; a page without it (YouTube Music) counts as complete.
- Produces: `library._source_key(source: str) -> tuple | None`: `(service.NAME, kind, id)` through `imports.parse`, else `("YouTube Music", kind, id)` through `_yt_link(source, list_first=True)`, else `None`.
- Produces: `Library._update_from_source(self, pid: str, info: dict) -> None`: adds, refreshes, shows the message, matches only the added songs.

Messages (English / Indonesian), with the user's own playlist name:

| When | English | Indonesian |
| :--- | :--- | :--- |
| Added | `{n} new song added to “{name}”` / `{n} new songs added to “{name}”` | `{n} lagu baru ditambahkan ke “{name}”` |
| None | `No new songs for “{name}”` | `Tidak ada lagu baru untuk “{name}”` |
| Partial read, after either, separated by `. ` | `Some new songs may not have been read yet.` | `Mungkin ada lagu baru yang belum terbaca.` |

- [ ] **Step 1: Write the failing tests** in `LibraryStage4Tests` (import `tr`, `trn` from `senada.i18n`)

```python
def paste(self, tracks, link=SOURCE, **page):
    info = {"name": "From Spotify", "source": SOURCE, "tracks": tracks, **page}
    with mock.patch.object(spotify_import, "fetch", return_value=info), \
         mock.patch.object(self.library, "matchTracks") as match:
        self.library.importLink(link)
    return match

def test_pasting_the_link_again_adds_only_the_new_songs(self):
    self.paste(songs("a", "b"))
    pid = self.created[0]
    self.library.renamePlaylist(pid, "Santai")
    self.library.removeFromPlaylist(pid, "spotify:track:a")
    match = self.paste(songs("a", "b", "c"), link=SOURCE + "?si=123")
    self.assertEqual(len(self.store.playlists()), 1)
    pl = self.store.playlist(pid)
    self.assertEqual((pl["name"], [t["id"] for t in pl["tracks"]]), ("Santai", ["b", "c"]))
    self.assertEqual([t["id"] for t in match.call_args.args[0]], ["c"])
    self.assertEqual(self.created, [pid, pid])  # opened again
    self.assertEqual(self.toasts[-1], trn("{n} new song added to “{name}”", "{n} new songs added to “{name}”", 1, name="Santai"))

def test_pasting_again_without_new_songs(self):
    self.paste(songs("a"))
    match = self.paste(songs("a"))
    self.assertEqual(len(self.store.playlists()), 1)
    match.assert_not_called()
    self.assertEqual(self.toasts[-1], tr("No new songs for “{name}”", name="From Spotify"))

def test_a_partial_read_is_said_and_cuts_nothing(self):
    self.paste(songs("a", "b", "c"))
    self.paste(songs("a"), complete=False)
    self.assertEqual(len(self.store.playlist(self.created[0])["tracks"]), 3)
    self.assertTrue(self.toasts[-1].endswith(tr("Some new songs may not have been read yet.")))

def test_an_empty_or_failed_read_changes_nothing(self):
    self.paste(songs("a"))
    before = self.store.snapshot()
    self.paste([])
    with mock.patch.object(spotify_import, "fetch", side_effect=spotify_import.SpotifyImportError("down")):
        self.library.importLink(SOURCE)
    self.assertEqual(self.store.snapshot(), before)
    self.assertEqual(self.toasts[-1], "down")

def test_the_newest_of_several_is_updated_and_sync_updates_its_own(self):
    old = self.store.create_playlist("Old", songs("a"), source=SOURCE)
    new = self.store.create_playlist("New", songs("a"), source=SOURCE)
    self.paste(songs("a", "b"))
    self.assertEqual([len(self.store.playlist(p)["tracks"]) for p in (old, new)], [1, 2])
    with mock.patch.object(spotify_import, "fetch", return_value={"tracks": songs("c")}), \
         mock.patch.object(self.library, "matchTracks"):
        self.library.syncImportedPlaylist(old)
    self.assertEqual([t["id"] for t in self.store.playlist(old)["tracks"]], ["a", "c"])

def test_a_deleted_playlist_is_imported_anew(self):
    self.paste(songs("a"))
    self.library.deletePlaylist(self.created[0])
    self.paste(songs("a", "b"))
    self.assertEqual(len(self.store.playlist(self.created[-1])["tracks"]), 2)

def test_a_playlist_deleted_while_syncing_stays_deleted(self):
    pid = self.store.create_playlist("Mine", songs("a"), source=SOURCE)
    def fetch(*_):
        self.store.delete_playlist(pid)
        return {"tracks": songs("a", "b")}
    with mock.patch.object(spotify_import, "fetch", side_effect=fetch), \
         mock.patch.object(self.library, "matchTracks") as match:
        self.library.syncImportedPlaylist(pid)
    self.assertEqual(self.store.playlists(), [])
    match.assert_not_called()
    self.assertEqual(len(self.toasts), 1)  # only "Syncing…"

def test_a_youtube_playlist_pasted_again(self):
    link = "https://music.youtube.com/playlist?list=PL1"
    for ids in ("a", "ab"):
        page = {"name": "YT", "source": link, "tracks": [make_track(f"yt:track:{i}", i) for i in ids]}
        with mock.patch.object(lib, "youtube_collection", return_value=page), \
             mock.patch.object(self.library, "matchTracks"):
            self.library.importLink(link + "&si=9")
    self.assertEqual([p["count"] for p in self.store.playlists()], [2])

def test_two_reads_of_one_link_at_once_make_one_playlist(self):
    waiting = []
    self.library.worker = mock.Mock(run=lambda fn, ok, fail: waiting.append((fn, ok)))
    page = {"name": "X", "source": SOURCE, "tracks": songs("a", "b")}
    with mock.patch.object(spotify_import, "fetch", return_value=page), \
         mock.patch.object(self.library, "matchTracks"):
        self.library.importLink(SOURCE)
        self.library.importLink(SOURCE)
        results = [(ok, fn()) for fn, ok in waiting]
        for ok, result in results:
            ok(result)
    self.assertEqual([p["count"] for p in self.store.playlists()], [2])
```

In `tests/test_service_imports.py`: next to the existing `assertIn("first 1", page["note"])` add `self.assertFalse(page["complete"])`; next to the first `assertNotIn("first", page["note"])` add `self.assertTrue(page["complete"])`. Add a Spotify test patching `_entity` and `_full_playlist` (third value `False`) that asserts `page["complete"]` is `False`. Short links need no new test: `test_short_links_are_followed` covers reading them, and the match uses the page's `source`, not the pasted text.

- [ ] **Step 2: Run them and see them fail**

Run: `python -m unittest tests.test_stage4 tests.test_service_imports`
Expected: failures for two playlists where one is expected, and for the missing `complete`.

- [ ] **Step 3: Implement.** `importCollection` looks through `store.playlists()` (newest first) for an equal, non-`None` `_source_key`; if found it calls `_update_from_source` and emits `playlistCreated(pid)`, else it imports as today. `syncImportedPlaylist` keeps its checks and its "No songs found when syncing" message, then calls `_update_from_source`. When `add_source_tracks` returns `None`, return without a message. Remove `replace_playlist_tracks`, its test, and the translation of `Synced {n} songs into “{name}”`.

- [ ] **Step 4: Run them and see them pass** (same command, expected `OK`). Both existing sync tests must pass unchanged.

- [ ] **Step 5: Commit**

```bash
git add senada/library.py senada/store.py senada/import_common.py senada/spotify_import.py senada/translations.py tests/test_stage4.py tests/test_service_imports.py
git commit -m "feat(import): add only the new songs when a playlist link is pasted again"
```

### Task 3: Say so in the app and the guide

**Files:**
- Modify: `qml/LibraryPage.qml` (import box), `qml/SettingsDialog.qml` ("Import a playlist" block)
- Modify: `senada/translations.py`, `senada/changelog.py`, `docs/GUIDE.md`

Text (English / Indonesian):
- Hint: `Paste the same link again later to add the songs that are new in it.` / `Tempel link yang sama lagi nanti untuk menambahkan lagu yang baru.`
- Changelog `next` → `new`: `Paste the link of a playlist you already imported to add only its new songs. Your own songs, order and removals stay, also with “Sync from source”.` / `Tempel link playlist yang sudah pernah diimpor untuk menambahkan lagu barunya saja. Lagu tambahanmu, urutan, dan lagu yang kamu hapus tetap seperti semula, juga lewat “Sinkronkan dari sumber”.`
- Guide, after the paragraph that says the playlist appears in the sidebar, in both languages: `Added songs to the playlist since? Paste the same link again: only the new songs are added, at the end. Songs you added, moved or removed in Senada stay that way.` / `Sudah menambah lagu di playlist aslinya? Tempel link yang sama lagi: hanya lagu baru yang ditambahkan, di bagian akhir. Lagu yang kamu tambah, pindahkan, atau hapus di Senada tetap seperti itu.`

- [ ] **Step 1: Add the text.** In Settings, append the hint as its own `I18n.t(...)` after the current hint, with a space. In the Library import box, put it on a line under the field (`Theme.dim`, 12 px, wrapping) and let the box's height follow both lines.
- [ ] **Step 2: Run the whole suite**

Run: `python -m unittest discover -s tests` and `git diff --check`
Expected: `OK`, and no output from `git diff --check`.

- [ ] **Step 3: See it in the app.** With a temporary `XDG_CONFIG_HOME`, `XDG_CACHE_HOME` and `XDG_DATA_HOME` so the real library is untouched, check the Library import box at 1280×800 and 900×600 in light and dark. Import a real public Spotify playlist, remove one song in Senada and one uri from `sourceUris` plus `tracks` in that `library.json` while the app is closed (this stands for a song added on Spotify), then paste the link again: exactly that second song is added at the end, and the first stays out.
- [ ] **Step 4: Commit and push**

```bash
git add qml/LibraryPage.qml qml/SettingsDialog.qml senada/translations.py senada/changelog.py docs/GUIDE.md
git commit -m "docs(import): explain adding new songs by pasting a link again"
git push
```
