# Fase 0 — Review PR Draft dan Rekonsiliasi Baseline

Tanggal: 2026-12-07  
Repository: `vinzhy80/Ghjs`  
Baseline pembanding: `main@a3c24864851aad70155d4c580ac560daf840bb52`  
Jenis bukti: metadata PR, daftar file berubah, patch seluruh file, commit comparison, dan GitHub Actions. Tidak ada merge atau perubahan kode produksi.

## 1. Ringkasan status PR

| Item | PR #1 | PR #2 |
|---|---|---|
| Judul | Security and reliability hardening for ContentStudio | Audit & perbaikan keamanan, routing gratis, dan guardrail produksi |
| Status | OPEN, DRAFT, UNMERGED | OPEN, DRAFT, UNMERGED |
| Base | `codex/stabilization-audit` | `main` (base SHA lama: `404e4524ffd8dc156fd674bbe48ff3a2fc3c7d0e`) |
| Head | `codex/security-hardening` | `audit/security-workspace-provider-fixes` |
| Perubahan PR | 24 file; +2.544 / -417 | 34 file; +3.481 / -1.244 |
| Mergeability | GitHub melaporkan `mergeable=false` | GitHub melaporkan `mergeable=false` |
| Perbandingan head terhadap main saat audit | 274 ahead / 91 behind; diverged | 120 ahead / 91 behind; diverged |
| CI head | Run 47598625272: sukses | Run 47605368582: sukses |

Kedua PR tidak boleh dianggap sebagai kode yang telah masuk ke `main`. Kedua branch mempunyai perubahan yang tumpang tindih pada `studio-bridge.js`, `BootstrapInstaller.kt`, `engine/llm_hub.py`, dan `engine/media_fetcher.py`. Integrasi langsung tanpa rekonsiliasi akan berisiko menimpa atau menghilangkan perubahan.

## 2. Bukti CI pada head PR

### PR #1 — run 47598625272

Semua langkah yang tercatat sukses:
- JavaScript bridge syntax dan unit tests.
- Python engine syntax dan unit tests.
- Android bootstrap path safety unit tests.
- Download Termux ARM64 bootstrap.
- Build APK debug ARM64 dan upload artifact.

Catatan: keberhasilan build APK hanya membuktikan pipeline build pada commit PR tersebut berhasil. Tidak ada bukti instalasi, cold start, login provider, render, pemulihan proses, atau alur end-to-end pada perangkat. Ini bukan persetujuan untuk memprioritaskan distribusi APK.

### PR #2 — run 47605368582

Dua job sukses:
- Node bridge regression tests.
- Python compile dan regression tests.

Workflow PR #2 yang diperiksa tidak menjalankan tes Android, instalasi perangkat, atau alur end-to-end. Kedua run ini adalah bukti CI pada head PR masing-masing, bukan bukti bahwa perubahan sudah aktif di `main` atau siap digabung.

## 3. Review temuan penting pada PR #1

1. **Bootstrap path traversal diperketat, tetapi symlink belum fail-closed.** Patch menambahkan canonical containment untuk ZIP entry dan validasi target symlink. Namun exception pada pembuatan/validasi symlink masih ditangkap, dicatat sebagai warning, lalu instalasi diteruskan. Ini belum menutup temuan bahwa symlink wajib gagal harus membatalkan instalasi. Tidak terlihat batas jumlah entry, ukuran per-entry, atau total hasil ekstraksi untuk mitigasi ZIP bomb.
2. **QA audio diperketat.** Patch mewajibkan FFprobe untuk audio/video dan memeriksa stream audio. Ini menutup sebagian gap AUD-06; validasi gambar tetap dapat terdegradasi jika Pillow tidak tersedia.
3. **Runtime binary lookup diperbaiki.** Fallback `com.agy` diganti dengan `PREFIX` dan PATH. Ini lebih tepat, tetapi perlu verifikasi runtime Termux pada instalasi baru dan upgrade.
4. **yt-dlp integrity memiliki ketidaksesuaian metadata.** Deskripsi PR menyebut pinned release `2026.12.06`, sedangkan patch `engine/media_fetcher.py` yang diperiksa menetapkan `YTDLP_VERSION = 2026.11.23`. Versi, URL, checksum, dan dokumentasi harus diselaraskan dan diverifikasi terhadap artefak upstream sebelum dipakai.
5. **Pengamanan output dan workspace ditambahkan.** Patch pada `engine/build.py`, `engine/operator.py`, `engine/llm_hub.py`, dan test terkait menambah pemeriksaan path/symlink serta isolasi workspace. Ini kandidat perbaikan yang relevan, tetapi belum dieksekusi ulang dalam audit ini di atas baseline terbaru.
6. **CI PR #1 berhasil.** Hasil CI tidak menghapus gap symlink fail-closed, ZIP expansion limits, image QA mandatory, dan pengujian perangkat.

## 4. Review temuan penting pada PR #2

