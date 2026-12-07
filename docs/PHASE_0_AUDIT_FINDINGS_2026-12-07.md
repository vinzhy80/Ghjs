# Fase 0 — Temuan Audit Lanjutan

Tanggal pemeriksaan: 2026-12-07  
Repository: `vinzhy80/Ghjs`  
Baseline branch utama: `main`  
Baseline commit: `a3c24864851aad70155d4c580ac560daf840bb52`  
Status: **IN PROGRESS — audit belum lengkap; tidak ada fase berikutnya yang dimulai.**

## 1. Cakupan yang benar-benar diperiksa

- Struktur repository dan pohon file Android, engine Python, bridge Node.js, tests, serta workflow CI.
- Konfigurasi Gradle, AndroidManifest, bootstrap installer, runtime manager, API client, dan bridge.
- Jalur runtime Android: direktori privat aplikasi, Termux prefix, environment process, bridge loopback, dan startup server.
- Pemeriksaan awal rendering dan validasi output.
- Dua pull request draft yang berisi pekerjaan hardening sebelumnya.
- Status CI pada baseline `main` dan kedua head PR.

Ini merupakan pemeriksaan statis dan penelusuran kode. Instalasi, operasi provider, rendering penuh, serta lifecycle belum diuji pada perangkat Android nyata dalam pemeriksaan ini.

## 2. Temuan terkonfirmasi pada baseline main

| ID | Prioritas | Lokasi | Temuan dan dampak |
|---|---|---|---|
| F0-SEC-01 | P1 | `BootstrapInstaller.kt` | Ekstraksi ZIP bootstrap menulis entry langsung ke staging dengan `File(stagingPath, entry.name)` tanpa pemeriksaan canonical path. File ZIP dengan path traversal dapat keluar dari staging. |
| F0-SEC-02 | P1 | `BootstrapInstaller.kt` | Target dan lokasi symlink dari `SYMLINKS.txt` belum dibatasi secara memadai ke prefix aplikasi. Symlink dapat menunjuk ke lokasi di luar prefix jika input arsip tidak tepercaya atau rusak. |
| F0-SEC-03 | P1 | `AndroidManifest.xml` | `usesCleartextTraffic=true` mengizinkan cleartext secara luas pada level aplikasi. Bridge memang menggunakan loopback dan token, tetapi kebijakan cleartext global tetap lebih longgar daripada yang diperlukan. |
| F0-REL-01 | P1 | `studio-bridge.js` | Jalur final render memeriksa file ada dan ukurannya tidak nol, lalu menandai job selesai. Pemeriksaan tersebut belum membuktikan stream video valid, durasi positif, resolusi sesuai, atau file dapat diputar. Output rusak berisiko dianggap sukses. |
| F0-REL-02 | P2 | `engine/runtime.py`, `studio-bridge.js`, `LinuxRuntimeManager.kt` | Masih terdapat fallback path lama `/data/user/0/com.agy` meskipun applicationId saat ini `com.contentstudio.app`. Jalur utama memakai PREFIX/HOME aktif, sehingga fallback ini tidak selalu dieksekusi; namun fallback usang dapat memilih binary/helper dari lokasi yang salah jika jalur utama tidak tersedia. |
| F0-SEC-04 | P2 | `BootstrapInstaller.kt` | Konfigurasi APT baseline masih memuat `Acquire::AllowInsecureRepositories "true"`. Ini melemahkan verifikasi keaslian repository paket. |
| F0-PLAT-01 | P2 | `android/app/build.gradle.kts` | `targetSdk 28` jauh di bawah target Android modern. Catatan proyek menyebut alasan kompatibilitas runtime; perubahan tidak boleh dilakukan secara membabi buta, tetapi perlu audit terpisah untuk keamanan, permission, foreground service, dan distribusi. |

## 3. Pull request hardening yang belum terintegrasi

