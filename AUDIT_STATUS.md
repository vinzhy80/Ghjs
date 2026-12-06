# ContentStudio — Audit dan Status Kesiapan

Tanggal: 2026-12-06  
Repository: https://github.com/vinzhy80/Ghjs  
Branch kerja: `audit/core-reliability-2026-12`  
Baseline: `main`  
Status produk: **BELUM SIAP RILIS — audit dan perbaikan masih berlangsung**

Dokumen ini membedakan keberadaan kode, keterhubungan, dan pembuktian lewat pengujian. Fitur yang mempunyai UI atau endpoint belum otomatis dinyatakan selesai.

## 1. Peta fitur produk

| Modul | Implementasi yang ditemukan | Status saat audit |
|---|---|---|
| Android shell/runtime | Compose UI, installer Linux runtime, foreground service, Node bridge, Python engine | Terimplementasi; lifecycle dan kompatibilitas perangkat belum divalidasi langsung |
| Dashboard/workspace | CRUD workspace, daftar proyek, project metadata, assets, scripts, audio, renders | Terhubung; operasi gagal dan path traversal diperbaiki; perlu E2E Android |
| Chat/agent | Session, streaming, tool handoff, context, workspace memory | Backend tersedia; penyimpanan sesi/state diperkuat; live multi-turn E2E belum lulus |
| Provider AI | Gemini, OpenRouter, Groq, Cerebras, custom endpoint, Antigravity CLI | Adapter tersedia; auto-route dibatasi ke provider/model gratis yang diizinkan |
| Model discovery | Discovery model dan daftar model terverifikasi | Implementasi tersedia; daftar live provider belum diuji dengan kredensial pengguna |
| Ide/brief/research | Agent tools, URL/YouTube context, research brief, trend/context retrieval | Implementasi ditemukan; kualitas, kelengkapan sumber, dan E2E belum dibuktikan |
| Scene planning | Director, scene specification, project scenes, continuity/context | Implementasi ditemukan; belum ada acceptance suite menyeluruh untuk variasi konten |
| Prompt generation | Prompt/agent orchestration dan task routing | Implementasi ditemukan; konsistensi output dan semua mode belum diuji E2E |
| Media search | Wikimedia dan adapter sumber media lain | Implementasi tersedia; cakupan hasil dan kegagalan per sumber perlu diuji |
| Media download | yt-dlp, QA file, penyalinan ke workspace dan Library | Perbaikan validasi, path, duplikasi, dan false-success masuk branch; download nyata belum diuji |
| Voiceover/TTS | Edge TTS, pilihan voice, rate, pitch | Endpoint tersedia; timeout, disconnect cancellation, dan atomic output diperbaiki; hasil suara nyata belum diuji |
| Audio mastering | FFmpeg preset mastering | Timeout, disconnect cancellation, dan atomic output diperbaiki; kualitas audio/FFprobe belum diuji menyeluruh |
| Timeline/editor | Project scenes dan pengaturan durasi/visual/audio | UI dan data model ditemukan; kesesuaian semua perubahan timeline dengan hasil render belum dibuktikan |
| Rendering | FFmpeg pipeline, job status, output validation | Persistensi job, recovery status, pembatalan, dan temporary MP4 path diperbaiki; render perangkat nyata belum diuji |
| Gallery/Library | Daftar aset, salin, hapus, kategori | Backend tersedia; integrasi semua kategori dan operasi file belum E2E |
| Channel/DNA | CRUD channel, voice profile, reference DNA | Backend tersedia; atomic persistence dan error reporting diperbaiki; seluruh mutasi belum diuji |
| Pattern/template | CRUD pattern dan beat data | Atomic persistence dan perlindungan data rusak diperbaiki; UI seluruh operasi belum E2E |
| Workspace Guide | Guide JSON dan konteks AI | Autosave UI dibuat debounce, atomic, dan menampilkan kegagalan; pembuktian konteks AI masih perlu E2E |
| Extensions/MCP | UI extensions dan MCP registry ditemukan | Belum diaudit fungsional satu per satu; belum boleh dianggap siap |
| Publish kit | Generator publish kit ditemukan | Belum diuji menyeluruh terhadap seluruh format/platform |
| Dokumentasi | README dan dokumen proyek | Dokumentasi pengguna dan troubleshooting belum memadai |

## 2. Perbaikan yang sudah masuk branch

