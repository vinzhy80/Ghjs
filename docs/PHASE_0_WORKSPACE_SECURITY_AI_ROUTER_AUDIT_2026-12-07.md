# Fase 0 — Audit Keamanan Tool Workspace dan Kebijakan Router AI

Tanggal: 2026-12-07  
Repository: `vinzhy80/Ghjs`  
Baseline: `main@a3c24864851aad70155d4c580ac560daf840bb52`  
Branch dokumentasi: `docs/content-studio-roadmap`  
Metode: inspeksi source dan test yang ada; bukan eksploitasi runtime.

## 1. Ringkasan

Pemeriksaan lanjutan menemukan dua risiko prioritas tinggi pada tool workspace dan satu kelemahan kebijakan kuota. Kebijakan model gratis memiliki beberapa pengaman yang baik, tetapi deklarasi kapabilitas dan status kuota belum cukup kuat untuk dianggap bukti bahwa setiap request akan gratis, didukung, atau masih memiliki kuota.

Tidak ada kode produksi yang diubah.

## 2. Temuan keamanan tool workspace

### F0-SEC-09 — P1: Path traversal pada tool baca/tulis artefak AI

Lokasi: `engine/llm_hub.py`, fungsi `_tool_workspace_dir()` dan cabang `workspace_read_write_artifact`.

Bukti statis:
- Workspace dibentuk dengan `os.path.join(base, name)` tanpa canonical containment check.
- Nama workspace berasal dari argumen/fallback session dan tidak divalidasi sebagai satu komponen direktori.
- Path artefak hanya menjalani `strip().lstrip("/")`; segmen `../` tetap diterima.
- Target akhir langsung dibentuk dengan `os.path.join(workspace_dir, rel)`.
- Cabang baca membuka target jika ada; cabang tulis membuat parent dan menimpa file target.

Dampak: tool AI yang diberi akses artefak dapat diarahkan membaca/menulis file di luar workspace melalui traversal. Symlink di dalam workspace juga dapat mengarahkan target ke lokasi di luar workspace. Ini merupakan risiko akses file di sisi engine, bukan klaim bahwa endpoint tidak memiliki autentikasi.

Perbaikan yang diperlukan pada fase implementasi:
1. Validasi workspace sebagai ID tunggal dengan allowlist karakter dan tolak separator, titik khusus, serta traversal.
2. Resolusi canonical base/workspace/target dan pastikan target tetap berada di bawah workspace dengan pemeriksaan path-segment yang benar.
3. Tolak symlink pada komponen path yang digunakan; pertimbangkan operasi file descriptor/no-follow untuk mengurangi race.
4. Batasi artefak pada subdirektori dan nama/ekstensi yang memang dibutuhkan.
5. Tulis atomik melalui file sementara di direktori yang sama, lalu replace setelah validasi.
6. Tambahkan test traversal workspace dan artifact, absolute path, nested traversal, symlink file/directory, dan path race.

### F0-SEC-10 — P1: Target workspace dapat diarahkan keluar melalui nama workspace

Lokasi: `_tool_workspace_dir(workspace)`.

Fungsi mengambil nama workspace dari argumen, atau session aktif/default, kemudian mengembalikan `os.path.join(base, name)` tanpa validasi. Jika nama berisi komponen parent, direktori hasil dapat berada di luar root workspaces sebelum path artefak digabungkan.

Temuan ini berhubungan dengan F0-SEC-09, tetapi perlu test terpisah karena sumber traversal dapat berada pada identitas workspace itu sendiri, bukan hanya path artefak.

## 3. Temuan router dan kuota AI

### F0-AI-03 — P1: Router kuota fail-open ketika status kuota tidak tersedia/tidak dikenal

Lokasi: `engine/task_router.py`, fungsi `_quota_ok()` dan `select_best_route()`.

Bukti statis:
- `usage_tracker is None`, bentuk tracker yang tidak dikenali, row provider yang tidak ada, dan exception menghasilkan `True`.
- Jika seluruh kandidat ditolak oleh pengecekan kuota, blok fallback terakhir mengiterasi provider dan menambahkan route tanpa memanggil `_quota_ok()`.
- Dengan demikian, status kuota unknown/error atau semua kandidat yang dinyatakan tidak tersedia dapat tetap menghasilkan route melalui jalur fallback terakhir.

