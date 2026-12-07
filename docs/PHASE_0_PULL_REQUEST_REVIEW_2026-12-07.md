# Phase 0 — Review Perubahan Pull Request
Tanggal pemeriksaan: 2026-12-07
Repository: `vinzhy80/Ghjs`
Status: audit lanjutan, belum ada merge atau perubahan production

## Ringkasan

PR #1 (head `codex/security-hardening`, base `codex/stabilization-audit`) dan PR #2 (head commit `359462d329720ab262c7825b908d7168f27c2657`, base `main`) belum layak digabung langsung. Keduanya draft dan GitHub melaporkan `mergeable=false` pada pemeriksaan sebelumnya. Perbandingan commit menunjukkan branch `codex/stabilization-audit` diverged dari `main` (287 commit ahead, 91 behind); head PR #2 juga diverged dari `main` (120 ahead, 91 behind). PR #1 menggunakan base branch audit yang sendiri telah menyimpang jauh dari main.

## Temuan PR #1 — security/reliability hardening

Perubahan yang bernilai:
- Memperkenalkan validasi path ZIP dan pemeriksaan target symlink untuk bootstrap Android.
- Menghapus opsi APT yang mengizinkan repository tidak aman serta menghindari downgrade HTTP.
- Menambahkan checksum bootstrap/yt-dlp, retry unduhan, tes Android dan perbaikan QA audio.
- Menghapus beberapa fallback path lama dan menambahkan dokumentasi.

Risiko yang masih harus ditutup:
1. `BootstrapInstaller.install()` menangkap exception saat membuat setiap symlink, hanya menulis log, lalu tetap melanjutkan rename staging menjadi prefix dan menyatakan bootstrap berhasil. Symlink wajib yang gagal dibuat dapat menghasilkan instalasi parsial yang salah dilaporkan sukses. Kriteria wajib: symlink kritis harus menggagalkan instalasi; hanya symlink opsional yang boleh dilewati dengan daftar hasil eksplisit.
2. Validasi ZIP dan symlink perlu diuji terhadap arsip adversarial lengkap, termasuk duplicate entries, nested symlink, absolute target, link collision, serta symlink chain. Unit test path traversal saja belum membuktikan seluruh installer aman.
3. Klaim README/CI tidak menggantikan tes instalasi, login provider, TTS, render, restart dan lifecycle pada perangkat Android.

## Temuan PR #2 — alur UI, provider dan engine

Perubahan yang bernilai:
- Menambah alur Project Board dan media, endpoint/engine pendukung, serta tes regresi.
- Mengurangi fallback otomatis ke provider yang tidak diklasifikasikan sebagai jalur gratis berulang.
- Menambahkan validasi konfigurasi provider dan kebijakan pemilihan model gratis.

Temuan keamanan yang memblokir:
1. Di `engine/llm_hub.py`, `_tool_workspace_dir(workspace)` menggabungkan nama workspace langsung ke direktori dasar tanpa membatasi hasil canonical path.
2. Di handler `workspace_read_write_artifact`, nilai `path` hanya di-`lstrip("/")`, lalu digabung dengan direktori workspace menggunakan `os.path.join`. Segmen `../` tetap dapat keluar dari workspace. Ini membuka potensi pembacaan/penulisan file di luar workspace melalui tool agent. Harus diperbaiki dengan validasi workspace ID dan path relatif, canonical containment check, penolakan symlink, serta operasi file atomik/aman. Tambahkan tes traversal untuk read dan write, termasuk path absolut, separator alternatif, symlink dan race case.
3. `provider_models()` menambahkan model `openrouter/free` dengan capability `multimodal=True` dan `tools=True` secara statis. Router dinamis dapat memilih model berbeda; capability tersebut belum dibuktikan untuk model yang benar-benar dipilih. Jangan mengiklankan/merutekan kemampuan multimodal atau tool hanya berdasarkan label router. Wajib verifikasi capability aktual atau fail closed.
4. Allowlist model gratis perlu diverifikasi terhadap daftar model dan kebijakan provider terkini. Kode yang menyatakan suatu model gratis bukan jaminan provider mempertahankan free tier, kuota, ketersediaan, atau akses akun. UI harus menyatakan batas dan status yang belum diketahui secara jujur.

## Keputusan integrasi

- Jangan merge PR #1 atau #2 secara langsung.
- Jangan retarget PR #1 ke `main` tanpa rekonsiliasi riwayat dan audit diff penuh.
- Porting perubahan dilakukan satu per satu ke branch berbasis `main`, setelah tes dan review keamanan tiap perubahan.
- Urutan prioritas audit: sandbox workspace agent (PR #2), bootstrap symlink/instalasi atomik (PR #1), kebijakan capability model Auto, kemudian pengujian UI/API/engine dan lifecycle.
- APK tetap ditunda. Keberhasilan workflow build bukan kriteria kesiapan produk.

## Batas verifikasi

Pemeriksaan ini berbasis source/diff GitHub. Belum dilakukan eksekusi lokal seluruh test suite, instalasi bersih pada perangkat Android, login provider, percobaan prompt end-to-end, render video nyata, restart saat job berjalan, atau pemulihan setelah proses mati. Fase 0 tetap IN PROGRESS.
