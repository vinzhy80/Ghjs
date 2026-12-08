# Content Studio

Content Studio adalah aplikasi/studio pembuatan konten. Repository ini menggunakan `main` sebagai baseline utama. Jangan menganggap branch eksperimen atau audit sebagai versi siap pakai.

## Navigasi branch

Peta lengkap branch aktif, branch PR, branch audit lama, status divergensi, dan aturan pembersihan tersedia di [docs/BRANCH-GUIDE.md](docs/BRANCH-GUIDE.md).

Ringkasan:
- `main`: baseline produk.
- PR #11–#15: kandidat Fase 0; semuanya masih draft dan belum boleh dianggap terintegrasi.
- PR #3–#10: kandidat lama yang harus direkonsiliasi atau disupersede; jangan merge wholesale.
- `phase-0/audit-progress` dan branch `audit/*` / `codex/*`: referensi audit historis, bukan basis kerja.
- `phase-1/*`: karantina sampai Fase 0 diterima dan ada otorisasi pengguna.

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
