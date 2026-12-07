# Fase 0 — Audit Alur UI dan Konsistensi Status Operasi

Tanggal: 2026-12-07  
Repository: `vinzhy80/Ghjs`  
Baseline: `main@a3c24864851aad70155d4c580ac560daf840bb52`  
Branch: `docs/content-studio-roadmap`  
Jenis bukti: inspeksi statis Kotlin/bridge; belum diuji pada perangkat/runtime.

## 1. Penelusuran tambahan

Pemeriksaan lanjutan difokuskan pada aksi yang dapat menghasilkan status UI tidak sesuai hasil backend: upload lampiran, penyimpanan provider, pembuatan TTS, render, dan pengelolaan workspace.

## 2. Temuan baru

### F0-UI-01 — P1: Upload gagal dapat berubah menjadi attachment label yang tetap dikirim

Lokasi: `ChatScreen.kt`, callback `attachLauncher`.

Alur:
1. UI mencoba upload ke bridge.
2. Jika gagal, UI menyalin URI ke cache lokal.
3. Jika kedua cara gagal, UI tetap memanggil `ChatController.addAttachment(label)` menggunakan nama/label URI.

Dengan demikian kegagalan memperoleh file yang dapat dibaca tidak menghentikan alur; label teks tetap masuk ke daftar attachment. Dampak aktual bergantung pada cara `ChatController` membangun payload chat. Ini harus diuji untuk memastikan label tidak dikirim sebagai path/attachment seolah-olah file tersedia. UI seharusnya menampilkan error dan tidak menambahkan attachment jika kedua jalur gagal.

### F0-UI-02 — P1/P2: Status provider dapat menyatakan terverifikasi sebelum konfigurasi berhasil disimpan

Lokasi: `SettingsScreen.kt`, `testAndSaveProvider()` dan `testAndSaveCustom()`.

Setelah test provider berhasil, UI memanggil `saveHubSettings()` tetapi tidak memeriksa hasil operasi tersebut. UI kemudian mengubah status menjadi "Terverifikasi" atau "Endpoint terhubung", menghapus input key, memuat ulang settings, dan refresh model. Bila penyimpanan gagal, pesan sukses masih dapat muncul walaupun konfigurasi belum tersimpan. Kunci baru dapat hilang dari input sebelum persistence terkonfirmasi.

Rekomendasi: verifikasi koneksi dan penyimpanan harus menjadi dua tahap eksplisit; jangan tampilkan status final/bersihkan input sampai save berhasil. Jika save gagal, pertahankan input atau tampilkan instruksi retry yang aman.

### F0-UI-03 — P2: Pengaturan routing memperbarui state lokal sebelum save terkonfirmasi

Lokasi: `SettingsScreen.kt`, `saveRouting()`.

UI langsung mengubah `effort`, `autoFallback`, dan `ChatController.setHubEffort()`, lalu menjalankan save asynchronous tanpa memeriksa hasilnya. Jika backend menolak atau bridge gagal, state aktif UI dapat berbeda dari konfigurasi tersimpan. Perlu state saving/saved/error dan rollback atau reload setelah kegagalan.

### F0-UI-04 — P2: Render UI belum membuktikan hasil akhir valid hanya dari respons start

Lokasi: `ProjectBoardScreen.kt`, tombol Render Video.

UI menandai proses berjalan saat start dan hanya menangani `res.onFailure` dari permintaan start pada blok yang diperiksa. Validasi hasil akhir harus datang dari status job dan pemeriksaan file output; keberhasilan memulai proses tidak boleh dianggap render berhasil. Risiko validasi output yang hanya mengecek file ada/ukuran positif sudah dicatat dalam audit sebelumnya. Uji polling, timeout, app lifecycle, worker restart, dan output corrupt masih diperlukan.

## 3. Konfirmasi lintas alur

- Voiceover UI memeriksa `status == ok` untuk TTS dan memeriksa hasil mastering; ini lebih baik daripada menganggap request sukses hanya dari respons HTTP.
- Project Board memeriksa kegagalan start render dan hasil export/publish kit, tetapi belum seluruh callback dan status lanjutan ditelusuri.
- Chat attachment fallback adalah alur yang paling jelas memerlukan perbaikan agar kegagalan upload tidak diam-diam berubah menjadi pseudo-attachment.
- Provider settings perlu menjadikan persistence bagian dari transaksi UX, bukan sekadar efek samping setelah test koneksi.

## 4. Matriks uji minimum yang ditambahkan

| Area | Skenario sukses | Skenario gagal yang wajib diuji | Kriteria lulus |
|---|---|---|---|
| Chat attachment | Upload valid dan terkirim | Bridge mati, cache gagal, izin URI dicabut, file kosong/terlalu besar | Tidak ada attachment palsu; pesan error jelas |
| Provider | Test dan save berhasil | Test sukses tetapi save gagal; bridge putus saat save | Status sukses hanya setelah save terkonfirmasi; key tidak hilang diam-diam |
| Routing | Preferensi tersimpan | Save timeout/HTTP error | UI kembali ke nilai tersimpan atau menampilkan error yang dapat dipulihkan |
| Render | Job selesai dan output valid | Start gagal, worker mati, timeout, output kosong/korup | Hanya output tervalidasi yang ditandai selesai |
| TTS/mastering | File audio dapat diputar | Dependency tidak tersedia, kuota/jaringan, FFmpeg gagal | Status error jelas dan tidak ada file parsial yang dianggap sukses |

## 5. Batasan

Temuan berasal dari inspeksi statis source pada baseline di atas. Belum ada uji instrumentasi Android, mock server, atau fault injection. Tidak ada kode produksi yang diubah pada sesi audit ini.

Fase 0 tetap IN PROGRESS; Fase 1 belum dimulai.
