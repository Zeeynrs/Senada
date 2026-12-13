# Senada - Complete guide / Panduan lengkap

[Back to README / Kembali ke README](../README.md)

Installation, features, playlist imports, privacy, troubleshooting and development.
Instalasi, fitur, impor playlist, privasi, pemecahan masalah, dan pengembangan.

**[English](#english)** | **[Bahasa Indonesia](#bahasa-indonesia)**

---

<a id="english"></a>

## English

> [**Download for Windows**](#en-windows) · [**Install on Linux**](#en-linux) · [Features](#en-features) · [How to use](#en-usage) · [Privacy](#en-privacy) · [Troubleshooting](#en-troubleshooting) · [For developers](#en-dev) · [Baca dalam Bahasa Indonesia ↓](#bahasa-indonesia)

<a id="en-features"></a>

### ✨ Why Senada?

<table>
  <tr>
    <td width="33%" valign="top"><h4>🎧 No account, no ads</h4>Open it and play. No Spotify Premium, no login, no cookies. Audio is played by MPV, so YouTube's ad player is never loaded.</td>
    <td width="33%" valign="top"><h4>🎤 Lyrics, word by word</h4>Synced lyrics from seven sources. Karaoke fills each word as it is sung, with the romanization or a translation under the line if you like.</td>
    <td width="33%" valign="top"><h4>📥 Bring your playlists</h4>Paste a playlist or album link from Spotify, Apple Music, Deezer, TIDAL, SoundCloud or YouTube Music and it is copied into your library.</td>
  </tr>
  <tr>
    <td valign="top"><h4>🏝️ Dynamic island</h4>A mini player at the top of the screen while Senada is minimized, or any time with <code>Ctrl+M</code>.</td>
    <td valign="top"><h4>🖼️ Share the lyrics</h4>Pick a few lines and Senada turns them into a picture with the cover, ready for a story or a chat.</td>
    <td valign="top"><h4>🎨 Takes the song's colour</h4>The accent, the floating player bar and the full-screen player follow the cover that is playing. Or pick one of 12 colors.</td>
  </tr>
  <tr>
    <td valign="top"><h4>⌨️ Media keys everywhere</h4>Keyboard media keys, the Windows volume flyout, the lock screen, headset buttons and MPRIS on Linux.</td>
    <td valign="top"><h4>🌙 Made for long listening</h4>Even loudness between songs, skip long silences, a sleep timer that fades out, and gapless playback.</td>
    <td valign="top"><h4>💾 Stays on your computer</h4>Liked songs, playlists, history and offline songs are stored locally. The Windows version updates itself.</td>
  </tr>
</table>

<details>
<summary><b>Everything Senada can do</b></summary>

**🎵 Music**
- Home, search, albums, artists and playlists from the **YouTube Music** catalog: new releases, trending, charts and community mixes.
- **Daily Mixes** on Home: up to six mixes made new each day from the songs you play most, with songs you know and new ones from YouTube Music. They appear once you have listened to a few songs. A mix changes the next day: *Save as playlist* on its page keeps it.
- **Import** public playlists and albums from **Spotify, Apple Music, Deezer, TIDAL and SoundCloud** (each song is matched on YouTube Music) and from **YouTube Music** (songs play right away). Paste the same link again later to add only the songs that are new.
- **Search by lyrics**: only remember a line? Type it in *Search* and pick **Lyrics** (Senada also offers it when what you type looks like a line, for example in quotes). Each song found shows the line with your words picked out, and plays from just before it. Lyrics already on your computer are searched first.
- **Radio**: right-click a song → *Play radio from this song*.
- **The queue**: the button next to shuffle adds all songs of a playlist, an album or a Daily Mix to it. Drag a song in *Up next* up or down to where you want it.
- **Favorite parts**: mark the part of a song you love most (a chorus, a drop, a solo), up to three per song. Pick its lines in the lyrics (the **share** button → *Save as favorite part*), or use **⋯** in the player bar → *Favorite parts* → *Mark start* and *Mark end* while it plays. They glow on the seek bar. Play just that part, once or on a loop, or play the favorite parts of a playlist, an album, your liked songs or the queue: a medley of only those parts, one after the other, crossfaded if the crossfade is on. Seek outside a part or pick another song and whole songs play again.
- **Offline songs**: download a song, playlist or album and play it without internet, with its cover and lyrics (*right-click → Download for offline*).
- The next song is prepared in advance, so songs change without a gap.
- If a song will not play, Senada tries another upload of it, and otherwise moves on: the queue never gets stuck.
- **Local files**: add your music folders (*Settings → Profile & Library*) and play your own MP3, FLAC, M4A, OGG and other files in the same queue, with their tags, covers and `.lrc` lyrics.

**🎤 Lyrics**
- **Synced lyrics** from **BetterLyrics, LyricsPlus, LRCLIB, KuGou, QQ Music, YouTube Music and NetEase**. *Automatic* tries them in turn, word-timed sources first; or pick one in *Settings → Lyrics* or from the button under the lyrics.
- **Word-by-word karaoke**: where the lyrics are timed per word, the sung line fills in with the singer.
- **Duets**: where the lyrics say who sings, the lead voice is on the left, the other on the right and lines sung together in the middle. Backing vocals show smaller under their line.
- **Under each line**: the **romanization** (Japanese and Korean in Latin letters) or a **translation** (English from BetterLyrics, or Google Translate into the app's language if you switch it on).
- **Share lyrics**: pick up to 8 lines and get a 1080 × 1350 picture with the cover, title and artist, to copy or save.
- Your choice of size, font, alignment, how the sung line stands out (bright, glow or karaoke, with words that wipe, rise or pop) and how the lines move. Click a line to jump there.

**🎛️ Sound**
- **Equalizer** (six bands and presets) and **tempo**, with or without keeping the pitch.
- **Even out loudness**: every song plays at about the same volume (−14 LUFS).
- **Skip silence**: long silences at the start or end of a song go by in a flash, and the lyrics stay in time.
- **Karaoke mode**: the microphone under the lyrics (or *Remove vocals* in the audio menu) takes the singer's voice out, so you can sing along. The bass stays; how much of the voice goes depends on how the song is mixed. It switches off when Senada closes.
- **Sleep timer**: the moon in the player bar stops the music after 15 minutes to 2 hours, or at the end of the song, fading out gently.
- **Crossfade**: the next song fades in over the last 1–12 seconds of the one playing (off: gapless).

**📚 Your library**
- Liked songs, your own playlists, saved albums / artists / playlists and history.
- Stored on your computer: `%APPDATA%\Senada\library.json` (Windows) or `~/.config/senada/library.json` (Linux).
- **Back up and restore** (*Settings → Profile & Library*): everything above plus your settings in one file, to keep safe or move to another computer. Restoring adds what is missing or replaces the library. Senada also keeps a weekly copy on its own.

**🎨 Look and feel**
- English (default) and Indonesian, switched without a restart.
- Light and dark themes that follow Windows, KDE or GNOME, or that you pick yourself.
- 12 accent colors (Mint, Indigo, Sky, Aurora, Sunset, Ocean, Forest, Berry, Amber, Rose, Carbon, Chrome), or **Follow the song**: the whole app takes the colour of the cover that is playing.
- **Player bar**: docked along the bottom, or **floating** as a rounded card that takes on the song's blurred cover and colour.
- **Full-screen player** in five styles: **Visualizer** with the cover and audio spectrum, **Vinyl record** with a tonearm, a magazine **Poster**, **Desktop** with a cover flow, and **Orbit** with a circular cover, radial playback and volume controls, and the artist's albums in an arc. Desktop and Orbit share a draggable queue, a search dock, and a glowing frame with a blurred cover or silent music video as the wallpaper.
- **Seek bar styles**: a line, a wave, a waveform or dots.
- The **mini player** has three styles (Classic, Sound wave and Vinyl notch). It tucks into the top edge after a while (5–15 s, or never). The vinyl notch always sits in the top edge with the cover, the sung line, a spinning record and sound bars under it, and opens to the controls and the lyrics when you point at it.
- **Glass effect** (optional): choose *Album cover* or *Transparent* (acrylic on Windows 11, blur on Hyprland / KDE) in *Settings → Appearance → Glass effect*. **Liquid Glass is temporarily disabled while it is being reworked**; saved Liquid Glass preferences use the standard appearance.
- Settings with search, and a **What's new** page with the changes in each release.

**🖥️ Fits your desktop**
- **Windows**: one-click installer with automatic updates; media keys, the volume flyout and the lock screen show and control Senada; an optional **tray icon** that keeps the music playing when you close the window.
- **Linux**: MPRIS (`playerctl`, media keys, Hyprlock, Waybar), Wayland / Hyprland and X11.
- **One Senada at a time**: opening it again brings the running one forward.
- **Discord Rich Presence** (optional): "Listening to Senada" with the song, cover and a progress bar on your profile.
- **Scrobbling** to Libre.fm (and Last.fm) from *Settings → Scrobbling*.
- **Phone remote**: scan a QR code in *Settings → Phone remote* and control Senada from your phone's browser on the same Wi-Fi.
- **Listen together**: friends scan a code of their own (*Settings → Phone remote → Listen together*), search for songs and add them to the queue with their name. They cannot pause, skip or change the volume, and each phone has at most 3 songs waiting.
- **Your stats**: minutes listened, top songs and artists, per day or month, counted on this device only. The daily streak has a glowing vinyl emblem that evolves at **1, 7, 30, 100, 200 and 500 days**. It lights up after a qualifying listen today (30 seconds, or half of a shorter song), including while the song is still playing. Until then it stays dormant, even if yesterday's streak is still connected. Your personal best and next evolution are shown beside it.

</details>

### ⬇️ Install

<a id="en-windows"></a>

#### 🪟 Windows 10 / 11

1. Download **`Senada-Setup-<version>.exe`** from the [**latest release**](https://github.com/Zeeynrs/Senada/releases/latest).
2. Run it. If *"Windows protected your PC"* (SmartScreen) appears, click **More info → Run anyway**: the installer is not signed with a code-signing certificate yet.
3. Choose **Install for me only** (no admin rights needed) and follow the wizard.
4. Open **Senada** from the Start menu.

Everything is included: Python, PySide6, **mpv**, **yt-dlp** and **deno** (which yt-dlp needs for YouTube). Senada goes to `%LOCALAPPDATA%\Programs\Senada`.

**Updates** — Senada looks for a new release when it opens and every 6 hours (or *Settings → Updates → Check for updates*). Click **Update**: the update is downloaded, checked (size and SHA-256) and installed, and Senada opens again by itself. When a release changes only Senada itself (not Python, Qt or the libraries inside it), that is a small app update of a few hundred KB, kept in `%LOCALAPPDATA%\Senada\app`; otherwise it is the full installer.

**Uninstall** — *Windows Settings → Apps → Senada → Uninstall*. Your library and settings in `%APPDATA%\Senada` are kept.

<a id="en-linux"></a>

#### 🐧 Linux

**Quick install (every distro, recommended):**

```bash
curl -fsSL https://raw.githubusercontent.com/Zeeynrs/Senada/main/install.sh | bash
```

The script installs what Senada needs with your package manager (pacman, apt, dnf, zypper, xbps, apk), then adds the `senada` command and a menu entry. Remove it any time with `./install.sh --uninstall`.

<details>
<summary><b>Manual clone</b></summary>

```bash
git clone https://github.com/Zeeynrs/Senada.git
cd Senada
./install.sh
```
</details>

<details>
<summary><b>Arch Linux & derivatives</b> (EndeavourOS, CachyOS, Manjaro, …)</summary>

```bash
git clone https://github.com/Zeeynrs/Senada.git
cd Senada
makepkg -si
```
</details>

Start it with `senada` or from your app launcher (Rofi, Wofi, tofi, KDE, GNOME, …).

<a id="en-usage"></a>

### 🚀 How to use

1. Open Senada: you land on Home, no login screen.
2. **Search** songs, artists, albums or playlists (`Ctrl+F`). You can also paste a link from YouTube Music, Spotify, Apple Music, Deezer, TIDAL or SoundCloud there.
3. Click **♡** in the player bar to keep a song in *Liked Songs*, or **♡** on an album / playlist / artist page to save it to your library.
4. Make a playlist with the **+** in the sidebar, or right-click a song → *Add to playlist*.

#### 📥 Bring your playlists

Open **Library → Import playlist** (or *Settings → Profile & Library*), paste a link and click **Import**. The playlist appears in the sidebar.

Added songs to the playlist since? Paste the same link again: only the new songs are added, at the end. Songs you added, moved or removed in Senada stay that way.

| From | Link | What happens |
| :--- | :--- | :--- |
| **YouTube Music** / YouTube | `music.youtube.com/playlist?list=…`, an album link, or a song link copied while playing from a playlist | Copied as it is; songs play right away. Up to 5,000 songs. |
| **Spotify** | `open.spotify.com/playlist/…` or `…/album/…` | Each song is matched on YouTube Music in the background. Up to 10,000 songs. |
| **Apple Music** | `music.apple.com/…/playlist/…` or `…/album/…` | Matched on YouTube Music. Albums in full; a playlist up to the first 100 songs or so (what its page shows). |
| **Deezer** | `deezer.com/…/playlist/…` or `…/album/…`, also `link.deezer.com` short links | Matched on YouTube Music. The whole playlist, read from Deezer's public API. |
| **TIDAL** | `tidal.com/browse/playlist/…` or `…/album/…` | Matched on YouTube Music. Read from TIDAL's embed player, which does not give song lengths, so a few matches may need a check. |
| **SoundCloud** | `soundcloud.com/<user>/sets/…` | Matched on YouTube Music. Many SoundCloud uploads (remixes, demos) are not there and get the **?** mark. |

The playlist must be **public** (or unlisted on YouTube). *Liked Songs* on Spotify or YouTube Music are private, so they cannot be read without a login: copy those songs into a public playlist and import that.

For imports from these services, title, artist and length are compared, and other versions (live, cover, karaoke, remix, slowed / sped up) are avoided unless that is what the song is. A song Senada is unsure about gets a **?** mark: click it (or right-click → *Pick another version…*) to see every candidate with its score, listen to them and pick the right one. Your choice is remembered.

#### 🎤 Lyrics

- Open them with the lyrics button in the player bar, or in the full-screen player (`Ctrl+L`).
- *Settings → Lyrics → Sung line → Karaoke* fills each word as it is sung. Lyrics timed only per line are filled evenly, which is a guess: on *Automatic*, Senada picks lyrics timed per word where a source has them (LyricsPlus, QQ Music and NetEase have them for many songs).
- With karaoke, *Word effect* lets the sung words only fill in (*Wipe*), lift a little as they are sung (*Rise*) or swell while they are sung (*Pop*).
- *Line motion*: the lyrics *Slide* on to the next line, *Spring* after it (the lines further down a moment later) or jump there with *No motion*. *Depth blur* blurs the lines away from the sung one.
- In an instrumental break, and before the first line, three dots fill up until the singing comes back (*Dots in breaks*).
- *Settings → Lyrics → Under each line* adds the romanization or a translation.
- The **share** button at the bottom right of the lyrics makes a picture: click lines to pick them, choose a background (cover, song colour or dark), then **Copy image** or **Save image** (saved in `Pictures/Senada`).

#### 🏝️ Mini player

Minimize Senada while a song plays and the mini player appears at the top centre of the screen. The arrow opens it wider with the seek bar, previous / next and the lyrics; the open button next to it (or a double-click) brings Senada back. Drag it to move it. The button next to *Full screen* in the player bar, or `Ctrl+M`, opens it any time; on Hyprland, which has no minimize, that is the way to get it. Turn it off in *Settings → Appearance → Mini player*.

#### 🌙 Sleep timer, tray and sound

- **Sleep timer**: click the moon in the player bar and pick 15 minutes to 2 hours, or *End of this song*.
- **Tray icon** (*Settings → Appearance*): play / pause, skip, open and quit from next to the clock. With *Keep playing when closed*, the close button leaves Senada playing there; quit with `Ctrl+Q` or from the tray menu.
- **Even out loudness** and **Skip silence** are in *Settings → Audio*.

#### ⌨️ Keyboard shortcuts

| Key | Action |
| :--- | :--- |
| `Space` | Play / pause |
| `Ctrl+→` / `Ctrl+←` | Next / previous song |
| `Ctrl+↑` / `Ctrl+↓` | Volume up / down |
| `Ctrl+L` | Open / close the full-screen player |
| `Ctrl+M` | Mini player |
| `Ctrl+F` | Search |
| `Ctrl+B` | Show / hide the sidebar |
| `Alt+←` / `Alt+→` | Back / forward |
| `Ctrl+,` | Settings |
| `Ctrl+Q` | Quit |

Media keys on the keyboard and headset work too, also while Senada is in the background.

<a id="en-privacy"></a>

### 🔒 Privacy

Senada has no account and no server of its own, and it collects nothing. It only talks to:

| Service | When | What it gets |
| :--- | :--- | :--- |
| **YouTube Music** | Browsing, searching, playing, and once a day for your Daily Mixes | Your searches, the songs you play and a few of the songs you play most, like any visitor |
| **Lyrics sources** (BetterLyrics, LyricsPlus, LRCLIB, KuGou, QQ Music, NetEase, YouTube Music) | A song starts | Which song it is: title, artist and length (YouTube Music: its video id; LyricsPlus: that id too) |
| **LRCLIB, NetEase, YouTube Music** | Only when you search by lyrics (*Search → Lyrics*) | The words you typed, and the title, artist and length of the songs they may be from |
| **Spotify** | Only when you import a Spotify link | The public playlist or album link |
| **Apple Music, Deezer, TIDAL, SoundCloud** | Only when you import a link from that service | The public playlist or album link |
| **Google Translate** | Only if you switch on translation with it | The text of the lyrics |
| **Discord** (the app on your computer) | Only if you switch on Rich Presence | The song you are playing |
| **Libre.fm / Last.fm** | Only if you connect an account | The songs you play (title, artist, album, length) |
| **GitHub** | Looking for updates | Nothing but the request |

Your library, settings, listening stats and offline songs stay on your computer. The phone remote only answers on your own network, to a link with a random key.

<a id="en-troubleshooting"></a>

### 🛠️ Troubleshooting

<details>
<summary><b>Songs will not play</b></summary>

Senada streams audio from YouTube with `yt-dlp`.
- *"YouTube is limiting requests from this network for now"* / *"Sign in to confirm you're not a bot"*: YouTube is temporarily limiting your network. Wait a while, or try another network or a VPN.
- If YouTube changed something recently, update `yt-dlp`:
  - Windows (installer): `"%LOCALAPPDATA%\Programs\Senada\bin\yt-dlp.exe" -U`
  - Linux: with your package manager, or `yt-dlp -U`
- Still silent? **Settings → About → Logs → Open folder** shows `senada.log` and `mpv.log`; attach them when you report the problem.
</details>

<details>
<summary><b>A song has no lyrics, or the wrong ones</b></summary>

Pick another source with the button under the lyrics: each source has different songs. *Automatic* stops at the first one with synced lyrics.
</details>

<details>
<summary><b>Windows will not open the installer</b></summary>

Click **More info → Run anyway** on the SmartScreen prompt.
</details>

<details>
<summary><b>Where is my data?</b></summary>

| | Windows | Linux |
| :--- | :--- | :--- |
| Library & settings | `%APPDATA%\Senada` | `~/.config/senada` |
| Automatic backups | `%APPDATA%\Senada\backups` | `~/.config/senada/backups` |
| Offline songs | `%USERPROFILE%\Music\Senada` | `~/Music/Senada` |
| Shared lyrics pictures | `%USERPROFILE%\Pictures\Senada` | `~/Pictures/Senada` |
| Cache | `%LOCALAPPDATA%\Senada\Cache` | `~/.cache/senada` |
| Logs | `%LOCALAPPDATA%\Senada\logs` | `~/.cache/senada/logs` |
</details>

<a id="en-dev"></a>

### 👩‍💻 For developers

Senada is Python + Qt Quick (PySide6 / QML). App code is in `senada/`, the interface in `qml/`, Windows packaging in `packaging/windows/`.

The Liquid Glass shader is included precompiled. See [shader development](../qml/shaders/README.md) to rebuild it after editing the GLSL source.

<details>
<summary><b>Run from source on Windows</b></summary>

1. Install **Python 3.11+** from [python.org](https://www.python.org/downloads/) (tick *Add python.exe to PATH*).
2. `git clone https://github.com/Zeeynrs/Senada.git`
3. Put `mpv.exe` and `yt-dlp.exe` in `bin\`, or install them with [Scoop](https://scoop.sh): `scoop bucket add extras`, then `scoop install mpv yt-dlp`.
4. Double-click **`senada.bat`**. The first time, it creates `.venv` and installs PySide6 (and the packages for the Windows media controls).

This copy updates with the *Update* button in the app (through `git`, needs Git for Windows). MPRIS does not exist on Windows; the visualizer needs `cava.exe` in `bin\` (optional).
</details>

<details>
<summary><b>Tests</b></summary>

```bash
python -m unittest discover -s tests
```
</details>

<details>
<summary><b>Build the Windows installer</b></summary>

Needs Python 3.11+ and [Inno Setup 6](https://jrsoftware.org/isinfo.php) (`winget install JRSoftware.InnoSetup`):

```powershell
powershell -ExecutionPolicy Bypass -File packaging\windows\build.ps1
```

The result is `packaging\windows\dist\Senada-Setup-<version>.exe`. Add `-SkipInstaller` for just the portable `dist\Senada\` folder.
</details>

<details>
<summary><b>Release a new version</b></summary>

1. Raise `__version__` in `senada/__init__.py`, and move the *next* entry in `senada/changelog.py` (the *What's new* page) to the new version. Commit.
2. `git tag v<version>` and `git push origin v<version>`.
3. The [`windows-installer.yml`](../.github/workflows/windows-installer.yml) workflow builds the installer and the app update (`Senada-App-<version>-<runtime>.zip`) and attaches both to the release. Installed copies offer the update by themselves, and take the app update when their Python, Qt and libraries match (the versions in `packaging/windows/requirements-build.txt` are pinned for that).
</details>

<details>
<summary><b>Code signing (optional)</b></summary>

When one of these is set, `build.ps1` signs `Senada.exe`, the installer and the uninstaller (SHA-256 + timestamp) with `packaging\windows\sign.ps1`:

| Variable | Value |
| :--- | :--- |
| `SENADA_SIGN_PFX` | path to the `.pfx` certificate |
| `SENADA_SIGN_PFX_BASE64` | the `.pfx` in base64 (for GitHub Actions secrets) |
| `SENADA_SIGN_THUMBPRINT` | certificate thumbprint in `Cert:\CurrentUser\My` |
| `SENADA_SIGN_PASSWORD` | `.pfx` password |

On GitHub Actions, add the `SENADA_SIGN_PFX_BASE64` and `SENADA_SIGN_PASSWORD` secrets. Without them the installer is still built, just unsigned.
</details>

### 🙏 Credits

Senada stands on great free software and services: [mpv](https://mpv.io), [yt-dlp](https://github.com/yt-dlp/yt-dlp), [Qt for Python](https://www.qt.io/qt-for-python), [cava](https://github.com/karlstav/cava), and the lyrics of [BetterLyrics](https://betterlyrics.org), [LRCLIB](https://lrclib.net), LyricsPlus, KuGou, QQ Music, NetEase Cloud Music and YouTube Music. Senada is not affiliated with YouTube, Google, Spotify or any of these services.

### 📄 License

[GNU General Public License v3.0](../LICENSE).

---

<a id="bahasa-indonesia"></a>

## Bahasa Indonesia

> [**Unduh untuk Windows**](#id-windows) · [**Pasang di Linux**](#id-linux) · [Fitur](#id-fitur) · [Cara pakai](#id-cara-pakai) · [Privasi](#id-privasi) · [Pemecahan masalah](#id-masalah) · [Untuk pengembang](#id-pengembang) · [Read in English ↑](#english)

<a id="id-fitur"></a>

### ✨ Kenapa Senada?

<table>
  <tr>
    <td width="33%" valign="top"><h4>🎧 Tanpa akun, tanpa iklan</h4>Buka lalu putar. Tidak perlu Spotify Premium, login, atau cookie. Audio diputar oleh MPV, jadi pemutar iklan YouTube tidak pernah dimuat.</td>
    <td width="33%" valign="top"><h4>🎤 Lirik, kata demi kata</h4>Lirik tersinkron dari tujuh sumber. Karaoke mengisi setiap kata saat dinyanyikan, dengan romanisasi atau terjemahan di bawah baris kalau kamu mau.</td>
    <td width="33%" valign="top"><h4>📥 Bawa playlist-mu</h4>Tempel link playlist atau album dari Spotify, Apple Music, Deezer, TIDAL, SoundCloud, atau YouTube Music, dan isinya disalin ke library-mu.</td>
  </tr>
  <tr>
    <td valign="top"><h4>🏝️ Dynamic island</h4>Pemutar mini di atas layar saat Senada diminimalkan, atau kapan saja dengan <code>Ctrl+M</code>.</td>
    <td valign="top"><h4>🖼️ Bagikan liriknya</h4>Pilih beberapa baris dan Senada menjadikannya gambar dengan cover lagunya, siap untuk story atau chat.</td>
    <td valign="top"><h4>🎨 Ikut warna lagu</h4>Warna aksen, player bar mengambang, dan player layar penuh mengikuti cover yang diputar. Atau pilih satu dari 12 warna.</td>
  </tr>
  <tr>
    <td valign="top"><h4>⌨️ Tombol media di mana saja</h4>Tombol media di keyboard, flyout volume Windows, layar kunci, tombol headset, dan MPRIS di Linux.</td>
    <td valign="top"><h4>🌙 Nyaman didengar lama</h4>Volume antarlagu disamakan, hening panjang dilewati, timer tidur yang mengecil perlahan, dan pemutaran tanpa jeda.</td>
    <td valign="top"><h4>💾 Tetap di komputermu</h4>Lagu disukai, playlist, riwayat, dan lagu offline disimpan di komputermu. Versi Windows memperbarui dirinya sendiri.</td>
  </tr>
</table>

<details>
<summary><b>Semua yang bisa dilakukan Senada</b></summary>

**🎵 Musik**
- Beranda, pencarian, album, artis, dan playlist dari katalog **YouTube Music**: rilis baru, trending, tangga lagu, dan mix komunitas.
- **Mix Harian** di Beranda: sampai enam mix yang dibuat baru tiap hari dari lagu yang paling sering kamu putar, berisi lagu yang sudah kamu kenal dan lagu baru dari YouTube Music. Mix muncul setelah kamu mendengarkan beberapa lagu. Isinya berganti keesokan harinya: *Simpan sebagai playlist* di halamannya membuat mix itu tetap ada.
- **Impor** playlist dan album publik dari **Spotify, Apple Music, Deezer, TIDAL, dan SoundCloud** (setiap lagu dicocokkan di YouTube Music) dan dari **YouTube Music** (lagu langsung bisa diputar). Tempel link yang sama lagi nanti untuk menambahkan lagu barunya saja.
- **Cari dari lirik**: cuma ingat satu baris? Ketik di *Cari* lalu pilih **Lirik** (Senada juga menawarkannya kalau yang kamu ketik terlihat seperti baris lagu, misalnya diberi tanda kutip). Setiap lagu yang ketemu menampilkan barisnya dengan kata-katamu ditandai, dan diputar dari sesaat sebelum baris itu. Lirik yang sudah ada di komputermu dicari lebih dulu.
- **Radio**: klik kanan lagu → *Putar radio dari lagu ini*.
- **Antrean**: tombol di samping acak menambahkan semua lagu dari playlist, album, atau Mix Harian ke antrean. Seret lagu di *Berikutnya* naik atau turun ke posisi yang kamu mau.
- **Bagian favorit**: tandai bagian lagu yang paling kamu suka (reff, drop, atau solo), hingga tiga per lagu. Pilih barisnya di lirik (tombol **bagikan** → *Simpan sebagai bagian favorit*), atau pakai **⋯** di bilah pemutar → *Bagian favorit* → *Tandai awal* lalu *Tandai akhir* saat lagunya diputar. Bagian itu menyala di bilah progres. Putar bagian itu saja, sekali atau berulang, atau putar bagian favorit dari playlist, album, lagu yang disukai, atau antrean: medley yang hanya berisi bagian-bagian itu, satu per satu, dengan crossfade jika crossfade menyala. Geser ke luar bagian itu atau pilih lagu lain, dan lagu diputar utuh lagi.
- **Lagu offline**: unduh lagu, playlist, atau album lalu putar tanpa internet, lengkap dengan sampul dan liriknya (*klik kanan → Unduh untuk offline*).
- Lagu berikutnya disiapkan lebih dulu, jadi perpindahan lagu tanpa jeda.
- Kalau sebuah lagu gagal diputar, Senada mencoba versi unggahan lain, atau melewatinya: antrean tidak pernah macet.
- **File lokal**: tambahkan folder musikmu (*Pengaturan → Profil & Library*) dan putar file MP3, FLAC, M4A, OGG, dan lainnya di antrean yang sama, lengkap dengan tag, cover, dan lirik `.lrc`.

**🎤 Lirik**
- **Lirik tersinkron** dari **BetterLyrics, LyricsPlus, LRCLIB, KuGou, QQ Music, YouTube Music, dan NetEase**. *Otomatis* mencobanya bergantian, sumber yang punya waktu per kata lebih dulu; atau pilih satu di *Pengaturan → Lirik* atau dari tombol di bawah lirik.
- **Karaoke per kata**: jika liriknya punya waktu per kata, baris yang dinyanyikan terisi mengikuti penyanyinya.
- **Duet**: jika liriknya mencatat siapa yang bernyanyi, suara utama ada di kiri, suara lain di kanan, dan baris yang dinyanyikan bersama di tengah. Vokal latar tampil lebih kecil di bawah barisnya.
- **Di bawah tiap baris**: **romanisasi** (lirik Jepang dan Korea dalam huruf Latin) atau **terjemahan** (bahasa Inggris dari BetterLyrics, atau Google Translate ke bahasa aplikasi jika kamu nyalakan).
- **Bagikan lirik**: pilih hingga 8 baris dan dapatkan gambar 1080 × 1350 dengan cover, judul, dan artis, untuk disalin atau disimpan.
- Ukuran, font, perataan, cara baris yang dinyanyikan menonjol (terang, berpendar, atau karaoke, dengan kata yang tersapu, naik, atau berdenyut), dan gerakan barisnya bisa diatur. Klik satu baris untuk lompat ke sana.

**🎛️ Suara**
- **Equalizer** (enam pita dan preset) dan **tempo**, dengan atau tanpa mempertahankan nada.
- **Samakan kerasnya suara**: setiap lagu diputar dengan volume yang kurang lebih sama (−14 LUFS).
- **Lewati hening**: bagian hening yang panjang di awal atau akhir lagu dilewati dalam sekejap, dan lirik tetap sinkron.
- **Mode karaoke**: tombol mikrofon di bawah lirik (atau *Hapus vokal* di menu audio) menghilangkan suara penyanyi, jadi kamu bisa ikut bernyanyi. Bass tetap ada; seberapa banyak vokal yang hilang tergantung mixing lagunya. Mode ini mati saat Senada ditutup.
- **Timer tidur**: ikon bulan di player bar menghentikan musik setelah 15 menit sampai 2 jam, atau di akhir lagu, dengan volume yang mengecil perlahan.
- **Crossfade**: lagu berikutnya masuk perlahan di 1–12 detik terakhir lagu yang sedang diputar (mati: tanpa jeda).

**📚 Library-mu**
- Lagu disukai, playlist buatan sendiri, album / artis / playlist yang disimpan, dan riwayat putar.
- Tersimpan di komputermu: `%APPDATA%\Senada\library.json` (Windows) atau `~/.config/senada/library.json` (Linux).
- **Cadangkan dan pulihkan** (*Pengaturan → Profil & Library*): semua di atas plus pengaturanmu dalam satu file, untuk disimpan dengan aman atau dipindahkan ke komputer lain. Memulihkan menambahkan yang belum ada atau mengganti library. Senada juga menyimpan salinan mingguan dengan sendirinya.

**🎨 Tampilan**
- Bahasa Inggris (bawaan) dan Indonesia, diganti tanpa mulai ulang.
- Tema terang dan gelap yang mengikuti Windows, KDE, atau GNOME, atau dipilih sendiri.
- 12 warna aksen (Mint, Indigo, Langit, Aurora, Senja, Samudra, Hutan, Beri, Amber, Mawar, Karbon, Krom), atau **Ikuti lagu**: seluruh aplikasi mengambil warna cover yang sedang diputar.
- **Player bar**: menempel di bawah, atau **mengambang** sebagai kartu membulat yang ikut berwarna cover lagu yang diburamkan.
- **Player layar penuh** dengan lima gaya: **Visualizer** dengan sampul dan spektrum musik, **Piringan hitam** dengan lengan jarum, **Poster** majalah, **Desktop** dengan cover flow, dan **Orbit** dengan sampul bulat, kontrol putar dan volume melingkar, serta album artis di sisi kanan. Desktop dan Orbit memiliki antrean yang bisa diseret, pencarian, dan bingkai bercahaya dengan latar sampul blur atau video musik tanpa suara.
- **Gaya bilah progres**: garis, gelombang, bentuk gelombang, atau titik-titik.
- **Pemutar mini** punya tiga gaya (Klasik, Gelombang suara, dan Notch vinyl). Setelah beberapa saat (5–15 detik, atau tidak pernah), pemutar mini terselip di tepi atas layar. Notch vinyl selalu menempel di tepi atas dengan sampul, baris yang dinyanyikan, piringan hitam yang berputar, dan batang suara di bawahnya, lalu terbuka menampilkan kontrol dan lirik saat diarahkan kursor.
- **Efek kaca** (opsional): pilih *Sampul album* atau *Transparan* (acrylic di Windows 11, blur di Hyprland / KDE) di *Pengaturan → Tampilan → Efek kaca*. **Liquid Glass dinonaktifkan sementara dan sedang dikembangkan ulang**; pengaturan Liquid Glass yang sudah tersimpan memakai tampilan standar.
- Pengaturan dengan kolom cari, dan halaman **Apa yang baru** berisi perubahan di setiap rilis.

**🖥️ Menyatu dengan desktop**
- **Windows**: installer sekali klik dengan pembaruan otomatis; tombol media, flyout volume, dan layar kunci menampilkan serta mengontrol Senada; **ikon tray** opsional yang membuat musik tetap berputar saat jendela ditutup.
- **Linux**: MPRIS (`playerctl`, tombol media, Hyprlock, Waybar), Wayland / Hyprland dan X11.
- **Satu Senada saja**: membukanya lagi memunculkan jendela yang sudah berjalan.
- **Discord Rich Presence** (opsional): "Listening to Senada" beserta lagu, sampul, dan bilah progres di profilmu.
- **Scrobbling** ke Libre.fm (dan Last.fm) dari *Pengaturan → Scrobbling*.
- **Remote HP**: scan kode QR di *Pengaturan → Remote HP* dan kontrol Senada dari browser HP di Wi-Fi yang sama.
- **Dengar bareng**: teman memindai kode khusus (*Pengaturan → Remote HP → Dengar bareng*), mencari lagu, dan menambahkannya ke antrean dengan nama mereka. Mereka tidak bisa menjeda, melewati lagu, atau mengubah volume, dan tiap HP paling banyak punya 3 lagu yang menunggu.
- **Statistikmu**: menit mendengarkan, lagu dan artis teratas, per hari atau per bulan, dihitung di perangkat ini saja. Streak harian memiliki lambang piringan hitam berpijar yang berevolusi pada **1, 7, 30, 100, 200, dan 500 hari**. Lambang menyala setelah mendengarkan hari ini memenuhi syarat (30 detik, atau separuh lagu pendek), termasuk saat lagu masih diputar. Sebelumnya lambang tetap redup, meskipun streak kemarin masih tersambung. Rekor dan evolusi berikutnya ditampilkan di sampingnya.

</details>

### ⬇️ Instalasi

<a id="id-windows"></a>

#### 🪟 Windows 10 / 11

1. Unduh **`Senada-Setup-<versi>.exe`** dari [**rilis terbaru**](https://github.com/Zeeynrs/Senada/releases/latest).
2. Jalankan. Kalau muncul *"Windows protected your PC"* (SmartScreen), klik **More info → Run anyway**: installer-nya belum ditandatangani dengan sertifikat code signing.
3. Pilih **Install for me only** (tidak perlu hak admin) dan ikuti wizard-nya.
4. Buka **Senada** dari Start menu.

Semua sudah termasuk: Python, PySide6, **mpv**, **yt-dlp**, dan **deno** (yang dibutuhkan yt-dlp untuk YouTube). Senada dipasang di `%LOCALAPPDATA%\Programs\Senada`.

**Pembaruan** — Senada mencari rilis baru saat dibuka dan setiap 6 jam (atau *Pengaturan → Pembaruan → Periksa Pembaruan*). Klik **Perbarui**: update diunduh, diperiksa (ukuran dan SHA-256), lalu dipasang, dan Senada terbuka lagi dengan sendirinya. Kalau rilisnya hanya mengubah Senada sendiri (bukan Python, Qt, atau pustaka di dalamnya), yang diunduh hanya update aplikasi kecil berukuran beberapa ratus KB, disimpan di `%LOCALAPPDATA%\Senada\app`; selain itu installer lengkap.

**Menghapus** — *Settings Windows → Apps → Senada → Uninstall*. Library dan pengaturan di `%APPDATA%\Senada` tetap disimpan.

<a id="id-linux"></a>

#### 🐧 Linux

**Instalasi cepat (semua distro, direkomendasikan):**

```bash
curl -fsSL https://raw.githubusercontent.com/Zeeynrs/Senada/main/install.sh | bash
```

Skrip ini memasang yang dibutuhkan Senada lewat package manager-mu (pacman, apt, dnf, zypper, xbps, apk), lalu menambahkan perintah `senada` dan entri di menu aplikasi. Hapus kapan saja dengan `./install.sh --uninstall`.

<details>
<summary><b>Clone manual</b></summary>

```bash
git clone https://github.com/Zeeynrs/Senada.git
cd Senada
./install.sh
```
</details>

<details>
<summary><b>Arch Linux & turunannya</b> (EndeavourOS, CachyOS, Manjaro, …)</summary>

```bash
git clone https://github.com/Zeeynrs/Senada.git
cd Senada
makepkg -si
```
</details>

Jalankan dengan `senada` atau dari app launcher (Rofi, Wofi, tofi, KDE, GNOME, …).

<a id="id-cara-pakai"></a>

### 🚀 Cara pakai

1. Buka Senada: langsung masuk ke Beranda, tanpa layar login.
2. **Cari** lagu, artis, album, atau playlist (`Ctrl+F`). Link dari YouTube Music, Spotify, Apple Music, Deezer, TIDAL, atau SoundCloud juga bisa ditempel di sana.
3. Klik **♡** di bilah pemutar untuk menyimpan lagu ke *Lagu yang Disukai*, atau **♡** di halaman album / playlist / artis untuk menyimpannya ke library.
4. Buat playlist dengan tombol **+** di sidebar, atau klik kanan lagu → *Tambah ke playlist*.

#### 📥 Bawa playlist-mu

Buka **Koleksi → Impor playlist** (atau *Pengaturan → Profil & Library*), tempel link, lalu klik **Impor**. Playlist-nya muncul di sidebar.

Sudah menambah lagu di playlist aslinya? Tempel link yang sama lagi: hanya lagu baru yang ditambahkan, di bagian akhir. Lagu yang kamu tambah, pindahkan, atau hapus di Senada tetap seperti itu.

| Dari | Link | Yang terjadi |
| :--- | :--- | :--- |
| **YouTube Music** / YouTube | `music.youtube.com/playlist?list=…`, link album, atau link lagu yang disalin saat diputar dari playlist | Disalin apa adanya; lagu langsung bisa diputar. Sampai 5.000 lagu. |
| **Spotify** | `open.spotify.com/playlist/…` atau `…/album/…` | Setiap lagu dicocokkan dengan YouTube Music di latar belakang. Sampai 10.000 lagu. |
| **Apple Music** | `music.apple.com/…/playlist/…` atau `…/album/…` | Dicocokkan di YouTube Music. Album lengkap; playlist sampai sekitar 100 lagu pertama (yang tampil di halamannya). |
| **Deezer** | `deezer.com/…/playlist/…` atau `…/album/…`, juga link pendek `link.deezer.com` | Dicocokkan di YouTube Music. Seluruh playlist, dibaca dari API publik Deezer. |
| **TIDAL** | `tidal.com/browse/playlist/…` atau `…/album/…` | Dicocokkan di YouTube Music. Dibaca dari pemutar embed TIDAL yang tidak menyertakan durasi lagu, jadi beberapa hasil cocokan mungkin perlu dicek. |
| **SoundCloud** | `soundcloud.com/<user>/sets/…` | Dicocokkan di YouTube Music. Banyak unggahan SoundCloud (remix, demo) tidak ada di sana dan mendapat tanda **?**. |

Playlist-nya harus **publik** (atau tidak publik/unlisted di YouTube). *Lagu yang Disukai* di Spotify maupun YouTube Music bersifat privat, jadi tidak bisa dibaca tanpa login: salin lagu-lagunya ke playlist publik lalu impor playlist itu.

Untuk impor dari layanan-layanan ini, judul, artis, dan durasi dibandingkan, dan versi lain (live, cover, karaoke, remix, slowed / sped up) dihindari kecuali lagunya memang begitu. Lagu yang pencocokannya kurang yakin diberi tanda **?**: klik tanda itu (atau klik kanan → *Pilih versi lain…*) untuk melihat semua kandidat beserta skornya, mencobanya, dan memilih yang benar. Pilihanmu diingat.

#### 🎤 Lirik

- Buka lewat tombol lirik di player bar, atau di player layar penuh (`Ctrl+L`).
- *Pengaturan → Lirik → Baris yang dinyanyikan → Karaoke* mengisi setiap kata saat dinyanyikan. Lirik yang hanya punya waktu per baris diisi rata, jadi hanya perkiraan: pada *Otomatis*, Senada memilih lirik dengan waktu per kata jika ada sumber yang punya (LyricsPlus, QQ Music, dan NetEase punya untuk banyak lagu).
- Dengan karaoke, *Efek kata* membuat kata yang dinyanyikan hanya terisi (*Sapuan*), terangkat sedikit saat dinyanyikan (*Naik*), atau membesar selama dinyanyikan (*Denyut*).
- *Gerakan baris*: lirik *Geser* ke baris berikutnya, menyusul dengan *Pegas* (baris di bawahnya sesaat kemudian), atau langsung pindah dengan *Tanpa*. *Blur kedalaman* mengaburkan baris yang jauh dari baris yang dinyanyikan.
- Saat jeda musik tanpa vokal, dan sebelum baris pertama, tiga titik terisi sampai vokal kembali (*Titik saat jeda*).
- *Pengaturan → Lirik → Di bawah tiap baris* menambahkan romanisasi atau terjemahan.
- Tombol **bagikan** di kanan bawah lirik membuat gambar: klik baris untuk memilihnya, pilih latar (cover, warna lagu, atau gelap), lalu **Salin gambar** atau **Simpan gambar** (disimpan di `Pictures/Senada`).

#### 🏝️ Pemutar mini

Minimalkan Senada saat lagu diputar, dan pemutar mini muncul di tengah atas layar. Panahnya membuka island lebih lebar dengan bilah lagu, tombol sebelumnya / berikutnya, dan lirik; tombol buka di sebelahnya (atau klik dua kali) membuka Senada lagi. Seret untuk memindahkannya. Tombol di sebelah *Layar penuh* di bilah pemutar, atau `Ctrl+M`, membukanya kapan saja; di Hyprland, yang tidak punya minimize, pakai cara ini. Matikan di *Pengaturan → Tampilan → Pemutar mini*.

#### 🌙 Timer tidur, tray, dan suara

- **Timer tidur**: klik ikon bulan di player bar lalu pilih 15 menit sampai 2 jam, atau *Akhir lagu ini*.
- **Ikon tray** (*Pengaturan → Tampilan*): putar / jeda, lewati lagu, buka, dan keluar dari samping jam. Dengan *Tetap memutar saat ditutup*, tombol tutup membiarkan Senada tetap memutar di sana; keluar dengan `Ctrl+Q` atau dari menu tray.
- **Samakan kerasnya suara** dan **Lewati hening** ada di *Pengaturan → Audio*.

#### ⌨️ Pintasan keyboard

| Tombol | Aksi |
| :--- | :--- |
| `Space` | Putar / jeda |
| `Ctrl+→` / `Ctrl+←` | Lagu berikutnya / sebelumnya |
| `Ctrl+↑` / `Ctrl+↓` | Volume naik / turun |
| `Ctrl+L` | Buka / tutup player layar penuh |
| `Ctrl+M` | Pemutar mini |
| `Ctrl+F` | Cari |
| `Ctrl+B` | Tampilkan / sembunyikan sidebar |
| `Alt+←` / `Alt+→` | Kembali / maju |
| `Ctrl+,` | Pengaturan |
| `Ctrl+Q` | Keluar |

Tombol media di keyboard dan headset juga berfungsi, termasuk saat Senada berjalan di latar belakang.

<a id="id-privasi"></a>

### 🔒 Privasi

Senada tidak punya akun maupun server sendiri, dan tidak mengumpulkan apa pun. Senada hanya berhubungan dengan:

| Layanan | Kapan | Yang dikirim |
| :--- | :--- | :--- |
| **YouTube Music** | Menjelajah, mencari, memutar, dan sekali sehari untuk Mix Harian | Pencarian, lagu yang kamu putar, dan beberapa lagu yang paling sering kamu putar, seperti pengunjung biasa |
| **Sumber lirik** (BetterLyrics, LyricsPlus, LRCLIB, KuGou, QQ Music, NetEase, YouTube Music) | Saat lagu dimulai | Lagu apa itu: judul, artis, dan durasi (YouTube Music: id video-nya; LyricsPlus: id itu juga) |
| **LRCLIB, NetEase, YouTube Music** | Hanya saat kamu mencari dari lirik (*Cari → Lirik*) | Kata-kata yang kamu ketik, serta judul, artis, dan durasi lagu yang mungkin cocok |
| **Spotify** | Hanya saat kamu mengimpor link Spotify | Link playlist atau album publiknya |
| **Apple Music, Deezer, TIDAL, SoundCloud** | Hanya saat kamu mengimpor link dari layanan itu | Link playlist atau album publiknya |
| **Google Translate** | Hanya jika kamu menyalakan terjemahan dengannya | Teks liriknya |
| **Discord** (aplikasi di komputermu) | Hanya jika kamu menyalakan Rich Presence | Lagu yang sedang diputar |
| **Libre.fm / Last.fm** | Hanya jika kamu menyambungkan akun | Lagu yang kamu putar (judul, artis, album, durasi) |
| **GitHub** | Saat mencari pembaruan | Tidak ada selain permintaannya |

Library, pengaturan, statistik dengar, dan lagu offline-mu tetap di komputermu. Remote HP hanya menjawab di jaringanmu sendiri, lewat link dengan kunci acak.

<a id="id-masalah"></a>

### 🛠️ Pemecahan masalah

<details>
<summary><b>Lagu tidak bisa diputar</b></summary>

Senada memutar audio dari YouTube lewat `yt-dlp`.
- *"YouTube sedang membatasi permintaan dari jaringan ini"* / *"Sign in to confirm you're not a bot"*: YouTube sedang membatasi jaringanmu untuk sementara. Tunggu sebentar, atau coba jaringan lain atau VPN.
- Kalau YouTube baru mengubah sesuatu, perbarui `yt-dlp`:
  - Windows (installer): `"%LOCALAPPDATA%\Programs\Senada\bin\yt-dlp.exe" -U`
  - Linux: lewat package manager-mu, atau `yt-dlp -U`
- Masih tidak ada suara? **Pengaturan → Tentang → Log → Buka folder** berisi `senada.log` dan `mpv.log`; lampirkan saat melaporkan masalah.
</details>

<details>
<summary><b>Lagu tidak punya lirik, atau liriknya salah</b></summary>

Pilih sumber lain lewat tombol di bawah lirik: setiap sumber punya koleksi lagu yang berbeda. *Otomatis* berhenti di sumber pertama yang punya lirik tersinkron.
</details>

<details>
<summary><b>Windows menolak membuka installer</b></summary>

Klik **More info → Run anyway** pada layar SmartScreen.
</details>

<details>
<summary><b>Data-ku disimpan di mana?</b></summary>

| | Windows | Linux |
| :--- | :--- | :--- |
| Library & pengaturan | `%APPDATA%\Senada` | `~/.config/senada` |
| Cadangan otomatis | `%APPDATA%\Senada\backups` | `~/.config/senada/backups` |
| Lagu offline | `%USERPROFILE%\Music\Senada` | `~/Music/Senada` |
| Gambar lirik yang dibagikan | `%USERPROFILE%\Pictures\Senada` | `~/Pictures/Senada` |
| Cache | `%LOCALAPPDATA%\Senada\Cache` | `~/.cache/senada` |
| Log | `%LOCALAPPDATA%\Senada\logs` | `~/.cache/senada/logs` |
</details>

<a id="id-pengembang"></a>

### 👩‍💻 Untuk pengembang

Senada ditulis dengan Python + Qt Quick (PySide6 / QML). Kode aplikasi ada di `senada/`, antarmuka di `qml/`, dan packaging Windows di `packaging/windows/`.

<details>
<summary><b>Menjalankan dari source di Windows</b></summary>

1. Pasang **Python 3.11+** dari [python.org](https://www.python.org/downloads/) (centang *Add python.exe to PATH*).
2. `git clone https://github.com/Zeeynrs/Senada.git`
3. Taruh `mpv.exe` dan `yt-dlp.exe` di `bin\`, atau pasang lewat [Scoop](https://scoop.sh): `scoop bucket add extras`, lalu `scoop install mpv yt-dlp`.
4. Klik dua kali **`senada.bat`**. Saat pertama kali, skrip ini membuat `.venv` dan memasang PySide6 (serta paket untuk kontrol media Windows).

Salinan ini diperbarui lewat tombol *Perbarui* di aplikasi (lewat `git`, butuh Git for Windows). MPRIS tidak ada di Windows; visualizer butuh `cava.exe` di `bin\` (opsional).
</details>

<details>
<summary><b>Tes</b></summary>

```bash
python -m unittest discover -s tests
```
</details>

<details>
<summary><b>Membangun installer Windows</b></summary>

Butuh Python 3.11+ dan [Inno Setup 6](https://jrsoftware.org/isinfo.php) (`winget install JRSoftware.InnoSetup`):

```powershell
powershell -ExecutionPolicy Bypass -File packaging\windows\build.ps1
```

Hasilnya `packaging\windows\dist\Senada-Setup-<versi>.exe`. Tambahkan `-SkipInstaller` untuk folder portabel `dist\Senada\` saja.
</details>

<details>
<summary><b>Merilis versi baru</b></summary>

1. Naikkan `__version__` di `senada/__init__.py`, dan pindahkan entri *next* di `senada/changelog.py` (halaman *Apa yang baru*) ke versi baru. Commit.
2. `git tag v<versi>` dan `git push origin v<versi>`.
3. Workflow [`windows-installer.yml`](../.github/workflows/windows-installer.yml) membangun installer dan update aplikasi (`Senada-App-<versi>-<runtime>.zip`) lalu melampirkan keduanya ke rilis. Aplikasi yang sudah terpasang menawarkan pembaruan dengan sendirinya, dan memakai update aplikasi kalau Python, Qt, dan pustakanya sama (karena itu versi di `packaging/windows/requirements-build.txt` dikunci).
</details>

<details>
<summary><b>Code signing (opsional)</b></summary>

Kalau salah satu variabel ini di-set, `build.ps1` menandatangani `Senada.exe`, installer, dan uninstaller (SHA-256 + timestamp) lewat `packaging\windows\sign.ps1`:

| Variabel | Isi |
| :--- | :--- |
| `SENADA_SIGN_PFX` | path ke sertifikat `.pfx` |
| `SENADA_SIGN_PFX_BASE64` | isi `.pfx` dalam base64 (untuk secret GitHub Actions) |
| `SENADA_SIGN_THUMBPRINT` | thumbprint sertifikat di `Cert:\CurrentUser\My` |
| `SENADA_SIGN_PASSWORD` | password `.pfx` |

Di GitHub Actions, tambahkan secret `SENADA_SIGN_PFX_BASE64` dan `SENADA_SIGN_PASSWORD`. Tanpa itu installer tetap dibangun, hanya saja tidak ditandatangani.
</details>

### 🙏 Terima kasih

Senada berdiri di atas perangkat lunak dan layanan gratis yang luar biasa: [mpv](https://mpv.io), [yt-dlp](https://github.com/yt-dlp/yt-dlp), [Qt for Python](https://www.qt.io/qt-for-python), [cava](https://github.com/karlstav/cava), serta lirik dari [BetterLyrics](https://betterlyrics.org), [LRCLIB](https://lrclib.net), LyricsPlus, KuGou, QQ Music, NetEase Cloud Music, dan YouTube Music. Senada tidak berafiliasi dengan YouTube, Google, Spotify, maupun layanan-layanan tersebut.

### 📄 Lisensi

[GNU General Public License v3.0](../LICENSE).
