# Content Studio

Content Studio adalah platform AI untuk pembuatan konten lintas format. Sasaran proyek adalah alur kerja lengkap yang dapat diandalkan—bukan sekadar UI atau APK yang berhasil dibangun.

## Sumber kebenaran proyek

- Baseline produk: branch main.
- Roadmap resmi 8 fase: [ROADMAP.md](https://github.com/vinzhy80/Ghjs/blob/docs/content-studio-roadmap/ROADMAP.md).
- Audit dan bukti Fase 0: [laporan audit](https://github.com/vinzhy80/Ghjs/blob/phase-0/audit-progress/docs/audit/PHASE-0-AUDIT-PROGRESS-2026-12-07.md).
- Peta semua branch dan keputusan retensi/pembersihan: [docs/BRANCH-GUIDE.md](docs/BRANCH-GUIDE.md).
- Aturan kerja lintas sesi: PROJECT_MEMORY.md dan SESSION_HANDOFF.md.

## Status terkini — 10 Desember 2026 (PR #82–#84 terintegrasi; CI post-merge hijau)

- Baseline produk: `main@3eb51fc600014ccd663871d01c16d4b82d943f29`. PR terbuka: tidak ada pada pemeriksaan terakhir.
- PR #82 (`60deb6f9ede7f873eec10eb5934cebe5a483548e)): hardening bootstrap Termux/CA, relokasi symlink paket ke prefix privat, instalasi paket fail-closed, dan kompatibilitas bentuk respons Gallery saat ini serta legacy. Post-merge Engine Tests run `48438322817` SUCCESS.
- PR #83 (`cf49ce60088f1a51779977d253939fca0102af23`): persistensi transisi render job dan pemulihan status interrupted ketika penulisan manifest gagal. Exact-head push/PR runs `48439033387` / `48439390932` dan post-merge run `48439674485` SUCCESS.
- PR #84 (`3eb51fc600014ccd663871d01c16d4b82d943f29`, AUD-149): pembacaan JSON Channel, Pattern dan Memory menolak symlink/korupsi; penulisan memakai temporary file, fsync dan penggantian atomik; kegagalan penyimpanan tidak lagi dilaporkan sebagai sukses dan tidak memancarkan UI sync palsu. Exact-head push/PR runs `48441781072` / `48441790946` SUCCESS; post-merge run `48442216146` SUCCESS pada exact merge SHA.
- Bukti CI post-merge PR #84: Python `285/285`, Node/Bridge `89/89`, Android `:app:compileDebugKotlin`, `:app:testDebugUnitTest`, dan `:app:compileDebugAndroidTestKotlin` seluruhnya lulus. Ini bukan penerimaan perangkat fisik atau full UI workflow.
- Satu request OpenRouter gratis pada run `48310129918` menghasilkan respons aktual dengan `usage.cost=0` dan kuota free tidak berubah. Bukti tersebut hanya provider smoke test, bukan jaminan semua fitur/kuota/region atau alur produksi UI.
- Fase 0 tetap **IN PROGRESS / NOT ACCEPTED**. Fase 1 belum diotorisasi. Release APK packaging tetap ditunda. Skor dan persentase progres tidak digunakan.


## Blocker Fase 0

1. Jalankan ulang acceptance pada Android ARM64 fisik setelah perbaikan PR #82, termasuk PIP vendored CA/OpenSSL, saat Firebase Test Lab quota tersedia atau perangkat QA lokal tersedia.
2. Selesaikan satu alur Chat UI yang benar-benar dikirim melalui ChatController → Bridge → engine → provider AI terverifikasi, dengan respons stream yang dipersist sebagai riwayat sesi. Gunakan jalur tanpa biaya untuk acceptance produk; mock provider hanya boleh menjadi tes deterministik, bukan pengganti bukti provider gratis live.
3. Jalankan pipeline produksi dari prompt → script/scenes → sumber/generasi aset → TTS/audio → FFmpeg render → FFprobe → Gallery, bukan hanya fixture render yang dipanggil langsung ke Bridge.
4. Verifikasi Gallery/MediaStore, refresh/retry, playback, delete, dan last-known-good state pada perangkat.
5. Force-stop/restart aplikasi dan Bridge; pastikan sesi chat, metadata project, render job/output, dan Gallery pulih benar.
6. Tutup regresi dan tinjau seluruh acceptance criteria Fase 0 satu per satu berdasarkan artefak JUnit/logcat dan hasil E2E.


Workflow perangkat ada di .github/workflows/android-device-acceptance.yml. Workflow ini manual dan memerlukan secret FIREBASE_SERVICE_ACCOUNT_JSON serta variable FIREBASE_PROJECT_ID, atau jalur local USB yang terdokumentasi. Tidak ada klaim penerimaan perangkat atau provider live sebelum bukti tersebut tersimpan.

- Egress yt-dlp: PR #66 memaksa jalur HTTP(S) downloader yang didukung melalui proxy loopback dengan validasi/pinning IP publik, port 80/443, native HLS, dan protocol allowlist. Ini bukan OS-level firewall/network namespace; tidak membuktikan semua kemungkinan direct-socket code path mustahil, dan belum diuji pada Android nyata.
- AUD-138: perbaiki pelaporan sukses setelah media disalin ke project (opts.project menggantikan project_name yang tidak didefinisikan); regresi memeriksa file tujuan dan JSON sukses.
## Tata kelola branch dan build

main adalah satu-satunya baseline produk. Jangan merge branch lama secara wholesale dan jangan hapus branch hanya karena PR sudah ditutup. Periksa patch unik, bukti tes, serta ketergantungan workflow terlebih dahulu; lihat peta lengkap di docs/BRANCH-GUIDE.md.

APK bukan metrik kesiapan dan bukan prioritas selama blocker Fase 0 masih terbuka. Debug APK hanya boleh dipakai sebagai input workflow QA perangkat yang diotorisasi; jangan membuat release APK untuk menyamarkan kegagalan alur produk. Fase 1 tetap belum diotorisasi sampai Fase 0 diterima dan pengguna mengonfirmasi.

Status proyek ditetapkan berdasarkan acceptance gate dan bukti eksekusi, bukan skor numerik.
