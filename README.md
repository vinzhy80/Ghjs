# Content Studio

Content Studio adalah platform AI untuk pembuatan konten lintas format. Sasaran proyek adalah alur kerja lengkap yang dapat diandalkan—bukan sekadar UI atau APK yang berhasil dibangun.

## Sumber kebenaran proyek

- Baseline produk: branch main.
- Roadmap resmi 8 fase: [ROADMAP.md](https://github.com/vinzhy80/Ghjs/blob/docs/content-studio-roadmap/ROADMAP.md).
- Audit dan bukti Fase 0: [laporan audit](https://github.com/vinzhy80/Ghjs/blob/phase-0/audit-progress/docs/audit/PHASE-0-AUDIT-PROGRESS-2026-12-07.md).
- Peta semua branch dan keputusan retensi/pembersihan: [docs/BRANCH-GUIDE.md](docs/BRANCH-GUIDE.md).
- Aturan kerja lintas sesi: PROJECT_MEMORY.md dan SESSION_HANDOFF.md.

## Status terkini — 10 Desember 2026 (PR #82–#85 terintegrasi)

- Baseline produk: `main@fdf42fd38b2fdc7a0d4de143983613d34c476726`. PR #82–#85 merged. PR #86 adalah follow-up test-isolation yang masih terbuka; belum ada PR produk lain pada pemeriksaan terakhir.
- PR #82 (`60deb6f9ede7f873eec10eb5934cebe5a483548e)): hardening bootstrap Termux/CA, relokasi symlink paket ke prefix privat, instalasi paket fail-closed, dan kompatibilitas bentuk respons Gallery. Post-merge Engine Tests run `48438322817` SUCCESS.
- PR #83 (`cf49ce60088f1a51779977d253939fca0102af23`): persistensi transisi render job dan pemulihan status interrupted saat manifest gagal ditulis. Exact-head runs `48439033387` / `48439390932` dan post-merge run `48439674485` SUCCESS.
- PR #84 (`3eb51fc600014ccd663871d01c16d4b82d943f29`, AUD-149): strict no-follow JSON reads dan atomic persistence untuk Channel DNA, Living Patterns, serta global/project Memory. Exact-head runs `48441781072` / `48441790946` dan post-merge run `48442216146` SUCCESS; Python 285/285, Node/Bridge 89/89, Android Kotlin/JVM/instrumentation compile lulus.
- PR #85 (`fdf42fd38b2fdc7a0d4de143983613d34c476726`, AUD-150): menambahkan instrumentation Compose yang mengirim prompt dari Home → Chat UI → ChatController → Bridge → engine melalui endpoint OpenAI-compatible loopback; memeriksa stream response dan riwayat sesi yang tersimpan. Provider fallback dimatikan; tidak ada request eksternal/biaya provider. Exact-head PR run `48446744629` dan post-merge Engine Tests run `48447135519` SUCCESS.
- PR #86 (`91ba98e0d8c80cef4f5596ae4ffa4d0baac8f5ed`) memperketat isolasi test agar workspace dan sesi pengguna yang sudah ada dipulihkan, serta hanya sesi QA yang dihapus. CI exact-head masih berjalan pada checkpoint ini.
- Batas bukti: Engine Tests mengompilasi sumber instrumentation; tidak menjalankan test Chat UI di perangkat. Satu request OpenRouter gratis run `48310129918` tetap hanya provider smoke test dengan `usage.cost=0`, bukan bukti alur produksi penuh.
- Fase 0 tetap **IN PROGRESS / NOT ACCEPTED**. Fase 1 belum diotorisasi. Release APK packaging tetap ditunda. Skor dan persentase progres tidak digunakan.

## Blocker Fase 0

1. Jalankan seluruh instrumentation suite pada Android ARM64 fisik setelah perbaikan PR #82–#86, termasuk bootstrap/PIP CA, Chat UI local-provider test, FFmpeg/FFprobe, Gallery/MediaStore, playback/delete, dan app/Bridge restart. Firebase Test Lab sebelumnya pernah menolak alokasi dengan `TEST_QUOTA_EXCEEDED`.
2. Jalankan satu acceptance terpisah dengan provider AI free-tier live yang terverifikasi: Chat UI → provider → respons streaming → riwayat sesi. Loopback mock hanya menguji jalur UI/Bridge/engine secara deterministik, bukan pengganti provider live.
3. Jalankan pipeline produksi dari prompt → script/scenes → sumber/generasi aset → TTS/audio → FFmpeg render → FFprobe → Gallery, bukan hanya fixture render yang dipanggil langsung ke Bridge.
4. Verifikasi Gallery/MediaStore, refresh/retry, playback, delete, dan last-known-good state pada perangkat.
5. Force-stop/restart aplikasi dan Bridge; pastikan sesi chat, metadata project, render job/output, dan Gallery pulih benar.
6. Tutup regresi dan tinjau seluruh acceptance criteria Fase 0 berdasarkan artefak JUnit/logcat dan hasil E2E.

Workflow perangkat ada di `.github/workflows/android-device-acceptance.yml`. Workflow ini manual dan memerlukan secret `FIREBASE_SERVICE_ACCOUNT_JSON` serta variable `FIREBASE_PROJECT_ID`. Jangan mengklaim penerimaan perangkat atau provider live sebelum artefak tes tersedia.

- Egress yt-dlp: PR #66 memaksa jalur HTTP(S) downloader yang didukung melalui proxy loopback dengan validasi/pinning IP publik, port 80/443, native HLS, dan protocol allowlist. Ini bukan OS-level firewall/network namespace; belum membuktikan semua direct-socket code path mustahil, dan belum diuji pada Android nyata.
- AUD-138: perbaiki pelaporan sukses setelah media disalin ke project (opts.project menggantikan project_name yang tidak didefinisikan); regresi memeriksa file tujuan dan JSON sukses.


## Tata kelola branch dan build

main adalah satu-satunya baseline produk. Jangan merge branch lama secara wholesale dan jangan hapus branch hanya karena PR sudah ditutup. Periksa patch unik, bukti tes, serta ketergantungan workflow terlebih dahulu; lihat peta lengkap di docs/BRANCH-GUIDE.md.

APK bukan metrik kesiapan dan bukan prioritas selama blocker Fase 0 masih terbuka. Debug APK hanya boleh dipakai sebagai input workflow QA perangkat yang diotorisasi; jangan membuat release APK untuk menyamarkan kegagalan alur produk. Fase 1 tetap belum diotorisasi sampai Fase 0 diterima dan pengguna mengonfirmasi.

Status proyek ditetapkan berdasarkan acceptance gate dan bukti eksekusi, bukan skor numerik.