1. **Cleartext Android dipersempit.** Manifest menonaktifkan cleartext global dan menambahkan network security config untuk loopback. Perlu verifikasi Android nyata bahwa alamat bridge `127.0.0.1:18950` tetap dapat diakses, sementara host eksternal tetap menolak HTTP; belum diuji pada perangkat.
2. **Auto Router lebih ketat terhadap model non-free.** Kandidat harus mempunyai `free=true`, provider Antigravity/Custom tidak menjadi fallback otomatis, dan jalur fallback terakhir yang sebelumnya melewati pemeriksaan kandidat dihapus.
3. **Pemeriksaan kuota masih memiliki celah unknown.** Dalam patch `engine/task_router.py`, exception pada tracker dibuat fail-closed, tetapi bila tracker berupa dictionary dan baris provider tidak ditemukan, fungsi masih kembali `True`. Status kosong juga default ke `ok`. Test baru mencakup kuota exhausted dan exception, tetapi belum mencakup tracker `None`, provider row hilang, atau status unknown. Karena itu klaim fail-closed belum lengkap.
4. **Kapabilitas OpenRouter Free Router masih statis.** Katalog menandai `openrouter/free` sebagai multimodal dan tools tanpa membuktikan model yang dipilih router untuk request aktual mendukung kapabilitas itu. Ini belum menutup AUD-05/AUD-07 capability verification.
5. **Allowlist free-tier perlu validasi eksternal dan freshness.** Daftar model Gemini/Groq dan status OpenRouter pada kode adalah kebijakan statis. CI tidak membuktikan harga, ketersediaan, kuota, atau wilayah akun nyata. Cache model `:free` perlu masa berlaku dan verifikasi ulang.
6. **Provider config lebih aman.** Patch menambahkan private permissions, atomic write, symlink guard, dan menolak JSON konfigurasi korup alih-alih diam-diam mengganti dengan default. Perlu uji storage failure dan migrasi konfigurasi nyata sebelum dinyatakan aman.
7. **Workspace path tests bertambah.** Test baru memeriksa traversal, symlink escape, workspace duplicate, media roots, render dimension, dan recovery job. Namun keberadaan test di PR bukan bukti test dijalankan pada perangkat atau branch utama.
8. **Foreground service lifecycle berubah.** Patch mengubah service menjadi `START_STICKY` dan menjalankan pemulihan melalui thread. Perlu uji Android lifecycle, process recreation, task removal, dan kondisi runtime belum siap agar tidak menimbulkan race atau setup ganda.

## 5. Keputusan audit atas PR

- PR #1 dan PR #2 tetap DRAFT dan UNMERGED; tidak ada merge yang direkomendasikan.
- Keduanya divergen dari baseline `main` dan saling memiliki file kritis yang tumpang tindih.
- PR #1 mempunyai CI lebih luas dan berhasil, termasuk build debug APK; itu tidak menggantikan uji perangkat dan tidak menjadi prioritas produk.
- PR #2 mempunyai Node/Python CI berhasil, tetapi masih memiliki celah pemeriksaan quota unknown dan capability OpenRouter.
- Sebelum perubahan apa pun diintegrasikan, lakukan rekonsiliasi perubahan per file terhadap baseline terbaru, perbaiki gap yang tercatat, jalankan tes gabungan, dan verifikasi runtime.
- Tidak ada kode produksi yang diubah, tidak ada PR yang digabung, dan tidak ada APK yang dibangun oleh sesi audit ini.

## 6. Dampak pada Fase 0

Deliverable review PR draft dan pembandingan baseline kini terdokumentasi. Audit Fase 0 tetap belum lengkap karena:
- belum ada fault injection filesystem/HTTP dan uji perangkat Android;
- belum ada provider AI/free-tier live verification;
- belum ada end-to-end chat, attachment, TTS, media fetch, render, persistensi, dan restart recovery;
- pemetaan granular seluruh aksi UI dan response/error state masih perlu dituntaskan;
- backlog 58 temuan perlu diprioritaskan dan ditinjau terhadap acceptance criteria satu per satu.

Status Fase 0 tetap **IN PROGRESS**. Fase 1 belum dimulai.

## 7. Verifikasi ulang source pada baseline `main@a3c24864851aad70155d4c580ac560daf840bb52`

Tanggal verifikasi ulang: 2026-12-08. Pemeriksaan dilakukan langsung pada file baseline `main`, bukan mengasumsikan perubahan pada PR atau branch audit sudah aktif.

### Temuan terkonfirmasi

