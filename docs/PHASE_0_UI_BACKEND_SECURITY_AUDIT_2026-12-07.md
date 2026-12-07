# Fase 0 — Audit UI-to-Backend dan Batas Workspace

Tanggal: 2026-12-07  
Repository: `vinzhy80/Ghjs`  
Baseline: `main@a3c24864851aad70155d4c580ac560daf840bb52`  
Branch dokumentasi: `docs/content-studio-roadmap`  
Jenis bukti: inspeksi statis sumber Android Kotlin dan Node bridge; belum merupakan uji runtime.

## 1. Cakupan yang benar-benar ditelusuri

Layar yang diperiksa pada sesi audit ini:

- `ChatScreen.kt`: pemilihan workspace, upload lampiran, sesi chat, penghapusan sesi, dan pemanggilan controller.
- `ProjectBoardScreen.kt`: load/save project, import aset, render, status render, export, publish kit, pemilihan library asset, apply/save pattern.
- `VoiceoverScreen.kt`: pemilihan workspace, import audio, generate TTS, playback, mastering, dan pemilihan script.
- `ExtensionsScreen.kt`: pemuatan daftar extension, konfigurasi media, dan update yt-dlp.
- `GalleryScreen.kt`: refresh gallery dan interaksi aset.
- `SettingsScreen.kt`: penyimpanan routing, verifikasi/simpan provider, endpoint custom, refresh runtime.
- `HomeScreen.kt` dan `WorkspaceDetailsScreen.kt`: refresh workspace/gallery, navigasi, submit prompt, dan pemilihan aset.

Pemeriksaan ini menghitung serta menelusuri kandidat callback dan beberapa jalur kritis; belum memeriksa setiap callback dari semua layar/dialog sampai efek akhir. Karena itu inventaris ini tidak boleh dianggap sebagai audit UI lengkap.

## 2. Peta aksi dan integrasi (snapshot parsial)

| Area UI | Aksi yang ditelusuri | Tujuan backend/engine | Status audit |
|---|---|---|---|
| Chat | upload attachment | `POST /api/upload-attachment` melalui `LinuxRuntimeManager.uploadHubAttachment`; fallback cache lokal | Jalur statis teridentifikasi; perilaku file invalid dan gagal upload belum diuji |
| Chat | list workspace/session, send/stop, memory | route workspace, `/sessions`, `/chat`, `/chat/stop`, `/memory` | Sebagian sudah direview pada dokumen audit sebelumnya |
| Chat | rename/delete session | `ChatController` → runtime bridge | Respons delete/rename yang diabaikan telah dicatat sebelumnya |
| Project Board | load/save project, import media | route project/workspace/media | Jalur statis teridentifikasi; respons gagal dan persistensi perlu fault injection |
| Project Board | start render/status/export | `/workspaces/:name/render`, status render, file export lokal | Render final validation dan job recovery sudah dicatat sebagai risiko |
| Project Board | copy library asset | `POST /library/copy-to-workspace` | Caller UI memakai workspace dan kategori; endpoint menerima `targetDir` dari request dan belum membatasi canonical destination |
| Project Board | apply/save pattern, publish kit, promote DNA | route pattern/workspace | Jalur statis teridentifikasi; kontrak response dan hasil output belum diuji |
| Voiceover | generate TTS | `POST /tts` → Python `edge_tts` | UI memeriksa `status == ok`; QA stream/durasi output belum dilakukan |
| Voiceover | audio mastering | `POST /audio/master` → FFmpeg | Path containment belum diterapkan pada input yang di-resolve |
| Extensions | list skills/MCP, media config, update yt-dlp | route extension/media config dan worker update | Kegagalan refresh masih dapat terlihat seperti daftar kosong; dicatat sebelumnya |
| Gallery | refresh, preview, delete media | repository/runtime gallery endpoints | Perlu uji file hilang/korup dan kegagalan delete parsial |
| Settings | save routing/provider/custom endpoint | provider config dan hub settings | UI tidak memeriksa seluruh hasil persistensi; dicatat sebelumnya |
| Home/Workspace | refresh, submit prompt, navigasi | StudioRepository dan ChatController | `runCatching` refresh tanpa state error telah dicatat sebelumnya |

## 3. Temuan tambahan yang terkonfirmasi dari source

### F0-SEC-07 — P1: Audio mastering tidak membatasi input ke workspace

Lokasi: `android/app/src/main/assets/studio-bridge.js`, `handleAudioMaster()`.

Handler membentuk `inputPath = path.resolve(wsPath, relOrFileName)`, lalu memeriksa apakah file ada dan merupakan file biasa. Tidak ada pemeriksaan bahwa hasil canonical/real path tetap berada di dalam workspace. Payload relatif seperti `../../...` berpotensi membuat FFmpeg membaca file di luar workspace; output dibuat di direktori input yang sama. Akses route tetap dibatasi oleh bridge auth, tetapi validasi otorisasi workspace/path di sisi handler tidak cukup.

