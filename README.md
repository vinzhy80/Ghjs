# Content Studio

Content Studio adalah platform AI untuk pembuatan konten lintas format. Sasaran proyek adalah alur kerja lengkap yang dapat diandalkan—bukan sekadar UI atau APK yang berhasil dibangun.

## Sumber kebenaran proyek

- Baseline produk: branch main.
- Roadmap resmi 8 fase: [ROADMAP.md](https://github.com/vinzhy80/Ghjs/blob/docs/content-studio-roadmap/ROADMAP.md).
- Audit dan bukti Fase 0: [laporan audit](https://github.com/vinzhy80/Ghjs/blob/phase-0/audit-progress/docs/audit/PHASE-0-AUDIT-PROGRESS-2026-12-07.md).
- Peta semua branch dan keputusan retensi/pembersihan: [docs/BRANCH-GUIDE.md](docs/BRANCH-GUIDE.md).
- Aturan kerja lintas sesi: PROJECT_MEMORY.md dan SESSION_HANDOFF.md.

## Status terkini — 9 Desember 2026 (setelah PR #72)

- Latest product-source merge: PR #73, `23d04adda2c199a7bb1a619013b92312bc1fc150`.
- PR #67: media download memakai shared workspace name validator; backslash alias ditolak konsisten dengan AUD-136. Exact push/PR dan post-merge CI 48222656348 SUCCESS 2/2.
- PR #68 (AUD-140): explicit --project dengan workspace hilang/dihapus sekarang fail-closed sebelum download atau sebelum copy; tidak mengeluarkan status ok/projectFile null. Exact push/PR 48223048775 / 48223105905 dan post-merge 48223405187 SUCCESS 2/2.
- PR #69 (AUD-141): legacy router tidak lagi melempar NameError saat seluruh provider cooldown/gagal; router menghitung ulang deadline dari state terbaru dan memberi retry/error yang eksplisit. Exact-head push/PR runs 48244746283 / 48244752494 SUCCESS; post-merge run 48245109402 SUCCESS 2/2.
- PR #70 (AUD-142): legacy router sekarang fail-closed ketika ledger cooldown existing rusak/tidak valid atau gagal ditulis; state good terakhir dipertahankan dan request dibatalkan jika pacing/cooldown tidak dapat disimpan. Exact-head push/PR runs 48245664568 / 48245697255 SUCCESS; post-merge 48246046019 SUCCESS 2/2.
- PR #71 (AUD-143): pacing provider legacy dan perubahan cooldown kini diserialisasi dengan lock lintas thread/proses; slot pacing direservasi sebelum worker menunggu. Exact-head push/PR runs 48246921058 / 48247037533 SUCCESS; post-merge 48247365047 SUCCESS 2/2.
- PR #72 (AUD-144): crash handler tidak lagi menunggu main looper yang mungkin sedang crash; CrashActivity berjalan di proses :crash, sementara handler/settings hanya dipasang di proses utama. Exact-head push/PR 48248136949 / 48248182995 SUCCESS; post-merge 48248616653 SUCCESS 2/2.
- PR #73 (AUD-145): Bridge asset publication kini atomic, mempertahankan last-good asset saat salin gagal, menghentikan startup bila asset wajib gagal, dan menangani kegagalan peluncuran Node sebagai error terstruktur. Exact-head runs 48249852102 / 48249858769 dan post-merge run 48250243890 SUCCESS: Python 265, Node 78, Android Kotlin/JVM/instrumentation-source compile PASS.
- CI post-merge PR #72: **265 Python tests**, **78 Node tests**, Android Kotlin compile, JVM unit tests, dan instrumentation-source compile PASS. No APK packaging.
- Repository: **84 branch refs**, **73 PR historis** (42 merged, 31 closed-unmerged), **0 open**. Branch hasil PR #69–#72 dipertahankan sebagai arsip; tidak ada branch ref yang dihapus.
- Phase 0 IN PROGRESS / NOT ACCEPTED; product belum siap digunakan. Phase 1 belum diotorisasi.
- Physical Android/ARM64 acceptance, FFmpeg/FFprobe, full user-driven render→Gallery/MediaStore/restart, dan provider-live zero-cost/billing/quota/fallback tetap belum diuji. Egress proxy PR #66 adalah application-level, bukan OS-level sandbox.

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

Status proyek ditetapkan berdasarkan acceptance gate dan bukti eksekusi, bukan skor numerik.
