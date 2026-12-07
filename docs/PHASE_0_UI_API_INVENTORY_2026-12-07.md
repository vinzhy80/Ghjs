# Fase 0 — Inventaris Statis UI dan API

Tanggal: 2026-12-07  
Baseline: `main@a3c24864851aad70155d4c580ac560daf840bb52`  
Status: inventaris awal, belum merupakan verifikasi end-to-end.

## 1. Permukaan UI yang teridentifikasi

File layar Compose utama yang ditemukan:

- `AppShell.kt` — shell aplikasi dan navigasi.
- `SetupScreen.kt` — bootstrap/setup runtime.
- `HomeScreen.kt` dan `HomeSheets.kt` — beranda dan lembar aksi.
- `ChatScreen.kt` — percakapan dan input agent.
- `ProjectBoardScreen.kt` — workspace, script, scene, media, render, publish kit.
- `VoiceoverScreen.kt` — voiceover/TTS dan audio.
- `GalleryScreen.kt` — galeri media.
- `ExtensionsScreen.kt` — skills dan MCP.
- `SettingsScreen.kt` serta tiga bagian settings — provider, konfigurasi aplikasi, engine.
- `CrashScreen.kt` — tampilan pemulihan setelah crash.

Pemindaian teks statis menemukan sekitar 249 baris indikator callback/kontrol (`onClick`, `clickable`, `Button(`) pada file layar yang diperiksa. Angka ini **bukan** jumlah kontrol unik dan bukan bukti bahwa aksi berfungsi; helper/composable, callback yang diteruskan, dan kontrol yang dinamis memerlukan penelusuran manual.

## 2. Kelompok endpoint bridge yang ditemukan

Bridge Node.js memiliki handler untuk kelompok berikut:

- Health dan status runtime.
- Channel CRUD dan ekstraksi DNA.
- Workspace CRUD, project metadata, daftar file, render, status render, publish kit, save/apply pattern, promote DNA, dan sinkronisasi durasi voiceover.
- Pattern CRUD.
- Library list/delete/copy ke workspace.
- Session list/create/read/delete serta chat/stop.
- Katalog model, provider settings, tes provider, status/login provider, dan refresh model.
- Upload attachment.
- Konfigurasi media, pencarian, unduh, dan update yt-dlp.
- Memory list/add/delete.
- Extensions skills dan MCP.
- Gallery/media tree, stream, thumbnail, dan delete.
- Project index.
- TTS dan audio mastering.

Wrapper Android di `LinuxRuntimeManager.kt` ditemukan untuk sebagian besar kelompok inti (health, session, chat stop, workspace, channel, pattern, render, library, extensions, TTS/audio, dan provider settings). Kecocokan lengkap per endpoint belum dinyatakan selesai: beberapa route memerlukan pencocokan terhadap seluruh call site UI dan handler, termasuk method HTTP, payload, response schema, dan error state.

## 3. Temuan integrasi tambahan

| ID | Prioritas | Lokasi | Temuan |
|---|---|---|---|
| F0-UI-01 | P2 | `StudioSettings.kt` | Model `StudioGuide` dan fungsi `loadGuide/saveGuide` menyimpan beberapa panduan workspace melalui SharedPreferences. Dalam empat file pemakai utama yang diperiksa (`ProjectBoardScreen`, `ChatScreen`, `StudioRepository`, dan file settings itu sendiri), pemanggilan fungsi tersebut tidak ditemukan di luar definisinya. Data model ini tampak belum terhubung ke alur UI/engine; perlu pemeriksaan call-site menyeluruh sebelum fitur panduan dianggap tersedia. |
| F0-DOC-01 | P2 | `README.md` pada main | README default branch hanya berisi judul `# Ghjs`; panduan setup, kemampuan, provider gratis, batasan, dan troubleshooting belum tersedia pada main. PR #1 menambahkan dokumentasi, tetapi PR masih draft dan belum merged. |
| F0-DOC-02 | P2 | Roadmap | Roadmap berada pada branch `docs/content-studio-roadmap`, bukan main. Dokumen audit ini juga berada pada branch dokumentasi tersebut. Dengan demikian dokumentasi belum menjadi bagian dari default branch. |

## 4. Batas pemeriksaan

Inventaris ini belum membuktikan bahwa seluruh tombol, endpoint, worker, provider, dan output tersambung benar. Langkah berikutnya adalah membuat matriks per fitur dengan kolom: layar/kontrol, callback, endpoint/method, handler bridge, modul engine, provider/worker, output, persistensi, error/retry/cancel, dan tes reproduksi.

Status Fase 0 tetap **IN PROGRESS**.