### PR #1 — Security and reliability hardening
- Status: OPEN, DRAFT, belum merged.
- Head: `66adb5453d8ef08ab0acb74849ccb96d4606aaff`.
- Base: `codex/stabilization-audit`, bukan `main`.
- GitHub melaporkan `mergeable=false` pada saat pemeriksaan.
- Deskripsi PR menyatakan perbaikan ZIP traversal/symlink confinement, checksum bootstrap, penghapusan downgrade HTTPS dan APT insecure, QA audio, retry unduhan, serta penghapusan fallback `com.agy`.
- Workflow Build Android APK ARM64 pada head PR selesai dengan kesimpulan SUCCESS. Step bridge syntax, bridge tests, Python compile/tests, Android path safety tests, unduhan bootstrap, build APK debug, dan upload artefak semuanya berstatus sukses.
- Bukti CI ini bukan bukti instalasi atau runtime berhasil pada perangkat fisik.

### PR #2 — Audit & perbaikan keamanan, routing gratis, dan guardrail produksi
- Status: OPEN, DRAFT, belum merged.
- Head: `359462d329720ab262c7825b908d7168f27c2657`.
- Base: `main`.
- GitHub melaporkan `mergeable=false` pada saat pemeriksaan.
- Deskripsi PR menyatakan perbaikan workspace audio/TTS, autentikasi Gemini melalui header, penghapusan fallback otomatis berbayar, penanganan kuota tidak diketahui, penghapusan substitusi media diam-diam, dan quality gates.
- Workflow Quality Gates pada head PR selesai dengan kesimpulan SUCCESS: Python unit tests dan Node bridge regression tests lulus.
- Lulusnya dua job ini tidak membuktikan alur UI-ke-hasil dan render penuh telah lulus.

**Keputusan audit:** kedua PR tidak digabung otomatis. PR #1 berbasis branch selain main dan kedua PR berstatus draft/non-mergeable. Integrasi harus melalui pemeriksaan diff, konflik, overlap file, dan regresi pada satu basis kerja yang konsisten.

## 4. Bukti CI baseline main

Commit `a3c24864851aad70155d4c580ac560daf840bb52` memiliki workflow `Engine Tests` dengan status completed/success. Workflow ini bukan quality gate menyeluruh untuk aplikasi Android dan tidak menggantikan pengujian UI, bridge, runtime, media, serta perangkat nyata.

## 5. Pekerjaan Fase 0 yang masih terbuka

- Inventaris layar Compose, navigasi, aksi, state, dan keterhubungan setiap kontrol UI.
- Pemetaan endpoint bridge ke handler Android, modul engine, provider/worker, dan persistensi.
- Matriks fitur: berfungsi, parsial, UI-only, rusak, belum terhubung, dan belum diuji.
- Audit autentikasi bridge dan semua endpoint sensitif.
- Audit seluruh akses file/workspace, import, export, arsip, unduhan, symlink, dan path traversal.
- Audit AI gratis per tugas, model, provider, fallback, kuota, dan perilaku saat kegagalan.
- Audit audio/TTS, media fetcher, scene planning, render, recovery, dan validasi output.
- Audit ketergantungan runtime dan kompatibilitas Android 13 pada perangkat sasaran.
- Jalankan skenario integrasi end-to-end dan dokumentasikan bukti reproduksi serta hasil.
- Periksa semua perubahan pada PR draft sebelum menentukan strategi integrasi.

## 6. Aturan status

Temuan di atas dicatat sebagai temuan audit, bukan klaim bahwa perbaikannya sudah dilakukan. Fase 0 tetap **IN PROGRESS**. Tidak ada status COMPLETE/READY FOR REVIEW sampai cakupan audit dan acceptance criteria Fase 0 terpenuhi serta bukti pengujian dapat diperiksa. Fase 1 tidak dimulai tanpa persetujuan pemilik proyek. APK tetap bukan prioritas.