### Integrasi dan penyimpanan
- Model aktif di UI hanya berubah setelah server menerima perubahan.
- Health check bridge harus mengembalikan status sehat yang benar, bukan sembarang JSON.
- Workspace CRUD tidak lagi melanjutkan mutasi lokal ketika bridge gagal.
- Nama workspace kanonis dari bridge digunakan untuk menghindari direktori ganda.
- Android dan Python memakai direktori workspace yang sama.
- `project.json`, session, app state, channel, pattern, memory, dan media config memakai atomic write.
- File JSON yang rusak tidak otomatis ditimpa dengan data kosong/default.
- Workspace dan child path diperiksa secara canonical di Node bridge dan Python runtime, agent operator/director, reference DNA, context manager, serta CLI; symlink dan traversal ditolak pada jalur yang telah diaudit.

### AI gratis dan kredensial
- Autentikasi Gemini memakai header `x-goog-api-key`, bukan query string URL.
- Identifier quota tidak lagi memuat suffix API key.
- Auto-routing hanya memilih Gemini Free Tier yang di-allowlist dan OpenRouter `:free`/`openrouter/free`.
- Regression test menguji fallback Gemini → OpenRouter saat 429 dan saat quota primary habis, serta memastikan provider berbayar tidak ikut dipanggil.
- Default Gemini diarahkan ke 3.5 Flash-Lite / 3.1 Flash-Lite dan 2.5 Flash / Flash-Lite.
- Gemini 3.8 Flash dan 3.6 Flash dikeluarkan dari auto-routing karena dokumentasi resmi menjadwalkan perubahan harga menjadi berbayar mulai 1 Januari 2027; Gemini 3 Flash Preview juga tidak dijadikan default stabil.
- Groq, Cerebras, custom endpoint, dan Antigravity tidak otomatis menjadi fallback dalam mode gratis.
- Provider yang tidak terverifikasi tidak dipilih otomatis hanya karena key tersedia.
- Android bridge memakai token HMAC turunan Android Keystore dan memeriksa token dengan perbandingan constant-time; semua koneksi HTTP Android menggunakan factory terautentikasi.
- Pengecualian terbatas: GET `/api/media/stream` dan `/api/media/thumb` belum meminta header karena loader gambar/video Android tidak dapat memasang header custom. Handler membatasi path ke media root, tetapi endpoint read-only ini masih dapat diakses aplikasi lokal lain; signed short-lived media URL atau loader ber-header masih diperlukan.
- API key provider masih disimpan sebagai file privat aplikasi; enkripsi at-rest file provider belum selesai. Backup rules mengecualikan file kredensial dari backup dan device transfer.

### Media, TTS, audio, rendering
- Media download menolak URL non-HTTP(S), nama file dengan path traversal, dan workspace tujuan yang tidak valid.
- Unduhan yang tidak menghasilkan file baru tidak dilaporkan sukses.
- Hasil unduhan diklasifikasikan ke kategori Library yang dikenali UI.
- TTS dependency setup mempunyai timeout dan kegagalan instalasi dilaporkan.
- TTS membatasi durasi proses, menghentikan proses ketika client disconnect, memvalidasi voice/rate/pitch, dan menerbitkan file MP3 secara atomik.
- Audio mastering membatasi durasi, menghentikan proses ketika client disconnect, menghindari overwrite output lama, dan menerbitkan file M4A secara atomik.
- Render job disimpan di file persisten; job aktif yang ditemukan setelah restart ditandai `interrupted`.
- Endpoint cancel render mengirim SIGTERM lalu SIGKILL jika proses tidak berhenti.
- Temporary render memakai ekstensi `.part.mp4` agar FFmpeg tetap mengenali container MP4.
- Output render hanya dipublikasikan setelah FFprobe memvalidasi stream dan durasi.

### Android lifecycle
- Foreground service menggunakan restart policy yang memungkinkan Android mencoba menghidupkan kembali runtime setelah process death.
- Menghapus task UI dari recent apps tidak lagi otomatis mematikan runtime.
- Startup service normal tidak berlomba dengan bootstrap installer; bridge revival dilakukan saat service dipulihkan oleh sistem.
- Startup bridge diserialisasi untuk mengurangi kemungkinan proses Node ganda.
- Perilaku ini masih memerlukan validasi perangkat nyata; Android tidak menjamin service bertahan setelah force-stop atau semua kondisi pembatasan sistem.

## 3. Pengujian yang sudah ditambahkan

Workflow `.github/workflows/test-core.yml` menjalankan:
- Python compile check.
- Node bridge syntax check.
- Python unit/regression tests.
- Node bridge tests.

