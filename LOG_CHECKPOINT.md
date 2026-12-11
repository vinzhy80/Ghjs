# LOG_CHECKPOINT — Content Studio / Fase 0

Tanggal checkpoint: 11 Desember 2026 (Asia/Jakarta)

## Baseline dan ruang kerja
- Repository: `vinzhy80/Ghjs`
- Branch kerja tunggal: `test/phase0-live-provider-ui-acceptance-20261210`
- PR: #90, masih OPEN / UNMERGED
- Baseline main: `ce067d4e411948d68f4706f663eed83d253958a3`
- Parent sebelum batch ini: `f2e4e86829e3229e602ea48619052d10d105edb1`
- Aturan: jangan membuat branch paralel; jangan build APK rilis sebelum kesiapan produk terbukti.

## Bukti terakhir
- Emulator run `48675273503`, head `3667a648`: JUnit 7/7 lulus pada Android API 35 x86_64; Chat UI local-provider, Master CLI, TTS, render, FFprobe, Gallery, MediaStore dan playback lulus. Ini hanya membuktikan flow pada head dan emulator tersebut.
- Engine head `1600227b`: run `48676942557` SUCCESS; engine Python 313 tests, Node/Bridge 91 tests, Kotlin/JVM/instrumentation compile berhasil.
- Emulator run `48676942465` pada `1600227b` masih instrumenting pada status query terakhir; jangan klaim lulus.
- Docs-head run `48677159497` Engine Tests SUCCESS. Emulator run `48677159475` masih instrumenting pada status query terakhir.
- Emulator run `48676065764`, head `562a0a`, artifact `16470635705`: 5 passed / 2 failed. Selain assertion Chat yang stale, logcat/tombstone menunjukkan Scudo corrupted chunk header dan SIGABRT 134 pada Python 3.14 saat yt-dlp update dan media download. Stack mencakup libcrypto/libssl/`_ssl.cpython-314-x86_64-linux-android.so`.

## Batch patch yang baru dimasukkan pada commit saat ini
- Menghapus referensi `engine.fetch`, `urllib.request`, dan `_safe_urlopen` dari `engine/media_fetcher.py` dan `engine/assets/stock_worker.py`.
- URL awal divalidasi melalui `engine.public_network` yang tidak memuat Python TLS.
- Metadata API dan file media menggunakan `curl` melalui `PublicEgressProxy`; API tidak mengikuti redirect; file media hanya mengikuti HTTP(S), dibatasi ukuran, distaging, fsync, lalu atomic replace.
- Verifikasi official yt-dlp release URL, ukuran, SHA-256 dan executable/version tetap wajib.
- Tes baru: `tests/test_media_fetcher_curl_transport.py`. Tes updater metadata, Wikimedia, stock-worker security dan URL guard diperbarui.
- Status patch: sudah ditulis sebagai source/test blobs; belum memperoleh bukti CI atau emulator pada saat checkpoint ini dibuat.

## Gate berikutnya
1. Pastikan `curl` tersedia di Termux bootstrap aktual; bila tidak, pasang eksplisit melalui bootstrap.
2. Jalankan Engine Tests pada commit batch ini dan perbaiki hanya kegagalan yang terbukti.
3. Jalankan Android emulator: updater yt-dlp, unduhan W3C, stock resolve otomatis, TTS/render/Gallery.
4. Periksa JUnit dan seluruh logcat; Scudo/SIGABRT dianggap belum tertutup sampai tidak muncul di pengujian head baru.
5. Lanjutkan uji hapus output, render ulang, playback, dan restart dalam alur proyek yang sama.
6. Tetap uji external zero-cost provider, ARM64 fisik, dan YouTube di jaringan yang tidak terkena bot challenge.

## Status penerimaan
- Fase 0: IN PROGRESS / NOT ACCEPTED.
- Fase 1: belum diizinkan.
- APK rilis: ditunda sampai seluruh alur produk benar-benar layak.


## Checkpoint addendum — minimum-size atomicity

- Stock-worker now forwards min_bytes=1024 into the shared curl staging transport. The minimum-size check occurs before os.replace, so short media cannot overwrite a previous valid file.
- New regressions verify max_bytes/min_bytes propagation and that a too-short staged download is removed while the previous target is preserved.
- This corrective patch awaits exact-head Engine and emulator verification. See LOG_CHECKPOINT.md for this batch's current gate.


## CI failure diagnosis and repair — 11 December 2026

- Push Engine run 48679822163 for commit 83a6c3fa: Android Kotlin/JVM/instrumentation-source compile SUCCESS; Python suite ran 317 tests with 11 errors.
- Traceback established the source replacement range had accidentally removed existing _search_ytdlp, CLI search, _stock_media_keys_path and search_media along with the intended provider function replacement. This caused stock-key loader and yt-dlp proxy-search errors. Those original non-TLS functions are restored from parent f2e4e868; the new curl-backed Wikimedia/Pexels/Pixabay functions remain.
- Stock worker passed Path(dest) without importing pathlib.Path; delegation now passes the string path to media_fetcher. The min_bytes=1024 check still runs before atomic publication.
- Exact-head retest pending; 11-error run is a FAIL and is not counted as pass.
