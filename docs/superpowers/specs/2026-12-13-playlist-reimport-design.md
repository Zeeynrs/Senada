# Memperbarui playlist impor dengan menempel link lagi

## Tujuan

Pengguna pernah mengimpor playlist Spotify, lalu menambah lagu di Spotify. Dengan menempel link yang
sama di Senada, hanya lagu yang baru yang masuk ke playlist yang sudah ada.

Sekarang, menempel link yang sama membuat playlist kedua. Menu "Sinkronkan dari sumber" mengganti
seluruh isi playlist: lagu tambahan pengguna hilang, lagu yang sudah dihapus kembali, urutan
kembali ke urutan sumber, dan playlist panjang terpotong kalau sumber hanya terbaca sebagian.

## Perilaku

- Link yang sama dengan sumber sebuah playlist memperbarui playlist itu, lalu membukanya.
- Lagu baru ditambahkan di bagian paling bawah, dengan urutan seperti di sumber.
- Lagu dan urutan yang sudah ada di Senada tidak berubah. Nama playlist juga tetap.
- Lagu yang dihapus pengguna di Senada tidak masuk lagi.
- Lagu yang dihapus di sumber tetap ada di Senada.
- Pesan: "5 lagu baru ditambahkan ke “Nama”" atau "Tidak ada lagu baru untuk “Nama”".
- Kalau sumber hanya terbaca sebagian, pesannya menyebutkan bahwa mungkin ada lagu baru yang belum terbaca.
- Kalau sumber gagal dibaca atau kosong, playlist tidak berubah.
- Berlaku untuk playlist dan album dari Spotify, Apple Music, Deezer, TIDAL, SoundCloud dan YouTube Music.
- "Sinkronkan dari sumber" dan tombol "Impor ke Koleksi" di halaman hasil link memakai cara yang sama.

## Bukan tujuan

- Pengecekan sumber secara otomatis atau berkala.
- Menghapus lagu di Senada karena lagu itu dihapus di sumber.
- Mengubah playlist di Spotify, atau membaca playlist privat.

## Pendekatan

- **A. Bandingkan dengan isi playlist.** Paling sederhana, tetapi lagu yang dihapus pengguna selalu kembali.
- **B. Ingat lagu yang pernah diimpor (dipilih pengguna).** Lagu yang dihapus tetap terhapus; perlu
  sedikit data tambahan per playlist.
- **C. Tampilkan daftar untuk dicentang.** Kendali penuh, tetapi menambah langkah setiap kali dan
  paling besar pengerjaannya.

## Cara kerja

- Setiap playlist impor menyimpan `sourceUris`: uri semua lagu yang pernah terlihat di sumbernya.
- Lagu baru = lagu di sumber yang tidak ada di `sourceUris` dan tidak ada di playlist.
- Setelah pembaruan, `sourceUris` menjadi gabungan daftar lama dan yang baru terbaca. Daftar tidak
  pernah menyusut, jadi pembacaan sebagian tidak membuat lagu terlupakan.
- Penambahan lagu dan pembaruan `sourceUris` disimpan sekaligus di `store.py`.
- `sourceUris` tidak ikut dalam daftar ringkas playlist untuk menu dan sidebar.
- Playlist dikenali dari sumbernya (layanan, jenis dan id), bukan dari namanya.
- Hanya lagu baru yang dicarikan audionya di YouTube Music.

**Playlist lama** belum punya `sourceUris`. Pembaruan pertamanya membandingkan dengan isi playlist,
sehingga lagu yang pernah dihapus bisa kembali satu kali. Setelah itu daftarnya sudah ada.

**Cadangan:** `sourceUris` ikut dicadangkan. Saat cadangan digabungkan ke playlist yang sudah ada,
kedua daftar juga digabungkan.

## Keputusan pembuat

- Kalau ada beberapa playlist dari sumber yang sama, yang paling baru dibuat yang diperbarui.
  Menu "Sinkronkan dari sumber" selalu memperbarui playlist yang sedang dibuka.
- Kalau playlist impornya sudah dihapus, menempel link mengimpornya dari awal.
- Petunjuk di kolom impor, panduan dan catatan versi menyebutkan bahwa link yang sama menambahkan
  lagu baru, dalam bahasa Inggris dan Indonesia.

## Pengujian

Link yang sama tidak membuat playlist kedua; hanya lagu baru yang ditambahkan; lagu tambahan,
urutan dan nama tetap; lagu yang dihapus tidak kembali; playlist lama; tidak ada lagu baru; sumber
kosong, gagal, atau terbaca sebagian; menu sinkronisasi; cadangan dan pemulihan.
