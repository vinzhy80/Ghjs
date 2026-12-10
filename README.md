# Content Studio

Content Studio adalah platform AI untuk pembuatan konten lintas format. Sasaran proyek adalah alur kerja lengkap yang dapat diandalkan—bukan sekadar UI atau APK yang berhasil dibangun.

## Sumber kebenaran proyek

- Baseline produk: branch main.
- Roadmap resmi 8 fase: [ROADMAP.md](https://github.com/vinzhy80/Ghjs/blob/docs/content-studio-roadmap/ROADMAP.md).
- Audit dan bukti Fase 0: [laporan audit](https://github.com/vinzhy80/Ghjs/blob/phase-0/audit-progress/docs/audit/PHASE-0-AUDIT-PROGRESS-2026-12-07.md).
- Peta semua branch dan keputusan retensi/pembersihan: [docs/BRANCH-GUIDE.md](docs/BRANCH-GUIDE.md).
- Aturan kerja lintas sesi: PROJECT_MEMORY.md dan SESSION_HANDOFF.md.

## Status terkini — 10 Desember 2026 (PR #82 source CI hijau; acceptance fisik tertahan kuota)

- Latest product-source merge di `main`: PR #80, `817cedf6f639f2dc43595d7e958c54191a9584d6`. PR #82 adalah satu-satunya PR perbaikan Android bootstrap/Gallery yang masih terbuka; PR #81 ditutup sebagai superseded dan seluruh patch/test uniknya dibawa ke PR #82. PR #82 belum masuk `main`.
- PR #67: media download memakai shared workspace name validator; backslash alias ditolak konsisten dengan AUD-136. Exact push/PR dan post-merge CI 48222656348 SUCCESS 2/2.
- PR #68 (AUD-140): explicit --project dengan workspace hilang/dihapus sekarang fail-closed sebelum download atau sebelum copy; tidak mengeluarkan status ok/projectFile null. Exact push/PR 48223048775 / 48223105905 dan post-merge 48223405187 SUCCESS 2/2.
- PR #69 (AUD-141): legacy router tidak lagi melempar NameError saat seluruh provider cooldown/gagal; router menghitung ulang deadline dari state terbaru dan memberi retry/error yang eksplisit. Exact-head push/PR runs 48244746283 / 48244752494 SUCCESS; post-merge run 48245109402 SUCCESS 2/2.
- PR #70 (AUD-142): legacy router sekarang fail-closed ketika ledger cooldown existing rusak/tidak valid atau gagal ditulis; state good terakhir dipertahankan dan request dibatalkan jika pacing/cooldown tidak dapat disimpan. Exact-head push/PR runs 48245664568 / 48245697255 SUCCESS; post-merge 48246046019 SUCCESS 2/2.
- PR #71 (AUD-143): pacing provider legacy dan perubahan cooldown kini diserialisasi dengan lock lintas thread/proses; slot pacing direservasi sebelum worker menunggu. Exact-head push/PR runs 48246921058 / 48247037533 SUCCESS; post-merge 48247365047 SUCCESS 2/2.
- PR #72 (AUD-144): crash handler tidak lagi menunggu main looper yang mungkin sedang crash; CrashActivity berjalan di proses :crash, sementara handler/settings hanya dipasang di proses utama. Exact-head push/PR 48248136949 / 48248182995 SUCCESS; post-merge 48248616653 SUCCESS 2/2.
- PR #73 (AUD-145): atomic Bridge asset publication dan fail-closed startup. Exact-head dan post-merge CI SUCCESS.
- PR #74: setup retry tidak lagi mengganggu proses Bridge yang sedang aktif. Exact-head CI run 48251106101 SUCCESS.
- PR #75: Gallery mendukung buka/putar media, penghapusan terkonfirmasi, ekspor MP4 ke Android MediaStore, dan acceptance untuk ARM64, workspace creation, FFmpeg/FFprobe, MediaStore, restart, serta Gallery deletion. Exact-head push/PR CI runs 48252560385 / 48252573781 SUCCESS; post-merge main run 48252921241 SUCCESS.
- PR #76: acceptance live OpenRouter memeriksa harga katalog, respons, biaya aktual, kuota, dan kandidat fallback. Post-merge CI run 48252096539 SUCCESS.
- PR #77: validasi bootstrap lengkap; shell/APT/DPKG, apt.conf, dpkg state, dan symlink wajib harus sehat. Post-merge CI run 48252275866 SUCCESS.
- PR #78: generation ID audit OpenRouter memakai header X-Generation-Id yang otoritatif. Exact-head push/PR CI runs 48252799124 / 48252812741 SUCCESS; post-merge main run 48253150073 SUCCESS.
- PR #75 exact-head CI: Python suite, Node suite, Android Kotlin compile, JVM unit tests, dan instrumentation-source compile PASS. No release APK packaged.
- PR #82 (konsolidasi AUD-146 + bootstrap/Gallery): konfigurasi APT HTTPS dengan CA bundle private prefix dan peer/hostname verification; dukungan path aman `./` pada Termux `SYMLINKS.txt`; relokasi symlink absolut dari prefix Termux lama setelah ekstraksi paket Node/Python/PIP serta FFmpeg; fail-closed jika ekstraksi/relokasi gagal; parser Gallery menerima `general` array dari Bridge saat ini dan object legacy. Menambah tes regresi untuk symlink dan kontrak Gallery.
- Phase 0 IN PROGRESS / NOT ACCEPTED; product belum siap digunakan. Phase 1 belum diotorisasi.
- Android Test Lab run `48313945785`, attempt 3, berhasil membangun debug/test APK, autentikasi, upload ke bucket, dan mengalokasikan perangkat `akita-35`. Hasil JUnit: 1 test lolos, 3 gagal pada akar masalah yang sama di bootstrap (`./etc/apt/trusted.gpg.d/thunder-coding.gpg`). FFmpeg/render/Gallery/MediaStore/restart belum dieksekusi karena runtime berhenti saat bootstrap.
- Live provider acceptance run `48310129918` berhasil dengan OpenRouter model `liquid/lfm-3-1.7b:free`, respons aktual `usage.cost=0`, output non-kosong, 128 token, dan kuota free tidak berubah. Ini membuktikan smoke test provider live, bukan alur AI→aset→render end-to-end dari UI.
- Source commit PR #82 `688915b21b03b999c40869d12cca189e50008b26`: Engine Tests runs `48397177261` dan `48397187997` SUCCESS; Python 276/276, Node/authentication contract 78/78, Android production Kotlin compile, JVM unit tests, dan instrumentation-source compile semuanya lulus.
- Retest fisik runs `48394353849` dan `48395932272` berhasil membangun debug/test APK serta melewati Firebase authentication/setup, tetapi Test Lab menolak matrix dengan `TEST_QUOTA_EXCEEDED` sebelum perangkat dialokasikan. Jadi belum ada penerimaan fisik pasca perbaikan Gallery atau relokasi symlink PIP.

## Blocker Fase 0

1. Ulangi acceptance pada perangkat fisik saat kuota Firebase Test Lab tersedia; konfirmasi bootstrap ARM64, manifest symlink, dan PIP vendored CA/OpenSSL setelah perbaikan PR #82.
2. Buktikan Linux runtime dan Bridge berjalan pada Android serta akses loopback sesuai kebijakan jaringan.
3. Jalankan FFmpeg encode dan FFprobe inspect nyata, lalu simpan exit code, ukuran, codec/stream, dimensi, dan durasi.
4. Jalankan ulang alur penuh UI setelah Gallery parser fix: project → provider AI → scenes/assets → render → validasi output → Gallery.
5. Verifikasi Gallery/MediaStore, refresh/retry, delete, playback, dan last-known-good state.
6. Force-stop/restart aplikasi dan Bridge; buktikan chat, metadata proyek, render job/output, dan Gallery pulih dengan benar.
7. Integrasikan provider gratis yang sudah lolos smoke test ke alur UI produksi; buktikan respons, biaya aktual nol, kuota, dan fallback di alur tersebut.

Workflow perangkat ada di .github/workflows/android-device-acceptance.yml. Workflow ini manual dan memerlukan secret FIREBASE_SERVICE_ACCOUNT_JSON serta variable FIREBASE_PROJECT_ID, atau jalur local USB yang terdokumentasi. Tidak ada klaim penerimaan perangkat atau provider live sebelum bukti tersebut tersimpan.

- Egress yt-dlp: PR #66 memaksa jalur HTTP(S) downloader yang didukung melalui proxy loopback dengan validasi/pinning IP publik, port 80/443, native HLS, dan protocol allowlist. Ini bukan OS-level firewall/network namespace; tidak membuktikan semua kemungkinan direct-socket code path mustahil, dan belum diuji pada Android nyata.
- AUD-138: perbaiki pelaporan sukses setelah media disalin ke project (opts.project menggantikan project_name yang tidak didefinisikan); regresi memeriksa file tujuan dan JSON sukses.
## Tata kelola branch dan build

main adalah satu-satunya baseline produk. Jangan merge branch lama secara wholesale dan jangan hapus branch hanya karena PR sudah ditutup. Periksa patch unik, bukti tes, serta ketergantungan workflow terlebih dahulu; lihat peta lengkap di docs/BRANCH-GUIDE.md.

APK bukan metrik kesiapan dan bukan prioritas selama blocker Fase 0 masih terbuka. Debug APK hanya boleh dipakai sebagai input workflow QA perangkat yang diotorisasi; jangan membuat release APK untuk menyamarkan kegagalan alur produk. Fase 1 tetap belum diotorisasi sampai Fase 0 diterima dan pengguna mengonfirmasi.

Status proyek ditetapkan berdasarkan acceptance gate dan bukti eksekusi, bukan skor numerik.
