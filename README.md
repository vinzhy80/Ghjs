# Content Studio

Content Studio adalah aplikasi/studio pembuatan konten. Repository ini menggunakan `main` sebagai baseline utama. Jangan menganggap branch eksperimen atau audit sebagai versi siap pakai.

## Navigasi branch

| Branch | Fungsi | Status / aturan |
|---|---|---|
| `main` | Baseline utama repository | Satu-satunya baseline produk. Perubahan produksi hanya masuk setelah review dan verifikasi. |
| `docs/content-studio-roadmap` | Roadmap resmi 8 fase | Branch dokumentasi terpisah; lihat `ROADMAP.md`. Persentase hanya berubah setelah deliverable terbukti selesai. |
| `phase-0/audit-progress` | Laporan audit Fase 0 dan bukti source review | Aktif untuk dokumentasi audit. Tidak berisi persetujuan memulai Fase 1. |
| `phase-0/remediate-aud-128-quota-fail-closed` | Candidate remediasi AUD-128, PR #9 | Draft; CI run 48006916881 SUCCESS (54 Python tests, Node syntax/auth, Kotlin compile). Belum merge; perlu rekonsiliasi docs-only commits dan review. |
| `phase-1/security-data-integrity` | Kumpulan perubahan keamanan/integritas yang pernah dipersiapkan | Karantina/review saja. Nama branch bukan otorisasi memulai Fase 1; jangan merge langsung. |
| `audit/security-workspace-provider-fixes` | Draft perbaikan workspace/provider, terkait PR #2 | Tetap draft sampai audit, konflik, dan tes diverifikasi. |
| `codex/security-hardening` | Draft hardening keamanan, terkait PR #1 | Tetap draft sampai audit, konflik, dan tes diverifikasi. |
| `codex/stabilization-audit` | Basis kerja/stabilisasi untuk PR #1 | Jangan dipakai sebagai baseline produk; perubahan harus direkonsiliasi dengan `main`. |
| `audit/core-reliability-2026-12` | Snapshot audit reliabilitas dengan riwayat perubahan besar | Ditahan sementara: memiliki banyak commit/perubahan unik dan divergen dari `main`; perlu rekonsiliasi sebelum aman dihapus. |
| `audit/quality-validation` | Snapshot quality gates dan tes tambahan | Ditahan sementara: memiliki commit/perubahan yang belum masuk `main`; perlu deduplikasi dan pemeriksaan dependensi sebelum aman dihapus. |

## Aturan kerja branch

1. Buat branch kerja dari `main` untuk perubahan produk yang telah diotorisasi.
2. Satu branch sebaiknya memuat satu tujuan yang terukur; hindari membuat branch audit/eksperimen baru tanpa kebutuhan.
3. Jangan menghapus branch yang menjadi head PR terbuka, memuat commit unik, atau menyimpan bukti audit yang belum dipindahkan.
4. Sebelum menghapus branch, bandingkan dengan `main`, periksa PR terkait, simpan perubahan unik yang masih diperlukan, dan pastikan tidak ada workflow/automation yang merujuk branch tersebut.
5. Merge hanya setelah review diff, quality gates, dan tes alur terkait lulus. Branch dengan nama `phase-1/*` tidak berarti fase tersebut telah disetujui.
6. Fase 0 harus diselesaikan dan diterima terlebih dahulu. Fase 1 belum dimulai sampai ada konfirmasi pengguna.

## Status kesiapan

Build APK bukan ukuran kesiapan produk. Prioritasnya adalah menyelesaikan audit, memperbaiki alur inti, membuktikan integrasi UI → Bridge/API → engine → output → persistence, dan menjalankan tes regresi/E2E yang relevan. Jangan menyatakan siap digunakan jika masih ada blocker kritis atau alur inti yang belum diverifikasi.

Lihat [ROADMAP.md](https://github.com/vinzhy80/Ghjs/blob/docs/content-studio-roadmap/ROADMAP.md) dan [laporan progres audit Fase 0](https://github.com/vinzhy80/Ghjs/blob/phase-0/audit-progress/docs/audit/PHASE-0-AUDIT-PROGRESS-2026-12-07.md).