Dampak: router dapat memilih provider ketika kuota belum diketahui atau sudah ditandai exhausted pada tahap kandidat sebelumnya. Provider tetap dapat menolak request dengan 429; namun keputusan router dan status UI tidak konsisten.

Perbaikan yang diperlukan:
1. Definisikan status kuota eksplisit: available, exhausted, unknown, dan unavailable.
2. Untuk mode Auto yang menjanjikan provider gratis, unknown tidak boleh dianggap available; jangan melewati pemeriksaan kuota di jalur fallback terakhir.
3. Bedakan batas baseline perkiraan dari limit live provider. Jangan menampilkan baseline sebagai kuota akun yang dijamin.
4. Bila semua provider unknown/exhausted, tampilkan alasan dan retry yang jelas; jangan diam-diam memilih provider.
5. Uji tracker None, exception, missing provider row, status unknown, exhausted seluruh provider, serta fallback chain.

### F0-AI-04 — P2: Baseline kuota tidak sama dengan kuota aktual akun/model

Lokasi: `engine/usage_tracker.py`, `BASELINE_LIMITS` dan `quota_status()`.

Baseline statis digunakan ketika header/live limit tidak tersedia. Untuk provider/model yang kuotanya bervariasi berdasarkan akun, model, region, atau perubahan tier, angka baseline tidak membuktikan kuota akun. Jika limit bernilai nol, status ditampilkan sebagai dinamis dan tidak dapat menyatakan sisa kuota aktual. Ini perlu dipisahkan secara jelas pada UI dan response API.

### F0-AI-05 — P2: Kapabilitas model pada katalog perlu dibuktikan per model

Lokasi: `engine/provider_config.py`, katalog `openrouter/free`, dan `engine/task_router.py`.

Router menggunakan flag `capabilities.multimodal` dan `capabilities.tools` untuk memutuskan apakah model cocok bagi tugas multimodal atau tool execution. Katalog menambahkan `openrouter/free` dengan multimodal/tools bernilai true secara statis. Sementara OpenRouter Free Router dapat memilih model berbeda; deklarasi agregat ini belum membuktikan model yang benar-benar terpilih mendukung kedua kapabilitas pada request tersebut.

Perbaikan yang diperlukan: capability probe/metadata aktual model terpilih, atau fail-closed untuk tugas yang mensyaratkan kapabilitas yang belum terverifikasi. Tambahkan test bahwa route tidak menyatakan multimodal/tools hanya karena router agregat dipilih.

## 4. Cakupan test yang ditemukan dan celahnya

Test yang ada:
- `tests/test_llm_hub_routing.py`: explicit provider, fallback saat provider tidak terkonfigurasi, model hilang, dan blokir Antigravity.
- `tests/test_provider_free_policy.py`: allowlist model Gemini, varian OpenRouter `:free`, pemeriksaan harga nol, larangan klaim gratis untuk Groq/Cerebras/custom, dan fallback dari provider berbayar.
- `tests/test_usage_tracker_retry_after.py`: parsing Retry-After dan reset lockout.
- `tests/test_android_runtime_security.py`: memastikan proxy lama tidak lagi dikemas/dijalankan.

Celah test yang terkonfirmasi pada file-file tersebut:
- Belum ada test traversal untuk `_tool_workspace_dir` atau `workspace_read_write_artifact`.
- Belum ada test symlink escape untuk tool artefak.
- Belum ada test bahwa quota unknown/exception/missing row harus ditolak secara aman.
- Belum ada test bahwa fallback akhir tetap mematuhi kuota.
- Belum ada test validasi capability aktual pada model yang dipilih oleh OpenRouter Free Router.

Daftar di atas bukan klaim bahwa tidak ada test serupa di seluruh repository; ini hanya cakupan file test yang dibuka dalam audit ini.

## 5. Status bukti

| Area | Status |
|---|---|
| Source tool workspace | Inspeksi statis; risiko logis terlihat langsung |
| Reproduksi path traversal | Belum dilakukan |
| Router kuota | Inspeksi statis; fail-open terlihat langsung |
| Provider free policy tests | Source test dibaca; belum dieksekusi pada sesi audit |
| Capability aktual model | Belum diverifikasi terhadap model hasil router secara runtime |
| Perubahan produksi | Tidak ada |

Fase 0 tetap berjalan. Fase 1 belum dimulai dan perbaikan produksi menunggu persetujuan setelah audit Fase 0 dinyatakan selesai.