| ID | Lokasi | Bukti source | Dampak | Prioritas |
|---|---|---|---|---|
| P0-059 | `android/app/src/main/assets/studio-bridge.js:1232-1238` | `targetDir` dipakai langsung sebagai segmen `path.join(wsPath, sub)`; tidak ada normalisasi, allowlist, atau pemeriksaan containment sebelum `mkdirSync` dan `copyFileSync`. | Request `POST /library/copy-to-workspace` yang dapat mengendalikan `target_dir` berpotensi membuat/menulis direktori di luar workspace melalui path traversal. Exploitability dari UI belum dibuktikan; kontrak bridge menerima nilai tersebut langsung dari body request. | HIGH |
| P0-060 | `android/app/src/main/assets/studio-bridge.js:1348-1350` | Kegagalan `writeFileSync(project.json)` ditangkap dengan `catch (_) {}`; fungsi tetap mengembalikan objek project. Endpoint `POST /workspaces` kemudian mengembalikan `status: ok`. | Workspace dapat dilaporkan berhasil dibuat walaupun metadata proyek gagal disimpan. | HIGH |
| P0-061 | `engine/provider_config.py:894-895` | `apply_settings()` memanggil `save_config(cfg)` tetapi mengabaikan nilai boolean hasil simpan, lalu mengembalikan `sanitized_settings(cfg)`. | API dapat mengembalikan settings seolah tersimpan padahal penulisan konfigurasi gagal; perubahan hilang saat proses/restart berikutnya. | HIGH |
| P0-062 | `engine/studio_cli.py:60-72, 561-579` | `call_bridge()` menelan seluruh exception menjadi `None`. `cmd_render_start()` mengirim `POST /render/{project}`; jika bridge tidak memberi response, fallback lokal mengubah stage menjadi render dan mengembalikan `status: ok`. | Kegagalan komunikasi atau route yang tidak cocok dapat disajikan sebagai render berhasil dimulai, padahal tidak ada job render yang terkonfirmasi. | CRITICAL |
| P0-063 | `engine/studio_cli.py:178-185` | `cmd_project_delete()` menghapus direktori lokal setelah pemanggilan bridge, tanpa mensyaratkan response sukses; hasil akhirnya selalu `status: ok`. | Penghapusan lokal dapat terjadi saat penghapusan bridge gagal; state antar-lapisan dapat tidak konsisten dan data proyek berisiko hilang. | HIGH |

### Catatan batas pembuktian

- P0-059 adalah bukti kurangnya containment pada fungsi sink; belum dilakukan uji runtime dengan payload traversal dan symlink.
- P0-060 dan P0-061 adalah jalur sukses palsu yang tampak langsung dari kontrol alur; fault injection filesystem belum dijalankan.
- P0-062 adalah defect pada CLI lama/terpisah. Belum ada bukti bahwa CLI tersebut dipanggil oleh UI Android; jangan menyimpulkan semua render dari UI utama pasti melewati fungsi ini. Namun fungsi CLI tidak boleh mengklaim render sukses ketika job tidak terkonfirmasi.
- P0-063 memerlukan uji kegagalan bridge untuk mengukur kondisi metadata remote dan direktori lokal setelah operasi delete.
- Tidak ada source code produksi yang diubah dalam pembaruan audit ini. Semua temuan tetap backlog Fase 0 untuk klasifikasi dan rencana perbaikan; implementasi perbaikannya menunggu gerbang fase yang disetujui.

### Hasil pengujian CI terbaru yang diperiksa

Commit `bb66baaa711699bd441550d2e9a5a41695509d64` pada branch `phase-1/security-data-integrity` memiliki workflow `47942436034` dengan kedua job sukses:
- Python syntax and unit tests: SUCCESS.
- Android Kotlin compile (no APK packaging): SUCCESS.

Ini hanya bukti untuk commit dan branch tersebut. Commit tidak berada pada `main`, dan CI tersebut tidak membuktikan lima temuan P0-059 sampai P0-063 telah diperbaiki. Tidak mengubah status fase maupun status PR.


### Cakupan tes pada baseline dan status CI main

Pemeriksaan file tes di `main@a3c24864851aad70155d4c580ac560daf840bb52` menunjukkan:
- `tests/test_bridge_auth.test.js` hanya menguji kontrak autentikasi bridge; tidak ada pengujian pada file ini untuk containment `target_dir`, kegagalan tulis `project.json`, atau operasi copy/delete workspace.
- `tests/test_provider_free_policy.py` menguji kebijakan model gratis dan invalidasi katalog saat API key berubah, tetapi tidak menguji bahwa `apply_settings()` mengembalikan kegagalan ketika `save_config()` gagal.
- `tests/test_generate_worker_policy.py` menguji larangan fallback provider gambar berbayar dan kontrak provider, bukan validitas file image melalui signature/decoder atau hasil render akhir.
- `.github/workflows/engine-tests.yml` menjalankan Python unittest, compileall, Node syntax/auth tests, dan Kotlin compile. Workflow ini tidak menjalankan instrumented Android tests, UI automation, bridge integration tests terhadap seluruh route, fault injection filesystem, atau E2E render/TTS.

CI baseline `main@a3c24864851aad70155d4c580ac560daf840bb52` terakhir yang diperiksa:
- Run `47639290315`: SUCCESS.
- Run sebelumnya `47639248718`, `47639233436`, `47639167845`, dan `47639152465`: FAILURE pada commit sebelum baseline terakhir. Baseline terbaru memperbaiki rangkaian kegagalan tersebut, tetapi cakupan tes tetap terbatas seperti di atas.

Kesimpulan: status CI main hijau untuk quality gates yang ada; bukan bukti kesiapan produk atau penutupan P0-059 sampai P0-063. Perlu tes regresi spesifik untuk lima temuan tersebut sebelum implementasi perbaikannya dapat dinyatakan aman.
