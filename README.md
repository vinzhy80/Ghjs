# ContentStudio

ContentStudio adalah aplikasi Android native untuk merencanakan dan memproduksi konten dalam beberapa format. Aplikasi menggabungkan antarmuka Kotlin/Jetpack Compose, runtime Linux privat berbasis Termux bootstrap, dan mesin produksi Python.

## Kemampuan inti

- Workspace dan proyek konten.
- Penyusunan naskah dan pemecahan naskah menjadi adegan.
- Prompt dan spesifikasi visual per adegan.
- Reference DNA untuk format short/long, rasio, kontinuitas, dan gaya visual.
- Pencarian, pengunduhan, alokasi, serta pemeriksaan kualitas aset.
- Voiceover melalui Edge TTS, mastering audio, dan BGM.
- Render video dengan FFmpeg/FFprobe dan pembuatan publish kit.
- Memori proyek, Channel DNA, Living Templates, dan riwayat topik.

Format yang didukung oleh kontrak produksi: short dan long-form; rasio 16:9, 9:16, 1:1, dan 4:5. Keberhasilan hasil akhir tetap bergantung pada ketersediaan aset, provider, ruang penyimpanan, dan kemampuan perangkat.

## Arsitektur ringkas

- **Android:** Kotlin, Jetpack Compose, service foreground, dan penyimpanan privat aplikasi.
- **Runtime:** Termux bootstrap ARM64 diekstrak ke direktori privat aplikasi.
- **Engine:** kode Python di `engine/` disalin dan dikemas menjadi `studio-core.zip` saat Gradle menjalankan tugas `syncStudioCore`.
- **Bridge lokal:** komunikasi UI/runtime melalui layanan loopback yang dilindungi token.
- **Media:** FFmpeg/FFprobe dan Edge TTS dipasang atau disiapkan di runtime Linux.

Aplikasi saat ini dibangun khusus untuk ABI `arm64-v8a`. Konfigurasi Android saat ini menggunakan `minSdk 24`, `compileSdk 34`, dan `targetSdk 28`. Target SDK tersebut dipertahankan untuk kompatibilitas runtime embedded; perubahan ke target SDK yang lebih baru perlu melalui audit foreground service, penyimpanan, dan kompatibilitas runtime terlebih dahulu.

## Provider AI dan biaya

Provider yang terintegrasi mencakup Antigravity CLI, Gemini, Groq, Cerebras, OpenRouter, dan endpoint OpenAI-compatible khusus.

- **Auto** hanya memilih model OpenRouter berakhiran `:free` yang telah diverifikasi memiliki harga input dan output nol pada pemeriksaan provider terakhir.
- Gemini, Groq, Cerebras, Antigravity, dan endpoint khusus tetap tersedia melalui pemilihan manual. Kelayakan free-tier provider tersebut dapat bergantung pada akun, proyek, atau kebijakan provider dan tidak diasumsikan oleh Auto.
- Kuota provider tidak dianggap tak terbatas. Batas yang belum dapat diverifikasi ditampilkan sebagai belum diketahui.
- API key harus dimasukkan melalui pengaturan aplikasi atau environment lokal. Jangan menaruh key asli di source code, commit, issue, atau log.

Tidak ada jaminan kuota gratis permanen dari provider eksternal.

## Build dari source

### Prasyarat build

- JDK 17.
- Android SDK dengan Android Platform 34 dan Build Tools 34.0.0.
- Python 3.
- Node.js 22 untuk menjalankan seluruh tes JavaScript.
- Koneksi internet untuk mengunduh bootstrap dan dependensi build.

Gradle Wrapper menggunakan Gradle 8.7. Skrip bootstrap mem-pin versi Termux dan memverifikasi SHA-256 arsip sebelum dipakai.

### Membuat APK debug ARM64

Jalankan dari root repository:

```bash
bash android/scripts/download-bootstrap.sh aarch64
cd android
./gradlew assembleDebug --no-daemon
```

Hasil APK:

```text
android/app/build/outputs/apk/debug/app-debug.apk
```

Build Gradle akan menjalankan `scripts/sync-studio-core.sh` untuk menyiapkan engine dan skill ke dalam asset APK.

### Menjalankan tes

Dari root repository:

```bash
node --check android/app/src/main/assets/studio-bridge.js
node --test tests/*.test.js
python3 -m compileall -q engine
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

Tes unit Android:

```bash
cd android
./gradlew testDebugUnitTest --no-daemon
```

CI menjalankan pemeriksaan bridge, engine Python, tes regresi, tes unit Android, build APK debug, dan mengunggah artefak build.

## Struktur repository

- `android/` — aplikasi Android, runtime, dan skrip bootstrap.
- `engine/` — engine Python, provider, perencana konten, media, QA, dan renderer.
- `assets/` — aset desain dan font.
- `.agents/skills/` — skill untuk agen.
- `tests/` — tes regresi JavaScript dan Python.

## Catatan keamanan dan distribusi

- Jangan commit `.env`, API key, token OAuth, file konfigurasi privat, atau keystore.
- Arsip bootstrap harus lolos verifikasi checksum dan ekstraksi harus tetap berada di direktori staging aplikasi.
- Repositori belum menetapkan lisensi root untuk keseluruhan proyek. Atribusi komponen pihak ketiga yang telah diidentifikasi dicatat di [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- Build CI saat ini menghasilkan APK debug ARM64. Keberhasilan CI bukan pengganti pengujian instalasi, login provider, rendering, dan lifecycle pada perangkat Android nyata.
