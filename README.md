# Content Studio

Content Studio adalah platform AI untuk pembuatan konten lintas format. Sasaran proyek adalah alur kerja lengkap yang dapat diandalkan—bukan sekadar UI atau APK yang berhasil dibangun.

## Sumber kebenaran proyek

- Baseline produk: branch main.
- Roadmap resmi 8 fase: [ROADMAP.md](https://github.com/vinzhy80/Ghjs/blob/docs/content-studio-roadmap/ROADMAP.md).
- Audit dan bukti Fase 0: [laporan audit](https://github.com/vinzhy80/Ghjs/blob/phase-0/audit-progress/docs/audit/PHASE-0-AUDIT-PROGRESS-2026-12-07.md).
- Peta semua branch dan keputusan retensi/pembersihan: [docs/BRANCH-GUIDE.md](docs/BRANCH-GUIDE.md).
- Aturan kerja lintas sesi: PROJECT_MEMORY.md dan SESSION_HANDOFF.md.

## Status terkini — 9 Desember 2026 (setelah PR #66)

- Main source baseline: `6cffdacba4b0f28a115d05d66f4be85cde7f98d8`.
- PR #62: Gallery refresh/error/retry state disatukan; CI exact-head dan post-merge lulus.
- PR #63: Auto Router fail-closed bila quota evidence hilang; CI exact-head dan post-merge lulus.
- PR #64: URL guard awal yt-dlp + Stock Worker pinned/bounded/atomic download; CI exact-head dan post-merge lulus.
- PR #65: hardening path/media persistence terintegrasi sebelum PR #66.
- PR #66: supported yt-dlp HTTP(S) requests dipaksa melalui local public egress proxy; HTTP port 80, HTTPS CONNECT 443, public IP pinning, HLS native dan protocol allowlist. Merge `6cffdacba4b0f28a115d05d66f4be85cde7f98d8`.
- PR #66 push `48220729663`, PR `48220737224`, post-merge `48221065806`: **SUCCESS 2/2**. Python **253 tests passed**; Android Kotlin/JVM/instrumentation-source compile **PASS**. Tidak ada APK packaging.
- Repository: 76 branch refs; 66 historical PR (35 merged, 31 closed-unmerged), 0 open PR. Belum ada branch refs yang dihapus.
- **Product readiness: 37/100 — NOT READY.** Audit-deliverable completeness historis 84/100 adalah metrik terpisah.
- Fase 0 tetap **IN PROGRESS / NOT ACCEPTED**; Fase 1 belum diotorisasi. Release APK tidak diprioritaskan.

## Blocker Fase 0

1. Uji bundled Termux ARM64 dan manifest SYMLINKS.txt pada perangkat Android nyata.
2. Buktikan Linux runtime dan Bridge berjalan di Android serta akses loopback sesuai kebijakan jaringan.
3. Jalankan FFmpeg encode dan FFprobe inspect nyata, lalu simpan exit code, ukuran, codec/stream, dimensi, dan durasi.
4. Jalankan alur penuh UI: project → provider AI → scenes/assets → render → validasi output → Gallery.
5. Verifikasi Gallery/MediaStore, refresh/retry, delete, playback, dan last-known-good state.
6. Force-stop/restart aplikasi dan Bridge; buktikan chat, metadata proyek, render job/output, dan Gallery pulih dengan benar.
7. Buktikan minimal satu provider zero-cost secara live, termasuk respons, harga input/output nol, kuota, dan fallback.

Workflow perangkat ada di .github/workflows/android-device-acceptance.yml. Workflow ini manual dan memerlukan secret FIREBASE_SERVICE_ACCOUNT_JSON serta variable FIREBASE_PROJECT_ID, atau jalur local USB yang terdokumentasi. Tidak ada klaim penerimaan perangkat atau provider live sebelum bukti tersebut tersimpan.

- Egress yt-dlp: PR #66 memaksa jalur HTTP(S) downloader yang didukung melalui proxy loopback dengan validasi/pinning IP publik, port 80/443, native HLS, dan protocol allowlist. Ini bukan OS-level firewall/network namespace; tidak membuktikan semua kemungkinan direct-socket code path mustahil, dan belum diuji pada Android nyata.
- AUD-138: perbaiki pelaporan sukses setelah media disalin ke project (opts.project menggantikan project_name yang tidak didefinisikan); regresi memeriksa file tujuan dan JSON sukses.
## Tata kelola branch dan build

main adalah satu-satunya baseline produk. Jangan merge branch lama secara wholesale dan jangan hapus branch hanya karena PR sudah ditutup. Periksa patch unik, bukti tes, serta ketergantungan workflow terlebih dahulu; lihat peta lengkap di docs/BRANCH-GUIDE.md.

APK bukan metrik kesiapan dan bukan prioritas selama blocker Fase 0 masih terbuka. Debug APK hanya boleh dipakai sebagai input workflow QA perangkat yang diotorisasi; jangan membuat release APK untuk menyamarkan kegagalan alur produk. Fase 1 tetap belum diotorisasi sampai Fase 0 diterima dan pengguna mengonfirmasi.

Checkpoint readiness 9 Desember 2026: skor kesiapan produk dihitung ulang menjadi 37/100 — NOT READY. Skor audit 84/100 tetap sebagai metrik kelengkapan audit yang terpisah. Audit Sections 103–104 menjelaskan batas tes perangkat, metodologi, kredit per area, dan hard gate yang belum lulus.