Belum diuji melalui request runtime. Perlu test untuk traversal relatif, absolute path, symlink, symlink swap/race, dan output containment. Jangan menganggap temuan sebagai eksploitasi yang telah direproduksi.

### F0-SEC-08 — P1/P2: Copy library asset belum membatasi targetDir dan symlink tujuan

Lokasi: `studio-bridge.js`, `copyLibraryAssetToWorkspace()`.

Workspace dan nama sumber dibersihkan menggunakan `path.basename`, tetapi `targetDir` dipakai langsung sebagai komponen `path.join(wsPath, sub)`. Tidak ada canonical containment check untuk `destDir` atau `destFile`, dan tidak ada penolakan symlink pada jalur tujuan. Input targetDir traversal atau direktori symlink di dalam workspace berpotensi mengarahkan copy ke luar workspace. Caller Project Board yang diperiksa saat ini menggunakan default target (folder assets); namun endpoint harus tetap aman terhadap payload yang dimodifikasi.

Belum diuji dengan request runtime. Test perlu meliputi `../`, separator Windows, absolute path, symlink direktori, symlink file, collision, dan race.

### F0-TTS-03 — P2: Voiceover UI tidak menyediakan voice Bahasa Indonesia

Lokasi: `VoiceoverScreen.kt` daftar `ttsVoices`; `studio-bridge.js` allowlist `allowedVoices`.

Pilihan UI saat ini hanya Brian/Andrew/Emma/Ava (English multilingual) dan Remy (French multilingual). Bridge hanya menerima lima voice ID tersebut dan fallback ke Brian jika voice tidak dikenal. Tidak ada `id-ID-...` pada daftar UI maupun allowlist bridge. Dengan demikian jalur TTS yang ada tidak menyediakan pilihan suara Bahasa Indonesia. Ini adalah gap kapabilitas yang terkonfirmasi pada source, bukan kegagalan runtime. Verifikasi suara Indonesia perlu dilakukan terhadap versi Edge TTS yang terpasang sebelum implementasi.

### F0-UPLOAD-03 — P2: Upload lampiran belum memvalidasi signature konten

Lokasi: `studio-bridge.js`, route `POST /api/upload-attachment`.

Handler membatasi ekstensi dan ukuran 25 MiB, tetapi menyimpan buffer tanpa memeriksa magic bytes/MIME aktual. File non-gambar/non-video dapat diberi ekstensi gambar/video dan diterima. UI menggunakan `OpenDocument()`, mencoba upload bridge, lalu cache lokal; jika kedua jalur gagal, UI tetap menambahkan label nama URI sebagai attachment. Perlu verifikasi bagaimana ChatController mengirim label itu agar kegagalan upload tidak tampak seperti attachment valid.

## 4. Bukti UI dan kontrak yang perlu ditindaklanjuti

- Project Board memeriksa `res.onFailure` saat memulai render dan memeriksa status saat TTS/mastering, tetapi tidak semua aksi telah diaudit.
- Voiceover memeriksa `status == ok` sebelum menyatakan TTS/mastering berhasil.
- Settings mengabaikan hasil `saveHubSettings()` pada beberapa alur dan dapat menampilkan status terverifikasi/terhubung sebelum simpan kedua terbukti sukses.
- Upload lampiran fallback cache lokal; jika gagal juga, UI menambahkan label nama file sebagai attachment. Ini harus diuji end-to-end untuk memastikan tidak terkirim sebagai path yang dianggap valid.
- Bridge menggunakan bearer token untuk jalur Android yang diperiksa; temuan path di atas adalah kebutuhan validasi otorisasi/path containment tambahan, bukan klaim bahwa bridge sama sekali tidak memiliki autentikasi.

## 5. Rencana uji yang belum dijalankan

1. Fault injection pada filesystem: read-only, ENOSPC, rename failure, symlink dan permission denied.
2. Request bridge terautentikasi untuk path traversal audio mastering dan library copy; verifikasi tidak ada file dibaca/ditulis di luar workspace.
3. Upload file dengan ekstensi valid tetapi magic bytes salah; server harus menolak atau memvalidasi ulang tipe file.
4. Simulasikan upload bridge gagal dan cache gagal; pastikan UI menunjukkan error dan tidak meneruskan pseudo-attachment.
5. Uji Edge TTS dengan voice Indonesia yang didukung versi dependency, lalu ukur output audio dengan FFprobe.
6. Uji tiap aksi UI dengan sukses, HTTP 4xx/5xx, timeout, bridge mati, dan restart.

## 6. Batasan dan status

Temuan merupakan inspeksi statis pada baseline main yang tercantum. Tidak ada source produksi yang diubah, tidak ada endpoint yang dieksploitasi, dan tidak ada tes perangkat/runtime yang dijalankan dalam audit ini. Pemetaan seluruh aksi UI belum selesai.

Fase 0 tetap IN PROGRESS; Fase 1 belum dimulai.
