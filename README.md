# Content Studio

Content Studio adalah platform AI untuk pembuatan konten lintas format. Sasaran proyek adalah alur kerja lengkap yang dapat diandalkan—bukan sekadar UI atau APK yang berhasil dibangun.

## Sumber kebenaran proyek

- Baseline produk: branch main.
- Roadmap resmi 8 fase: [ROADMAP.md](https://github.com/vinzhy80/Ghjs/blob/docs/content-studio-roadmap/ROADMAP.md).
- Audit dan bukti Fase 0: [laporan audit](https://github.com/vinzhy80/Ghjs/blob/phase-0/audit-progress/docs/audit/PHASE-0-AUDIT-PROGRESS-2026-12-07.md).
- Peta semua branch dan keputusan retensi/pembersihan: [docs/BRANCH-GUIDE.md](docs/BRANCH-GUIDE.md).
- Aturan kerja lintas sesi: PROJECT_MEMORY.md dan SESSION_HANDOFF.md.

## Status terkini — 9 Desember 2026

- Main HEAD: `5201824f1f1714c4c579b0005ef73ed2c60d72fb` (PR #65 AUD-136 merge).
- PR #65 menutup jalur traversal/alias workspace di Reference DNA, asset router, local/stock workers, dan Master CLI melalui validasi path kanonis.
- Post-merge Engine Tests run `48219303256` pada exact main SHA di atas: **SUCCESS**. Hasil: **244 Python tests**, **78 Node tests**, Android Kotlin compile, JVM tests, dan instrumentation-source compile PASS.
- Branch refs: **76**. Pull request historis: **65** (34 merged, 31 closed-unmerged), 0 open. Tidak ada branch ref yang dihapus.
- Audit deliverable Phase 0: **84/100** (metrik kelengkapan audit, bukan readiness). **Product readiness: 37/100 — NOT READY**. Phase 0 tetap IN PROGRESS / NOT ACCEPTED; Phase 1 belum diotorisasi.
- Residual yt-dlp egress dari PR #64 belum tertutup: URL awal dan Stock Worker sudah di-hardening, tetapi internal extractor/redirect/manifest/segment networking masih perlu dibatasi dan diuji.
- Belum ada bukti physical Android acceptance, FFmpeg/FFprobe runtime perangkat, MediaStore/System Gallery, full user-driven UI→render E2E, atau live zero-cost provider/billing/quota/fallback. Tidak ada APK release build.

## Blocker Fase 0

1. Uji bundled Termux ARM64 dan manifest SYMLINKS.txt pada perangkat Android nyata.
2. Buktikan Linux runtime dan Bridge berjalan di Android serta akses loopback sesuai kebijakan jaringan.
3. Jalankan FFmpeg encode dan FFprobe inspect nyata, lalu simpan exit code, ukuran, codec/stream, dimensi, dan durasi.
4. Jalankan alur penuh UI: project → provider AI → scenes/assets → render → validasi output → Gallery.
5. Verifikasi Gallery/MediaStore, refresh/retry, delete, playback, dan last-known-good state.
6. Force-stop/restart aplikasi dan Bridge; buktikan chat, metadata proyek, render job/output, dan Gallery pulih dengan benar.
7. Buktikan minimal satu provider zero-cost secara live, termasuk respons, harga input/output nol, kuota, dan fallback.

Workflow perangkat ada di .github/workflows/android-device-acceptance.yml. Workflow ini manual dan memerlukan secret FIREBASE_SERVICE_ACCOUNT_JSON serta variable FIREBASE_PROJECT_ID, atau jalur local USB yang terdokumentasi. Tidak ada klaim penerimaan perangkat atau provider live sebelum bukti tersebut tersimpan.

## Tata kelola branch dan build

main adalah satu-satunya baseline produk. Jangan merge branch lama secara wholesale dan jangan hapus branch hanya karena PR sudah ditutup. Periksa patch unik, bukti tes, serta ketergantungan workflow terlebih dahulu; lihat peta lengkap di docs/BRANCH-GUIDE.md.

APK bukan metrik kesiapan dan bukan prioritas selama blocker Fase 0 masih terbuka. Debug APK hanya boleh dipakai sebagai input workflow QA perangkat yang diotorisasi; jangan membuat release APK untuk menyamarkan kegagalan alur produk. Fase 1 tetap belum diotorisasi sampai Fase 0 diterima dan pengguna mengonfirmasi.

Checkpoint readiness 9 Desember 2026: skor kesiapan produk dihitung ulang menjadi 37/100 — NOT READY. Skor audit 84/100 tetap sebagai metrik kelengkapan audit yang terpisah. Audit Sections 103–104 menjelaskan batas tes perangkat, metodologi, kredit per area, dan hard gate yang belum lulus.
