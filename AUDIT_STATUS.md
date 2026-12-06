# ContentStudio — Audit Status

Tanggal pemeriksaan: 2026-12-06  
Branch kerja: `audit/core-reliability-2026-12`  
Baseline yang diperiksa: `main`  
Status: **audit parsial; belum layak dinyatakan siap rilis**

Dokumen ini mencatat temuan yang sudah diverifikasi dari source code dan perubahan yang sudah diuji. Status "terimplementasi" tidak berarti alur end-to-end sudah lulus.

## Inventaris produk

| Area | Implementasi yang ditemukan | Status audit |
|---|---|---|
| Android shell | Kotlin + Jetpack Compose, runtime installer, foreground service, API client, repository | Terimplementasi; validasi perangkat/build belum dilakukan |
| Chat & agent | Session state per tab, streaming, tool handoff, provider/model selection | Terimplementasi; E2E multi-session dan recovery belum dibuktikan |
| Workspace/proyek | CRUD bridge, project.json, scripts/assets/audio/renders, CLI | Bug integrasi ditemukan dan diperbaiki di branch; perlu uji E2E Android |
| Provider AI | Gemini, Groq, Cerebras, OpenRouter, custom endpoint, Antigravity CLI | Implementasi tersedia; auto-routing dibatasi ke provider gratis yang diizinkan |
| Model catalog | Live model discovery dan verified model list | Implementasi tersedia; kredensial/provider live belum diuji pada sesi ini |
| Riset & agent tools | URL/YouTube prefetch, research brief, stock search, media inspection | Implementasi tersedia; akurasi dan cakupan sumber belum diuji menyeluruh |
| Media | Wikimedia, yt-dlp, Pexels, Pixabay; download dan QA | Implementasi tersedia; lisensi, retry unduhan, dan hasil nyata perlu uji integrasi |
| TTS/audio | Endpoint TTS dan audio mastering | Endpoint ditemukan; dependensi runtime dan hasil audio belum diuji E2E |
| Rendering | FFmpeg pipeline, render start dan status endpoint | Implementasi tersedia; **blocker keandalan** pada persistensi, pembatalan, dan pemulihan job |
| Gallery/library | Pemindaian aset, penghapusan, salin aset ke workspace | Implementasi tersedia; isolasi dan operasi file perlu uji integrasi |
| Channels/patterns | CRUD channel, DNA, pattern/template | Implementasi tersedia; seluruh mutasi belum diuji |
| Extensions/MCP | Layar extensions dan daftar MCP ditemukan | Status koneksi dan fungsi tiap extension belum diaudit |
| Dokumentasi | README hanya berisi beberapa byte | Tidak memadai |
| Pengujian | Sebelumnya tidak ada test suite yang ditemukan | Regression test dasar ditambahkan; cakupan masih jauh dari lengkap |

## Temuan terverifikasi dan perbaikan pada branch ini

1. **Pemilihan model tidak atomik.** UI/repository memperbarui model aktif walau API menolak permintaan. State sekarang hanya berubah setelah respons HTTP/API sukses.
2. **Status bridge dapat salah menyatakan sehat.** Respons JSON apa pun sebelumnya dianggap siap. Status sekarang harus benar-benar `status=ok`, dan error ditampilkan.
3. **Verifikasi provider dapat salah menerima hasil.** Flag `ok` tanpa HTTP success sebelumnya dapat dianggap berhasil. Keduanya sekarang diwajibkan.
4. **Workspace CRUD menyamarkan kegagalan bridge.** CLI sebelumnya dapat membuat direktori lokal atau menghapus data walau bridge gagal. Operasi sekarang mengembalikan error dan mempertahankan data saat bridge gagal.
5. **Nama workspace dapat berbeda antara CLI dan bridge.** Normalisasi diselaraskan; nama kanonis dari bridge digunakan.
6. **Workspace Android dapat terpecah antara direktori internal dan `/sdcard`.** Python runtime kini menerima `CONTENTSTUDIO_WORKSPACES_DIR` yang sama dengan direktori bridge Android.
7. **Bridge dapat mengembalikan sukses walau `project.json` gagal ditulis.** Kegagalan tulis sekarang dilempar sebagai error, bukan diabaikan.
8. **Autentikasi Gemini tidak konsisten dan secret masuk URL.** Adapter hub, router lama, dan discovery katalog sekarang memakai header `x-goog-api-key`; key tidak lagi ditempelkan ke URL.
9. **Auto-routing belum menjamin provider gratis.** Router otomatis kini hanya memilih Gemini dan OpenRouter free. Model Gemini dibatasi ke allowlist Free Tier; OpenRouter dibatasi ke varian `:free` dan `openrouter/free`. Groq, Cerebras, Antigravity, dan custom endpoint tidak lagi menjadi fallback otomatis; provider tersebut tetap dapat dipilih secara eksplisit.
10. **Kredensial dapat ikut Android backup.** API key disimpan di `config/providers.json` dan `.env` pada direktori privat aplikasi. Manifest kini memakai backup rules yang mengecualikan kedua file dari cloud backup dan device transfer. Enkripsi berbasis Android Keystore masih menjadi pekerjaan lanjutan.
11. **Keystore debug statis di repositori.** Konfigurasi signing statis dan file keystore dihapus dari branch. Penghapusan file tidak menghapus blob dari riwayat Git; riwayat lama tetap harus dianggap pernah terekspos.