Cakupan yang sudah ada:
- Workspace create/delete saat bridge gagal/berhasil.
- Nama workspace kanonis dan direktori Android.
- Path traversal dan symlink workspace di Node dan Python.
- Project metadata corrupt tidak ditimpa.
- Atomic project metadata write.
- Session/state/memory/channel/pattern/media config corrupt tidak diam-diam direset.
- Gemini key tidak masuk URL dan tidak bocor lewat identifier quota.
- Auto-routing tidak memilih provider berbayar/tidak terverifikasi.
- Model allowlist Gemini/OpenRouter.
- Android backup mengecualikan file kredensial.
- Bridge menolak request tanpa token dan JSON malformed; media stream tanpa token tetap menolak path di luar media root.
- Static regression test memeriksa tidak ada Android bridge HTTP connection yang melewati authenticated connection factory.
- TTS menolak voice/rate tidak valid dan path traversal.
- Audio mastering menolak file di luar workspace.
- Render pipeline integration memakai fake FFmpeg/FFprobe untuk menguji status pipeline, atomic publish, dan penolakan output tidak valid.
- Media downloader helper memvalidasi URL, nama file, workspace, hasil baru, dan penyalinan ke workspace.

**Batas penting:** fake FFmpeg/FFprobe hanya menguji alur kontrol dan validasi kontrak; itu bukan bukti bahwa binary FFmpeg Android, codec, audio, atau video hasil nyata sudah benar. Tes provider AI juga belum melakukan panggilan live dengan kredensial pengguna.

## 4. Blocker yang masih terbuka

### P0 — E2E produksi nyata
Belum ada bukti lulus penuh untuk:
`UI → API → Node bridge → Python → provider AI gratis → hasil → project file → UI`.

Jalur ini harus diuji untuk riset, brief, scene planning, prompt, media, TTS, timeline, dan render. Unit test atau endpoint test tidak menggantikan pembuktian ini.

### P0 — Android runtime dan media toolchain
Belum divalidasi di perangkat Android:
- Node bridge dengan Keystore token.
- Foreground service setelah task UI ditutup dan proses dibunuh sistem.
- Bootstrap/runtime reinstall dan pemulihan.
- Binary FFmpeg/FFprobe dan codec yang tersedia.
- TTS Edge network/dependency install dan file MP3 yang dapat diputar.
- Audio mastering dan video output yang benar-benar dapat diputar.
- Storage permission, path, ruang disk penuh, dan file besar.

Validasi ini dilakukan setelah kriteria produk terpenuhi, bukan sebagai pengganti perbaikan produk.

### P1 — AI provider live dan kuota
Belum dilakukan pengujian live untuk 401, 403, 402, 429, 5xx, timeout, DNS/offline, kuota habis, model tidak tersedia, dan fallback. Free Tier dan ketersediaan model dapat berubah; allowlist harus diperiksa berkala. Tidak boleh ada fallback otomatis ke layanan yang mungkin menagih biaya.

### P1 — Kredensial at-rest
Token bridge menggunakan Android Keystore, tetapi file API key provider masih berupa teks di penyimpanan privat aplikasi. Backup sudah dikecualikan; enkripsi file provider dengan key non-exportable dan migrasi konfigurasi lama masih perlu dikerjakan.

### P1 — Ekstensi/MCP dan integrasi platform
Status koneksi, izin, tool execution, error handling, serta tiap extension/MCP belum diaudit menyeluruh. Jangan menyatakan fitur tersebut siap sebelum tes koneksi dan pemanggilan tool lulus.

### P1 — Retry dan recovery
Render yang terputus dipulihkan sebagai status `interrupted`, bukan otomatis diulang. Retry harus diuji secara eksplisit agar tidak menghasilkan render ganda atau overwrite file. Download, TTS, chat, dan agent job juga masih membutuhkan uji kill/restart menyeluruh.

## 5. Kriteria penerimaan sebelum validasi Android

1. Tidak ada blocker P0.
2. Setiap fitur utama memiliki status yang jujur: tersedia, belum selesai, gagal, atau tidak terhubung.
3. Jalur inti lulus integrasi dan E2E, termasuk provider gratis dan mode tanpa provider.
4. Error jaringan, kuota, model, storage, file, permission, timeout, dan process death terlihat dan dapat dipulihkan.
5. Data proyek, sesi, panduan, media, dan job tidak hilang atau tertimpa diam-diam.
6. Tidak ada akses silang workspace atau kebocoran token/API key pada log, URL, backup, maupun respons UI.
7. File hasil TTS/audio/video benar-benar dapat diputar dan lolos validasi media.
8. Tidak ada kegagalan kritis di Extensions/MCP, Library, Channel/DNA, Pattern, dan Publish Kit.
9. Tes CI pada commit head branch seluruhnya lulus.
10. Baru setelah seluruh kriteria di atas terpenuhi, jalankan validasi Android. APK build bukan prioritas atau bukti kesiapan produk.

## 6. Keputusan rilis

Perubahan belum digabung ke `main`. APK belum dibangun. Status produk tetap **belum siap rilis** sampai blocker di atas ditutup dan dibuktikan dengan hasil pengujian.
