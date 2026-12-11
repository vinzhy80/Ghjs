# Content Studio

Content Studio adalah platform AI untuk pembuatan konten lintas format. Sasaran proyek adalah alur kerja lengkap yang dapat diandalkan—bukan sekadar UI atau APK yang berhasil dibangun.

## Sumber kebenaran proyek

- Baseline produk: branch main.
- Roadmap resmi 8 fase: [ROADMAP.md](https://github.com/vinzhy80/Ghjs/blob/docs/content-studio-roadmap/ROADMAP.md).
- Audit dan bukti Fase 0: [laporan audit](https://github.com/vinzhy80/Ghjs/blob/phase-0/audit-progress/docs/audit/PHASE-0-AUDIT-PROGRESS-2026-12-07.md).
- Peta semua branch dan keputusan retensi/pembersihan: [docs/BRANCH-GUIDE.md](docs/BRANCH-GUIDE.md).
- Aturan kerja lintas sesi: PROJECT_MEMORY.md dan SESSION_HANDOFF.md.

## Status terkini — 11 Desember 2026 (PR #90 sedang divalidasi)

- Baseline produk: `main@ce067d4e411948d68f4706f663eed83d253958a3`. PR #82–#89 merged. PR #90 OPEN / UNMERGED pada `test/phase0-live-provider-ui-acceptance-20261210`, head `c03329c89f910b5c924aca30c982df0b5fc7d28e`.
- PR #82 (`60deb6f9ede7f873eec10eb5934cebe5a483548e`): hardening bootstrap Termux/CA, relokasi symlink paket ke prefix privat, instalasi paket fail-closed, dan kompatibilitas respons Gallery. Post-merge Engine Tests `48438322817` SUCCESS.
- PR #83 (`cf49ce60088f1a51779977d253939fca0102af23`): persistensi transisi render job dan pemulihan status interrupted saat manifest gagal ditulis. Exact-head runs `48439033387` / `48439390932` dan post-merge run `48439674485` SUCCESS.
- PR #84 (`3eb51fc600014ccd663871d01c16d4b82d943f29`, AUD-149): strict no-follow JSON reads dan atomic persistence untuk Channel DNA, Living Patterns, serta global/project Memory. Exact-head runs `48441781072` / `48441790946` dan post-merge run `48442216146` SUCCESS.
- PR #85 (`fdf42fd38b2fdc7a0d4de143983613d34c476726`, AUD-150): Compose instrumentation Home → Chat UI → ChatController → Bridge → engine via OpenAI-compatible loopback; fallback provider dimatikan; stream response dan isi riwayat sesi diverifikasi. Exact-head run `48446744629` dan post-merge run `48447135519` SUCCESS.
- PR #86 (`7ddcc126ecb65c751bbf6c8d7d08733cab521426`): isolasi test agar workspace/sesi pengguna sebelumnya dipulihkan, sesi QA dibuat terpisah, dan hanya sesi QA yang dihapus. Exact-head PR run `48447268158` dan post-merge run `48447928987` SUCCESS.
- PR #87 (`654b7eda6fba0c82d6c428f8dc7dc414f53b4ec7`, AUD-151): instrumentation Edge neural TTS gratis → FFprobe → render FFmpeg dengan visual lokal → verifikasi audio non-silent → Gallery. Exact-head PR run `48448948955` dan post-merge run `48449296374` SUCCESS.
- PR #88 (`7e30be117aa277507a2a000bdf20fdb959d42351`, AUD-152): Edge TTS dipin ke `7.4.2`, versi terpasang diverifikasi, dan endpoint mengembalikan 503 bila dependency tidak dapat dipasang/diverifikasi. Exact-head push runs `48449912214` / `48449894983` dan post-merge run `48450347383` SUCCESS; Python 285/285, Node 91/91, Kotlin production compile, JVM tests, instrumentation-source compile lulus.
- PR #89 (`35804bc4236236661de77fddc7106bd82edc3aab`, AUD-153): Chat UI local-provider test kini mengirim tiga tool calls Master CLI untuk membuat proyek, menyimpan naskah, dan memecahnya menjadi tiga scenes. Test memverifikasi tool schema, tiga tool results, metadata project, script, dan narration scenes. Exact-head PR run `48451206333` dan push run `48451147979` SUCCESS; Python 285/285, Node 91/91, Android Kotlin production compile, JVM tests, instrumentation-source compile lulus. Post-merge run `48451567941` SUCCESS untuk Python/unit, Node/Bridge 91/91, Android production Kotlin compile, JVM tests, dan instrumentation-source compile.
- Batas bukti: CI mengompilasi instrumentation source; belum menjalankan Chat UI/TTS tests pada perangkat. Loopback mock menguji tool round-trip tanpa biaya eksternal, bukan pengganti provider AI live. TTS memakai layanan online Edge tanpa API key, tetapi bukan offline.
- Fase 0 tetap **IN PROGRESS / NOT ACCEPTED**. Fase 1 belum diotorisasi. Release APK packaging tetap ditunda. Skor dan persentase progres tidak digunakan.

## Blocker Fase 0

1. Jalankan seluruh instrumentation suite pada Android ARM64 fisik setelah PR #82–#89, termasuk bootstrap/PIP CA, Chat UI + Master CLI tool calls, Edge TTS → FFmpeg render → Gallery, FFmpeg/FFprobe, Gallery/MediaStore, playback/delete, dan app/Bridge restart. Firebase Test Lab sebelumnya pernah menolak alokasi dengan `TEST_QUOTA_EXCEEDED`.
2. Jalankan acceptance terpisah dengan provider AI free-tier live yang terverifikasi: Chat UI → provider → tool execution → respons streaming → riwayat sesi. Loopback mock hanya menguji jalur deterministik, bukan pengganti provider live.
3. Jalankan pipeline produksi penuh dari prompt → script/scenes → pencarian/pengunduhan aset stok → penugasan visual → TTS/audio → FFmpeg render → FFprobe → Gallery; instrumentation saat ini menguji pembuatan script/scenes dan TTS/render secara terpisah dengan visual lokal.
4. Verifikasi Gallery/MediaStore, refresh/retry, playback, delete, dan last-known-good state pada perangkat.
5. Force-stop/restart aplikasi dan Bridge; pastikan sesi chat, metadata project, render job/output, dan Gallery pulih benar.
6. Tutup regresi dan tinjau seluruh acceptance criteria Fase 0 berdasarkan artefak JUnit/logcat dan hasil E2E.

Workflow perangkat ada di `.github/workflows/android-device-acceptance.yml`. Firebase lane memerlukan secret `FIREBASE_SERVICE_ACCOUNT_JSON` dan variable `FIREBASE_PROJECT_ID`; OpenRouter hanya opsional untuk live Chat UI test dan 429 tidak boleh menghentikan physical runtime/media suite. Bila kuota Firebase penuh, alternatif USB lokal tersedia melalui `bash android/scripts/run-physical-device-acceptance.sh` pada workstation dengan perangkat ARM64 fisik terhubung. Jangan mengklaim penerimaan perangkat atau provider live sebelum artefak tes tersedia.

- Egress yt-dlp: PR #66 memaksa jalur HTTP(S) downloader yang didukung melalui proxy loopback dengan validasi/pinning IP publik, port 80/443, native HLS, dan protocol allowlist. Ini bukan OS-level firewall/network namespace; belum membuktikan semua direct-socket code path mustahil, dan belum diuji pada Android nyata.
- AUD-138: perbaiki pelaporan sukses setelah media disalin ke project (opts.project menggantikan project_name yang tidak didefinisikan); regresi memeriksa file tujuan dan JSON sukses.


## Tata kelola branch dan build

main adalah satu-satunya baseline produk. Jangan merge branch lama secara wholesale dan jangan hapus branch hanya karena PR sudah ditutup. Periksa patch unik, bukti tes, serta ketergantungan workflow terlebih dahulu; lihat peta lengkap di docs/BRANCH-GUIDE.md.

APK bukan metrik kesiapan dan bukan prioritas selama blocker Fase 0 masih terbuka. Debug APK hanya boleh dipakai sebagai input workflow QA perangkat yang diotorisasi; jangan membuat release APK untuk menyamarkan kegagalan alur produk. Fase 1 tetap belum diotorisasi sampai Fase 0 diterima dan pengguna mengonfirmasi.

Status proyek ditetapkan berdasarkan acceptance gate dan bukti eksekusi, bukan skor numerik.

## Riwayat penerimaan — 10 Desember 2026 (sebelum perubahan ARM64 11 Desember)

- PR #90 masih terbuka dan belum terintegrasi ke `main`; source/test yang diverifikasi berada pada `33d5dbe0f87114d0f4b32f8d1c5e62f8e05f45d4`.
- Engine Tests run `48509102673` lulus: Python 299/299, Node/Bridge 91/91, Android production Kotlin compile, JVM tests, dan instrumentation-source compile.
- Android Emulator Acceptance run `48509102499` lulus dengan JUnit 7/7 pada Android API 35 x86_64. Mencakup Chat UI dengan provider lokal, bootstrap, FFmpeg/FFprobe, Gallery, restart app/Bridge, Edge TTS, dan media acquisition.
- Batas verifikasi: YouTube search tidak terverifikasi karena bot/sign-in challenge; sample W3C terkontrol dan Wikimedia stock berhasil. OpenRouter live test dilewati, dan ini bukan perangkat ARM64 fisik.
- Gate masih terbuka: Firebase Test Lab ARM64 + real OpenRouter Chat UI/Master CLI; lalu full prompt-to-video production flow dalam satu perjalanan pengguna. Phase 0 tetap IN PROGRESS / NOT ACCEPTED. APK release tidak diprioritaskan.

## Checkpoint teknis — 10 Desember 2026 (PR #90)

- Master CLI `media assign` diperbaiki untuk memakai response aktual `projectFile`, memvalidasi scene sebelum download, membatasi hasil unduhan ke canonical workspace, serta menguji ulang metadata sebelum menyimpan visual. Empat regresi Python baru lulus.
- Chat UI acceptance diperluas agar local-provider dan live-provider test meminta tool keempat untuk mengunduh sample W3C dan menautkannya ke scene.
- Engine Tests pada head `8d329bd90f39d3945802569ee443055b64676ec2`: Python 303/303, Node/Bridge 91/91, Android Kotlin production compile, JVM tests, dan instrumentation-source compile lulus.
- Ada kegagalan emulator sebelumnya: Python/yt-dlp Scudo heap corruption + SIGABRT setelah YouTube bot challenge. Perbaikan proxy pada `8d329bd` menghapus socket shutdown lintas-thread; hasil emulator ulang masih wajib diperiksa sebelum dinyatakan selesai.
- Ditemukan gap lain: Master CLI TTS masih memanggil `edge_tts` langsung dan belum memakai instalasi/verifikasi Bridge yang dipin ke `7.4.2`. Fase 0 tetap IN PROGRESS / NOT ACCEPTED; APK release tetap ditunda.


## Checkpoint teknis — 11 Desember 2026 (PR #90)

- PR #90 tetap terbuka dan belum terintegrasi ke main. Head checkpoint 9f1185f83ead4f9c1491dac1c78a2d8958006bac.
- Perbaikan workflow dd7d276 menghilangkan hard dependency OpenRouter pada Firebase ARM64 suite. Jika provider tidak tersedia/429, hanya live Chat UI test yang dilewati; tes runtime, media, FFmpeg, Gallery, dan restart tetap berjalan. Provider skip bukan pass.
- Python suite exact-head run 48712852915: 355 tests SUCCESS, termasuk shell syntax dan Bridge JavaScript/auth contract. Kotlin/JVM/instrumentation compile masih berjalan saat checkpoint; emulator run menunggu antrean.
- Firebase run 48712733775 (parent dd7d276) sudah berhasil melewati validasi credential, OpenRouter preflight, SDK, dan unduhan bootstrap Termux aarch64; build debug/instrumentation QA APK masih berjalan. Belum ada alokasi perangkat atau hasil ARM64 fisik.
- Runner lokal tanpa Firebase: android/scripts/run-physical-device-acceptance.sh. Memvalidasi satu perangkat fisik ARM64 dan menolak emulator; merekam JUnit/logcat. Source shell lolos pemeriksaan sintaks CI, tetapi belum dieksekusi pada handset.
- YouTube tetap NOT VERIFIED: run lama memperoleh bot challenge, bukan video ID; unduhan YouTube nyata belum berjalan. Cookie Netscape app-private sudah ada, tetapi bukti search/download pada ARM64 tetap wajib.
- Phase 0 IN PROGRESS / NOT ACCEPTED. Release APK tetap ditunda.

## Checkpoint acceptance — 11 Desember 2026 (PR #90 head c03329c)

- Emulator ARM-independent app suite, run 48712737663: 6/7 passed. Real render/FFprobe, TTS, Chat UI, Gallery and restart gates passed. One media test failed because yt-dlp 2026.12.06 reached YouTube but received a bot/sign-in challenge; no valid video ID and no YouTube download were produced. Wikimedia stock scrape and Gallery indexing worked.
- Physical Firebase run 48712733775 has passed credential validation, OpenRouter preflight, Android SDK, Termux aarch64 bootstrap, QA debug/instrumentation build, Google auth and gcloud setup. Firebase physical test invocation is still in progress; there is no terminal matrix/quota outcome yet.
- Local no-cost real-device fallback: bash android/scripts/run-physical-device-acceptance.sh. Requires an actual USB-connected ARM64 handset and preserves the private app data; import a Netscape cookies.txt in Settings → Akses YouTube (opsional) before the run. The runner has not been executed in this environment because adb/handset are unavailable.
- Commit c03329c adds a cookie-availability boolean probe to the media acceptance report without exposing cookie values or paths. Exact-head CI is still validating this patch.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. No release APK.

## Checkpoint teknis — 11 Desember 2026 (PR #90)

- PR #90 belum merged. Baseline main tidak berubah. Head integrasi saat catatan c774317.
- Firebase telah menjalankan perangkat fisik akita Android 35. Run 48715016647: 6 lulus, 1 gagal, 1 dilewati; kegagalan detail belum bisa dibaca karena collector GCS pertama kali tidak membuat direktori tujuan.
- Commit c774317 memperbaiki pengumpulan bukti dengan membuat direktori terlebih dahulu. Run fisik baru 48716464778 sedang berjalan dan akan mengarsipkan JUnit/logcat.
- Engine Python + Kotlin/JVM/instrumentation-source checks pada c774317 lulus. Emulator acceptance masih berjalan.
- Emulator sebelumnya membuktikan YouTube challenge karena tidak ada cookie privat; Wikimedia stock acquisition, FFmpeg/FFprobe, TTS, Gallery dan restart lulus. YouTube download belum terverifikasi.
- Fallback gratis tanpa Firebase tersedia: android/scripts/run-physical-device-acceptance.sh pada handset ARM64 nyata. Pengujian dengan cookie perlu impor di Settings pada ponsel yang sama.
- Phase 0 tetap IN PROGRESS / NOT ACCEPTED; tidak ada APK rilis.