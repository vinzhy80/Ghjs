# Fase 0 — Review Bridge, Persistensi, dan Kontrak HTTP

Tanggal: 2026-12-07  
Repository: `vinzhy80/Ghjs`  
Baseline kode yang diperiksa: `main@a3c24864851aad70155d4c580ac560daf840bb52`  
Branch dokumentasi: `docs/content-studio-roadmap`  
Status: temuan statis; belum diuji melalui runtime Android.

## 1. Ruang lingkup pemeriksaan

Pemeriksaan lanjutan dilakukan pada `android/app/src/main/assets/studio-bridge.js`, `LinuxRuntimeManager.kt`, `engine/provider_config.py`, `engine/task_router.py`, dan `engine/usage_tracker.py`. Fokusnya adalah kontrak HTTP, persistensi, status provider/kuota, dan konsistensi kegagalan. Ini bukan klaim bahwa semua endpoint telah dipetakan ke seluruh call-site UI.

## 2. Temuan baru yang terkonfirmasi

| ID | Prioritas | Lokasi | Temuan | Dampak |
|---|---|---|---|---|
| F0-DATA-01 | P1 | `studio-bridge.js` — `writeMemory()` dan POST/DELETE `/memory` | Fungsi penulisan memori menangkap semua exception tulis/rename lalu tidak mengembalikan status kegagalan. Handler POST/DELETE tetap mengirim HTTP 200 `status: ok`. | UI dapat menganggap memori tersimpan/terhapus padahal operasi disk gagal. Ini berisiko kehilangan data dan state UI tidak sesuai penyimpanan. |
| F0-DATA-02 | P2 | `studio-bridge.js` — `writeState()`, `writePatterns()`, `writeChannels()` | Sejumlah helper persistensi menangkap exception dan mengabaikannya. Pemanggil tidak mendapat hasil sukses/gagal yang dapat diandalkan. | Perubahan state aktif, pola, atau channel berpotensi tidak tersimpan tanpa sinyal error yang dapat ditampilkan UI. |
| F0-API-01 | P2 | HTTP router `studio-bridge.js` | Beberapa handler membaca JSON dengan pola `catch (_) {}` lalu melanjutkan menggunakan body kosong. Pola ini terlihat pada operasi channel, workspace, session, dan stop chat; handler lain sudah mengembalikan 400 untuk JSON tidak valid. | Kontrak error tidak konsisten; payload rusak dapat berubah menjadi error validasi yang menyesatkan atau operasi default, bukan respons eksplisit JSON invalid. |
| F0-API-02 | P2 | `studio-bridge.js` — endpoint provider test/login | Kegagalan eksekusi provider test/login dikembalikan sebagai HTTP 200 dengan `ok: false`; endpoint status provider juga mengemas kegagalan dalam respons 200. | Klien yang hanya memeriksa status HTTP dapat menganggap request berhasil. UI wajib membaca body secara benar; kontrak perlu diseragamkan atau didokumentasikan. |
| F0-AI-01 | P1 | `engine/task_router.py` — `_quota_ok()` | Jika usage tracker tidak tersedia, tidak mengenali provider, atau melempar exception, helper mengembalikan `True` (fail-open). | Auto Router dapat memilih provider ketika status kuota sebenarnya tidak diketahui. Perlu membedakan unknown dari available dan menetapkan kebijakan fail-closed yang sesuai, tanpa mengunci seluruh provider jika kuota memang tidak dapat dilacak. |
| F0-AI-02 | P2 | `engine/usage_tracker.py` — `BASELINE_LIMITS` | Tracker memiliki angka baseline statis untuk beberapa provider (misalnya Gemini/Groq/OpenRouter) sekaligus mendukung live headers. Baseline statis tidak membuktikan kuota aktual akun/model dan dapat berubah sewaktu-waktu. | UI berisiko menampilkan angka sebagai batas resmi/aktual padahal hanya estimasi konfigurasi. Label sumber, waktu sinkronisasi, dan status unknown perlu jelas. |

## 3. Kontrak endpoint yang ditelusuri pada router

Kelompok route yang terlihat langsung pada router bridge mencakup:

- Health: `GET /health`.
- Channel: `GET/POST /channels`, `PUT/DELETE /channels/:id`, `POST /channels/:id/extract-dna`.
- Workspace: `GET/POST /workspaces`, `GET/PUT /workspaces/:name/project`, `GET /workspaces/:name/files`, `DELETE /workspaces/:name`, render dan status render, save/apply pattern, promote DNA, sync VO duration, publish kit.
- Pattern dan library: `GET/POST /patterns`, `DELETE /patterns/:id`, `GET /library`, `DELETE /library/:category/:name`, `POST /library/copy-to-workspace`.
- Session/chat: `GET/POST /sessions`, `GET/DELETE /sessions/:id`, `POST /chat`, `POST /chat/stop`.
- Provider/model: katalog model, tes provider, status/login/login status/login code, refresh model, get/save provider settings.
- Media: upload attachment, media config/search/download/update-ytdlp.
- Memory/extensions/gallery/projects: memory CRUD, skills/MCP listing, gallery/media index/stream/thumb/delete, project list/delete.
- Produksi audio: `POST /tts`, `POST /audio/master`.

Daftar di atas merupakan inventaris route yang diperiksa pada bagian router, bukan bukti bahwa setiap route mempunyai UI yang aktif atau semua request/response telah diuji. Pemetaan call-site Kotlin dan UI masih harus dituntaskan.

## 4. Rekomendasi verifikasi untuk Fase 0

1. Buat uji persistensi dengan direktori read-only, disk penuh/simulasi ENOSPC, kegagalan rename, dan file JSON korup. Pastikan API tidak mengembalikan sukses palsu.
2. Uji JSON malformed, body kosong, body terlalu besar, dan tipe field salah untuk setiap endpoint mutasi.
3. Uji kontrak HTTP berdasarkan kelas hasil: sukses, validasi, autentikasi, kuota, provider tidak tersedia, timeout, dan kesalahan internal.
4. Uji kondisi usage tracker hilang/korup, provider tanpa kuota terukur, header rate-limit parsial, serta retry-after.
5. Cocokkan seluruh route dengan wrapper `LinuxRuntimeManager` dan call-site layar Compose; catat yang belum dipakai UI, wrapper tanpa handler, serta fitur UI tanpa endpoint.

## 5. Batasan bukti

Semua temuan di dokumen ini berasal dari inspeksi statis kode pada baseline yang disebutkan. Belum dilakukan fault injection, uji disk penuh, uji HTTP runtime, atau pengujian pada perangkat Android. Temuan harus diuji ulang dengan test harness sebelum dinyatakan sebagai reproduksi runtime.

Status Fase 0 tetap **IN PROGRESS**. Tidak ada perubahan kode produksi dalam pekerjaan ini.