## Blocker yang masih terbuka

### P0 — Job render tidak durable

`studio-bridge.js` menyimpan render job di `Map` proses Node (`renderJobs`). Status job hilang ketika proses bridge mati. Endpoint status hanya membaca map tersebut. Tidak ditemukan endpoint pembatalan render yang setara dengan `POST .../render/cancel`. Ini belum memenuhi pembatalan, pemulihan setelah proses/aplikasi tertutup, dan retry yang dapat diaudit.

### P0 — Pemulihan runtime setelah aplikasi ditutup

Foreground service memakai `START_NOT_STICKY`; `onTaskRemoved` menghentikan bridge/runtime secara bersih. Belum ada mekanisme durable queue/recovery untuk melanjutkan atau menandai job yang terputus setelah aplikasi dihapus dari recent apps atau proses dibunuh sistem.

### P1 — Keamanan penyimpanan kredensial belum selesai

API key masih disimpan sebagai teks di file konfigurasi privat aplikasi. Backup rules sudah mengecualikan file tersebut, tetapi enkripsi at-rest berbasis Android Keystore dan rotasi/pembersihan riwayat Git belum selesai. File signing debug lama juga masih dapat diambil dari riwayat Git.

### P1 — Keamanan bridge lokal belum selesai diaudit

Bridge HTTP mendengarkan pada `127.0.0.1` dan source route yang diperiksa belum menunjukkan autentikasi request. Perlu threat-model dan pengujian akses dari aplikasi lokal lain sebelum dianggap aman. Jangan menganggap loopback otomatis setara dengan autentikasi.

### P1 — Validasi produksi belum lengkap

- Belum ada test E2E UI → bridge/API → Python/AI → file hasil → UI.
- Belum ada uji provider live untuk 401/403/402/429/5xx, timeout, DNS/offline, kuota habis, dan fallback.
- Belum ada uji download media nyata, atribusi/lisensi, file korup, TTS, FFmpeg/FFprobe, dan validasi output.
- Belum ada uji isolasi antar-workspace dan traversal path secara menyeluruh.
- Belum ada uji kill/restart proses saat chat, download, TTS, dan render berlangsung.
- Belum ada validasi kompatibilitas Android pada perangkat target.

## Regression tests

Workflow `.github/workflows/test-core.yml` menjalankan Python `unittest` dan Node `node:test`. Cakupan saat ini meliputi:
- Workspace create/delete saat bridge gagal atau berhasil.
- Normalisasi nama dan penggunaan nama workspace kanonis.
- Resolusi direktori workspace Android.
- Autentikasi Gemini tanpa key pada URL.
- Auto-routing yang tidak memilih provider berbayar/tidak terverifikasi.

Hasil run terbaru harus diperiksa pada commit head branch sebelum perubahan digabung. Tes ini bukan pengganti integrasi/E2E.

## Kriteria sebelum validasi Android

- Semua blocker P0 ditutup dan diuji.
- Setiap modul punya test unit dan integrasi yang relevan.
- Jalur inti lulus E2E dengan provider gratis dan tanpa provider.
- Kegagalan provider, jaringan, kuota, file, dan proses ditampilkan sebagai error yang benar; tidak ada status sukses palsu.
- Proyek dan job bertahan setelah aplikasi/proses ditutup dan dibuka kembali.
- Tidak ada akses silang workspace atau kebocoran kredensial.
- Tidak ada kegagalan kritis pada pipeline media/TTS/render.
- Baru setelah seluruh kriteria tersebut terpenuhi, lakukan validasi Android. Build APK bukan kriteria penerimaan produk.
