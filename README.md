# Content Studio

Content Studio adalah aplikasi/studio pembuatan konten. Repository ini menggunakan `main` sebagai baseline utama. Jangan menganggap branch eksperimen atau audit sebagai versi siap pakai.

## Navigasi branch — checkpoint 2026-12-08

| Branch | Fungsi | Status |
|---|---|---|
| `main` | Baseline produk tunggal | Source of truth. Perubahan produksi wajib melewati review dan CI. |
| `docs/content-studio-roadmap` | Roadmap resmi 8 fase | Dokumentasi roadmap; Phase 0 masih IN PROGRESS / NOT ACCEPTED. |
| `phase-0/audit-progress` | Arsip laporan audit dan temuan source-level | Dokumentasi historis; bukan branch implementasi dan bukan otorisasi Phase 1. |
| `phase-1/security-data-integrity` | Snapshot lama perubahan keamanan/integritas | Karantina. Tidak boleh di-merge atau dianggap sebagai awal Phase 1. |
| Semua branch `phase-0/*`, `audit/*`, dan `codex/*` lain | Candidate remediasi, eksperimen, atau snapshot lama | PR terkait telah ditutup/superseded atau dikarantina. Jangan lanjutkan atau merge branch ini; gunakan `main` sebagai satu-satunya baseline. |

## Konsolidasi PR dan branch lama

- PR #30–#37 telah merged ke `main`; fix media descriptor, reliability, chat/bootstrap, device QA lane, renderer/media security, provider transport/config, free-tier/provider selection, dan bootstrap symlink confinement sudah berada di baseline.
- PR lama yang superseded ditutup. PR #1 dan #2 ditutup sebagai karantina tanpa bulk merge karena riwayatnya divergen dan menyimpan perubahan unik yang belum direview. PR #11 ditutup karena device QA lane telah dipindahkan ke PR #33.
- Tidak ada PR terbuka pada checkpoint ini.
- Branch refs lama masih terlihat di GitHub. Perbandingan dengan `main` menunjukkan branch lama umumnya divergen (bukan fast-forward); beberapa memiliki puluhan hingga ratusan commit unik. Branch refs tersebut tidak dihapus karena konektor GitHub yang tersedia tidak menyediakan operasi delete-branch. Jangan menghapusnya secara paksa atau merge wholesale. Penghapusan final harus dilakukan setelah owner memverifikasi branch archive/retention dan melalui GitHub UI/API yang berwenang.
- Tidak ada branch perbaikan baru yang perlu dibuat untuk pekerjaan yang sudah tercakup. Perubahan lanjutan harus berupa fix kecil berbasis kegagalan yang benar-benar direproduksi, langsung dari `main`, dan tidak membuat stack PR paralel.

## Aturan kerja branch

1. `main` adalah satu-satunya baseline source.
2. Jangan membuka PR/branch baru untuk mengulang perbaikan yang sudah merged.
3. Sebelum perubahan baru, cek apakah finding sudah ditangani di `main`; bila ya, jangan buat ulang.
4. Branch historis yang divergen tidak boleh di-merge wholesale.
5. Hapus branch hanya setelah seluruh commit unik, bukti audit, PR, dan automation reference direkonsiliasi.
6. Phase 1 belum dimulai dan belum diotorisasi. APK release tetap bukan ukuran kesiapan produk.

## Status kesiapan

Build APK bukan ukuran kesiapan produk. Prioritasnya adalah menyelesaikan audit, memperbaiki alur inti, membuktikan integrasi UI → Bridge/API → engine → output → persistence, dan menjalankan tes regresi/E2E yang relevan. Jangan menyatakan siap digunakan jika masih ada blocker kritis atau alur inti yang belum diverifikasi.

Lihat [ROADMAP.md](https://github.com/vinzhy80/Ghjs/blob/docs/content-studio-roadmap/ROADMAP.md) dan [laporan progres audit Fase 0](https://github.com/vinzhy80/Ghjs/blob/phase-0/audit-progress/docs/audit/PHASE-0-AUDIT-PROGRESS-2026-12-07.md).
