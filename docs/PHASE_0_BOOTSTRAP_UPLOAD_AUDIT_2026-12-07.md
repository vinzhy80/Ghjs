# Fase 0 — Audit Bootstrap Installer dan Upload Lampiran

Tanggal: 2026-12-07  
Repository: `vinzhy80/Ghjs`  
Baseline: `main@a3c24864851aad70155d4c580ac560daf840bb52`  
Metode: inspeksi statis implementasi Kotlin dan Node bridge.

## 1. Temuan bootstrap installer

### F0-SEC-11 — P1: Ekstraksi ZIP belum memvalidasi canonical path

Lokasi: `BootstrapInstaller.kt`, loop `ZipInputStream`.

Setiap entry non-`SYMLINKS.txt` dibuat sebagai `File(stagingPath, entry.name)`; tidak ada normalisasi canonical path dan pemeriksaan bahwa target tetap berada di bawah staging directory. Nama entry ZIP yang mengandung traversal dapat menulis keluar dari staging directory.

Perbaikan: normalisasi entry, tolak absolute path, drive prefix, backslash traversal, segmen `..`, NUL, duplikasi/collision, dan verifikasi canonical containment sebelum membuat file/direktori. Jangan mengikuti symlink yang sudah ada ketika mengekstrak. Tambahkan fixture ZIP adversarial.

### F0-SEC-12 — P1: Kegagalan symlink sistem ditelan dan instalasi tetap dilanjutkan

Lokasi: loop pembuatan symlink pada `BootstrapInstaller.install()`.

Setiap exception `Os.symlink()` hanya dicatat sebagai warning. Installer tetap menghapus prefix lama, mempromosikan staging ke prefix, menjalankan konfigurasi apt/dpkg, lalu mencatat bootstrap berhasil. Tidak ada verifikasi bahwa symlink wajib telah terbentuk.

Dampak: instalasi dapat terlihat berhasil tetapi runtime tidak lengkap dan gagal pada perintah yang bergantung pada symlink tersebut. Jika prefix lama telah dihapus sebelum kegagalan diketahui, pemulihan juga lebih sulit.

Perbaikan: klasifikasikan symlink wajib/opsional; gagalkan instalasi bila symlink wajib gagal; validasi target dan link hasil setelah pembuatan; pertahankan prefix lama sampai staging lolos semua pemeriksaan; rollback staging/prefix secara atomik.

### F0-SEC-13 — P1/P2: Konfigurasi apt mengizinkan repository tidak aman dan menurunkan HTTPS ke HTTP

Lokasi: `BootstrapInstaller.fixTermuxPaths()`.

Konfigurasi menulis `Acquire::AllowInsecureRepositories "true"` dan mengganti URL sumber `https://` menjadi `http://`. Ini melemahkan integritas transport paket dan menerima repository tanpa autentikasi metadata yang memadai.

Perbaikan: pertahankan HTTPS, tolak repository tidak aman, gunakan verifikasi signature apt, dan pastikan konfigurasi mirror kompatibel dengan sumber resmi Termux. Jika ada mirror yang hanya menyediakan HTTP, jangan diam-diam downgrade; tampilkan kegagalan yang jelas.

## 2. Temuan upload lampiran

### F0-UPLOAD-04 — P2: Client membaca seluruh file ke RAM sebelum memeriksa batas 25 MiB

Lokasi: `LinuxRuntimeManager.uploadHubAttachment()`.

Client memanggil `openInputStream(uri)?.use { it.readBytes() }`, lalu memeriksa apakah ukuran byte melebihi 25 MiB. Jadi pembatasan terjadi setelah seluruh isi file dimuat ke heap. Pada perangkat dengan RAM terbatas, file besar dapat menyebabkan tekanan memori/OOM sebelum ditolak.

Perbaikan: baca ukuran metadata jika tersedia, tetapi jangan mengandalkannya; gunakan streaming dengan penghitung byte dan hentikan segera setelah batas terlampaui. Terapkan batas konsisten di client dan bridge, gunakan buffer kecil, dan bersihkan partial file ketika gagal.

### F0-UPLOAD-05 — P2: Validasi lampiran hanya berdasarkan ekstensi, bukan signature konten

Lokasi: route `POST /api/upload-attachment` di `studio-bridge.js`.

Bridge mengizinkan ekstensi gambar/video tertentu, lalu menyimpan bytes tanpa memeriksa magic bytes/container signature atau MIME aktual. File bukan gambar/video dengan ekstensi yang diizinkan dapat masuk sebagai attachment dan diklasifikasikan berdasarkan ekstensi.

Perbaikan: deteksi tipe konten berdasarkan signature yang didukung, validasi konsistensi ekstensi/MIME, tolak file yang tidak dikenal atau tidak valid, dan jangan menganggap signature sebagai pengganti parser/probe media untuk format kompleks. Untuk video, gunakan probe terisolasi sebelum dipakai dalam pipeline.

## 3. Test yang diperlukan

| Komponen | Kasus uji wajib |
|---|---|
| ZIP bootstrap | `../`, absolute path, backslash, duplicate entry, file/directory collision, nested traversal |
| Symlink bootstrap | target absolute/relative, target keluar prefix, symlink chain, link wajib gagal, rollback prefix |
| APT | sumber HTTPS tetap HTTPS, signature invalid ditolak, insecure repository ditolak |
| Upload Android | ukuran tepat batas, lebih 1 byte, ukuran metadata unknown, stream putus, file besar tanpa alokasi penuh |
| Upload bridge | ekstensi palsu, MIME tidak cocok, signature invalid, file kosong, file terpotong, format yang benar |

## 4. Batas bukti

Semua temuan adalah hasil inspeksi statis pada source `main`. Belum dilakukan ZIP exploit fixture, instrumented test, pengujian OOM, atau uji instalasi pada perangkat. Tidak ada kode produksi yang diubah.
