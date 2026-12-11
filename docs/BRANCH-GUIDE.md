# Branch Guide — Content Studio

Diperbarui: 10 Desember 2026
Baseline produk: `main@35804bc4236236661de77fddc7106bd82edc3aab`
Fase aktif: Fase 0 — IN PROGRESS / NOT ACCEPTED

## Snapshot terkini

- PR #82 merged sebagai `60deb6f9ede7f873eec10eb5934cebe5a483548e`; post-merge Engine Tests `48438322817` SUCCESS. Integrasi mencakup bootstrap Termux, CA/private-prefix symlink relocation, fail-closed package extraction, dan Gallery response compatibility.
- PR #83 merged sebagai `cf49ce60088f1a51779977d253939fca0102af23`; exact-head runs `48439033387` / `48439390932` dan post-merge run `48439674485` SUCCESS. Perbaikan mencakup durable render state transition dan recovery ketika manifest tidak dapat ditulis.
- PR #84 (AUD-149) merged sebagai `3eb51fc600014ccd663871d01c16d4b82d943f29`; exact-head runs `48441781072` / `48441790946` dan post-merge run `48442216146` SUCCESS. Channel DNA, Living Patterns, serta global/project Memory memakai strict no-follow reads dan atomic persistence.
- PR #85 (AUD-150) merged sebagai `fdf42fd38b2fdc7a0d4de143983613d34c476726`; exact-head PR run `48446744629` dan post-merge Engine Tests `48447135519` SUCCESS. Compose instrumentation menguji Home → Chat UI → ChatController → Bridge → engine melalui loopback OpenAI-compatible SSE; fallback provider dimatikan.
- PR #86 merged sebagai `7ddcc126ecb65c751bbf6c8d7d08733cab521426`; exact-head PR run `48447268158` dan post-merge run `48447928987` SUCCESS. Test menjaga sesi/workspace lama, membuat sesi QA terpisah, dan menghapus hanya sesi QA.
- PR #87 (AUD-151) merged sebagai `654b7eda6fba0c82d6c428f8dc7dc414f53b4ec7`; exact-head PR run `48448948955` dan post-merge run `48449296374` SUCCESS. Instrumentation menguji Edge neural TTS gratis → FFprobe → render FFmpeg dengan visual lokal → audio non-silent → Gallery.
- PR #88 (AUD-152) merged sebagai `7e30be117aa277507a2a000bdf20fdb959d42351`; exact-head push runs `48449912214` / `48449894983` dan post-merge run `48450347383` SUCCESS. Edge TTS dipin ke 7.4.2, versi runtime diverifikasi, dan kegagalan instalasi ditangani fail-closed dengan HTTP 503.
- PR #89 (AUD-153) merged sebagai `35804bc4236236661de77fddc7106bd82edc3aab`; exact-head PR run `48451206333` dan push run `48451147979` SUCCESS. Chat UI test memaksa tiga Master CLI tool calls (project create, script set, split-scenes), memverifikasi tool results dan artefak proyek/script/scenes. Post-merge run `48451567941` SUCCESS; Python/unit, Node/Bridge 91/91, Android production Kotlin compile, JVM tests, instrumentation-source compile lulus.
- PR terbuka terakhir: 0. Branch audit/QA/remediation lama tetap arsip; jangan merge atau hapus massal. Rekonsiliasi patch unik sebelum pruning.
- Seluruh test baru (#85/#87/#89) baru dikompilasi CI; belum dieksekusi pada perangkat. Physical ARM64 acceptance sesudah PR #82 belum berhasil diulang; dua percobaan Test Lab terakhir ditolak sebelum alokasi perangkat dengan `TEST_QUOTA_EXCEEDED`.
- Edge TTS memerlukan internet; tidak memakai API key/provider berbayar, tetapi bukan TTS offline dan bergantung pada layanan pihak ketiga.
- Satu OpenRouter free run `48310129918` membuktikan satu request aktual dengan cost 0 dan kuota tidak berubah; bukan bukti seluruh UI workflow atau semua kondisi fallback/kuota.
- Fase 0 IN PROGRESS / NOT ACCEPTED; Fase 1 belum diotorisasi. APK release/build bukan prioritas sebelum core acceptance lulus. Tidak menggunakan progress/readiness scorecard numerik.


## Snapshot repository (historical; superseded by Snapshot terkini above)

- Branch terdaftar: 78. Pull request historis: 68 (37 merged, 31 closed-unmerged); PR terbuka: 0. Issue terbuka: 0.
- PR #30–#37 sudah terintegrasi ke main; PR historis lainnya sudah ditutup sebagai merged, superseded, atau quarantine.
- main HEAD saat pembaruan 9 Desember 2026: dcfa6c3828fbca1a4cc01dc4238a13082266ac96.
- CI pasca-merge terbaru: run 48223405187 SUCCESS pada exact main SHA dcfa6c3828fbca1a4cc01dc4238a13082266ac96; 255 Python tests, 78 Node tests, Android Kotlin/JVM/instrumentation-source compile.
- Main source dan CI terbaru diverifikasi pada exact merge SHA dcfa6c3828fbca1a4cc01dc4238a13082266ac96; jangan membawa klaim/angka CI historis sebagai hasil terbaru.
- CI tersebut: 244 Python tests dan 78 Node tests lulus; Android Kotlin compile, JVM tests, dan instrumentation-source compile PASS. Tidak ada APK release yang dibuat.
- Angka ahead/behind di bawah adalah hitungan graf commit terhadap main@18a4e8b. Angka ini bukan ukuran perubahan source; squash merge dapat membuat branch yang kodenya sudah terintegrasi tetap tampak ahead/diverged.

## Peta seluruh branch

| Branch | Head | Ahead/behind | Tujuan dan keputusan |
|---|---|---:|---|
| audit/core-reliability-2026-12 | 292a560276 | 256/251 | Audit reliabilitas; arsip divergen, 256/251; pertahankan untuk review delta source dan tes. |
| audit/quality-validation | fdf0722737 | 30/251 | Snapshot quality-gates dan tes; arsip divergen, 30/251; deduplikasi sebelum penghapusan. |
| audit/security-workspace-provider-fixes | 359462d329 | 120/251 | Karantina kandidat lama PR #2; 120/251; jangan merge wholesale. |
| codex/security-hardening | 66adb5453d | 274/251 | Karantina kandidat lama PR #1; 274/251; jangan merge wholesale. |
| codex/stabilization-audit | 3d9e852d67 | 287/251 | Snapshot stabilisasi pra-baseline; 287/251; referensi historis, bukan baseline. |
| docs/content-studio-roadmap | 31d73db997 | 106/175 | Roadmap resmi 8 fase; 106/175; pertahankan sebagai branch dokumen. |
| main | dcfa6c3828fb | 0/0 | Baseline produk tunggal; PR #67 follow-up AUD-136 dan PR #68 AUD-140 terintegrasi; CI run 48223405187 SUCCESS. |
| phase-0/accelerated-closeout-2026-12-08 | de5abed88b | 57/57 | Stack closeout awal PR #15; 57/57; historis, digantikan konsolidasi berikutnya. |
| phase-0/android-device-test-lab | 356fee1bf1 | 17/57 | Lane perangkat awal PR #11; 17/57; ditutup dan disupersede oleh lane PR #33. |
| phase-0/android-provider-selection-safe-20261208 | 7f97b9afa8 | 27/14 | Kandidat provider/UI dan secret-transport PR #36; 27/14; PR merged, branch arsip. |
| phase-0/audit-progress | 1a6ede8c55 | 126/160 | Laporan audit Fase 0; 126/160; pertahankan sebagai bukti sampai closeout diterima. |
| phase-0/bootstrap-symlink-target-confinement-20261208 | d40a50fe19 | 3/7 | Hardening target symlink bootstrap PR #37; 3/7; PR merged, branch arsip. |
| phase-0/consolidated-mainline-20261208 | 882cebadba | 34/25 | Konsolidasi stack reliabilitas PR #31; 34/25; PR merged, branch arsip. |
| phase-0/device-acceptance-mainline-20261208 | 259df51523 | 15/17 | Workflow dan instrumentation acceptance perangkat PR #33; 15/17; PR merged, uji fisik belum berjalan. |
| phase-0/device-acceptance-metadata-20261209 | identical to main | 0/0 | Ref baru tanpa commit/file berbeda dari main pada compare 9 Desember; kandidat prune setelah pengecekan referensi automation. |
| phase-0/engine-media-render-confinement-20261208 | 6fb973bfc9 | 9/16 | Confinement render, fetch dan media QA PR #34; 9/16; PR merged, branch arsip. |
| phase-0/final-residual-fixes-20261208 | edf10a775a | 5/21 | Residual chat/bootstrap fixes PR #32; 5/21; PR merged, branch arsip. |
| phase-0/fix-bootstrap-archive-paths | 90886df345 | 14/57 | Hardening ekstraksi arsip awal PR #12; 14/57; ditutup setelah port/konsolidasi PR #32/#37. |
| phase-0/fix-bootstrap-zip-slip | 9ef62ecd19 | 84/57 | ZIP Slip remediation PR #18; 84/57; stack lama, digantikan konsolidasi. |
| phase-0/fix-bridge-startup-race | 3efc938fd1 | 90/57 | Bridge startup/process lifecycle PR #19; 90/57; stack lama, source fix dibawa ke baseline. |
| phase-0/fix-chat-session-mutation-lifecycle | 8b18153be7 | 10/57 | Chat session mutation/load lifecycle PR #14; 10/57; superseded oleh integrasi PR #32. |
| phase-0/fix-gallery-refresh-error-state | 5f855d6204 | 7/57 | Gallery refresh/error/retry PR #13; 7/57; superseded oleh integrasi Gallery berikutnya. |
| phase-0/fix-gallery-scan-fail-closed | 908ac6c66d | 149/57 | Gallery scan fail-closed PR #25; 149/57; stack lama, source fix telah dikonsolidasikan. |
| phase-0/fix-gallery-stale-state | 3c384cd09e | 78/57 | Gallery last-known-good state PR #17; 78/57; stack lama, source fix telah dikonsolidasikan. |
| phase-0/fix-media-stream-fd-reopen | 263a513724 | 145/57 | Pinned-FD Gallery stream PR #24; 145/57; stack lama, source fix telah dikonsolidasikan. |
| phase-0/fix-multimodal-attachment-contract | b5b0598cf4 | 93/57 | Multimodal attachment fail-closed PR #20; 93/57; stack lama, source fix telah dikonsolidasikan. |
| phase-0/fix-project-json-fail-closed | 9d62689abc | 76/110 | Project metadata/persistence remediation PR #3; 76/110; closed/superseded, tetap arsip sampai delta unik dicocokkan. |
| phase-0/fix-project-metadata-media-qa | 562c089a5f | 211/57 | Project metadata dan media QA PR #29; 211/57; kandidat stack tertutup, audit delta sebelum prune. |
| phase-0/fix-provider-capability-evidence | 8aa627b004 | 163/57 | Provider capability/free-price evidence PR #28; 163/57; source fixes dikonsolidasikan, branch arsip. |
| phase-0/fix-quota-ledger-fail-closed | ec1aaef3fc | 143/57 | Quota ledger dan provider routing fail-closed PR #23; 143/57; branch stack arsip. |
| phase-0/fix-render-delete-race | 8860f725ba | 101/57 | Render/delete race guard PR #21; 101/57; branch stack arsip. |
| phase-0/fix-render-job-durability | 0ab62fe55f | 134/57 | Durable render job, cancel dan output validation PR #22; 134/57; branch stack arsip. |
| phase-0/fix-render-process-group-cancel | 72b3a4a41a | 152/57 | FFmpeg process-group cancellation PR #26; 152/57; branch stack arsip. |
| phase-0/fix-session-history-atomic-save | 969ad53545 | 57/57 | Atomic chat history persistence PR #27; 157/57; branch stack arsip. |
| phase-0/fix-session-process-termination-wait | 22b501669a | 76/57 | Session child-process termination wait PR #16; 76/57; branch stack arsip. |
| phase-0/port-media-session-fixes-main-20261208 | d25ab1388d | 4/26 | Port media descriptor/session fixes PR #30; 4/26; PR merged, branch arsip. |
| phase-0/provider-credential-persistence-20261208 | 3ee0430f80 | 3/15 | Provider credential/config transport PR #35; 3/15; PR merged, branch arsip. |
| phase-0/remediate-aud-053 | b79b7cd4c9 | 2/81 | Chat history persistence remediation PR #6; 2/81; superseded dan dikonsolidasikan. |
| phase-0/remediate-aud-054 | 3cecefce3f | 2/81 | Deleted-session resurrection remediation PR #5; 2/81; superseded dan dikonsolidasikan. |
| phase-0/remediate-aud-121 | 100070dfa3 | 3/81 | Usage-ledger persistence remediation PR #4; 3/81; superseded dan dikonsolidasikan. |
| phase-0/remediate-aud-122 | dceebb76dd | 6/81 | Multimodal attachment remediation PR #7; 6/81; superseded dan dikonsolidasikan. |
| phase-0/remediate-aud-123-validation | 0f0a5ceb1e | 5/81 | Final render-output validation remediation PR #8; 5/81; superseded dan dikonsolidasikan. |
| phase-0/remediate-aud-128-quota-fail-closed | b2f436f517 | 27/57 | Quota fail-closed remediation PR #9; 27/57; superseded oleh konsolidasi provider terbaru. |
| phase-0/remediate-aud-131-canonical-media-path | a2029a5136 | 4/57 | Canonical media-path remediation PR #10; 4/57; superseded oleh PR #15/#30. |
| phase-0/remediate-aud-131-media-realpath | adaf6339b8 | 0/62 | Percobaan media realpath lama; 0/62 dan tidak ada file berbeda pada compare; kandidat prune setelah cek automation. |
| phase-1/security-data-integrity | bb66baaa71 | 62/160 | Karantina kandidat Fase 1; 62/160 dengan perubahan source/tes unik; jangan lanjut/merge sebelum Fase 0 diterima dan ada otorisasi. |

## Aturan konsolidasi dan pembersihan

1. main adalah satu-satunya baseline produk. Branch roadmap dan audit dipertahankan sebagai sumber dokumen/bukti Fase 0.
2. Jangan merge branch historis atau phase-1/security-data-integrity secara langsung. PR terkait sudah ditutup; perubahan yang dibutuhkan harus diverifikasi terhadap main dan diuji ulang sebelum dipindahkan.
3. Jangan menghapus semua branch phase-0/* hanya karena PR tertutup. Banyak branch adalah stack yang divergen dan ahead akibat squash merge. Bandingkan file dan patch unik, bukan hanya nama/status PR.
4. phase-0/remediate-aud-131-media-realpath adalah satu-satunya branch yang pada pemeriksaan ini memiliki 0 commit ahead dan 0 file beda dari main. Branch itu kandidat prune setelah dipastikan tidak dirujuk workflow/automation.
5. Branch audit/codex dan phase-1 tetap dikarantina karena masih memiliki perubahan source/test yang belum aman dihapus atau digabung wholesale.
6. Snapshot ini tidak menghapus ref apa pun. Penghapusan dilakukan hanya setelah bukti bahwa tidak ada diff unik, PR, workflow, atau bukti audit yang masih bergantung padanya.

## Status Fase 0 — belum diterima

Penilaian numerik telah dihentikan. Fase 0 berstatus IN PROGRESS / NOT ACCEPTED sampai seluruh acceptance gate terbukti lulus.

Blocker acceptance yang masih harus dibuktikan:

1. Instalasi bundled Termux ARM64 dan manifest SYMLINKS.txt aktual pada perangkat Android nyata.
2. Startup runtime Linux/Bridge dan akses loopback sesuai Android Network Security Config.
3. FFmpeg encode dan FFprobe inspect nyata; simpan exit code, ukuran output, codec/stream, dimensi, dan durasi.
4. Alur UI utuh: project → provider AI → scenes/assets → render → validasi file final → Gallery.
5. Gallery/MediaStore: visibilitas, refresh/retry, error, playback/range, delete, dan last-known-good state.
6. Force-stop/restart app dan Bridge; verifikasi chat history, metadata proyek, render job/output, dan Gallery pulih tanpa sesi terhapus muncul kembali.
7. Satu provider zero-cost yang benar-benar aktif; bukti respons, harga input/output nol, kuota, serta fallback.
8. Regresi setelah seluruh blocker source ditangani; catat SHA dan workflow run yang tepat.

## Jalur acceptance Android

Workflow: .github/workflows/android-device-acceptance.yml. Workflow bersifat manual dan menggunakan Firebase Test Lab; ia memerlukan repository secret FIREBASE_SERVICE_ACCOUNT_JSON serta repository variable FIREBASE_PROJECT_ID. Debug APK hanya dibangun sebagai input uji perangkat, bukan release APK. Alternatifnya adalah local USB pada perangkat ARM64.

Pada sesi pencatatan ini, runtime kerja tidak memiliki adb, fastboot, emulator, gcloud, atau perangkat USB Android yang terpasang. Karena itu tidak ada klaim tes perangkat, Termux, FFmpeg/FFprobe Android nyata, Gallery/MediaStore, atau restart E2E. Koneksi GitHub yang aktif juga tidak menyediakan aksi dispatch workflow atau delete branch ref.

Fase 1–7 tetap NOT STARTED; Fase 1 belum diotorisasi. APK release bukan prioritas dan tidak boleh digunakan sebagai bukti kesiapan produk.

## Addendum 9 Desember 2026

- main HEAD pada saat pengecekan: `18a4e8b375fc4c8ecd9807ec8739ad792e2027e1`; perbandingan dari baseline kode CI `07f8fc71a784058044f9cd818ef11f1e8db77848` menunjukkan 13 commit dokumentasi saja.
- Engine Tests run `48111163763` telah diperiksa ulang: kedua job SUCCESS. Tidak ada tes fisik atau provider live yang dibuktikan oleh run ini.
- Cakupan aktual `DeviceAcceptanceTest.kt` dan gap E2E dicatat di audit Section 103. Fase 0 tetap NOT ACCEPTED.
- Branch `phase-0/device-acceptance-metadata-20261209` identical dengan main (0 ahead/0 behind; 0 file berbeda). Tidak ada branch ref yang dihapus; koneksi GitHub yang tersedia tidak menyediakan operasi delete ref.


## Status Fase 0 — belum diterima

Fase 0 berstatus IN PROGRESS / NOT ACCEPTED. Penilaian numerik progres, kelengkapan audit, dan kesiapan produk dihentikan. Status hanya berubah berdasarkan acceptance gate yang benar-benar dijalankan dan bukti yang dapat diperiksa.

Hard gate yang belum lulus: E2E UI penuh, runtime Android ARM64 nyata, FFmpeg/FFprobe, Gallery/MediaStore/restart, dan provider zero-cost live.

## Consolidation checkpoint — 9 December 2026 (after PR #42)

- Product source baseline: `main@960faadf0f8e8b400eac218483876d99322c2ae8`. Main CI `48201058701` completed SUCCESS on this exact merge SHA: Python 168, Node 66, Android Kotlin compile, JVM unit tests, instrumentation-source compile.
- PR #42 (`fix/workspace-refresh-error-state-20261209`) is MERGED. Its seven changed files implement strict workspace index validation, last-good-state preservation, workspace/Gallery refresh errors and retries, internal `_attachments` exclusion, and JVM/Node regressions. Do not reopen/reapply.
- Provider SSE terminal validation commit `ac2b3db0c9cd992cbd405cab983dffaadb4b218e` is already in main; exact CI `48199822122` SUCCESS. Do not duplicate.
- PR #43 (`fix/workspace-create-canonical-name-20261209`) is OPEN/DRAFT at `64f7c5639783d18894f09c8cd1b0132c7e855c26`. It changes `StudioRepository.kt` and the create dialog/contract/tests so the app navigates using Bridge's canonical workspace name. At checkpoint runs `48201373530` and `48201432502` are still in progress (Python job success; Android job in progress). Review exact-head Android CI before merge.
- Keep the next refresh cancellation fix behind PR #43 because both touch `StudioRepository.kt`: `refreshGallery()` currently swallows cancellation; WorkspaceListScreen/WorkspaceDetailsScreen use `runCatching` around suspend refresh calls and swallow cancellation. Avoid a parallel overlapping PR.
- Current product readiness NOT READY; numeric scorecards discontinued. Phase 0 remains IN PROGRESS / NOT ACCEPTED. Physical ARM64 runtime, full UI production E2E, live zero-cost provider and Gallery/restart acceptance remain required. No release APK.


## Update mainline — 9 Desember 2026 (setelah PR #47)

- Main source baseline: `cbde20c5d0dcf389fc934a84e31662f0bb309cd7`.
- PR #43 merged: canonical Bridge workspace name used after creation.
- PR #44 merged: AI artifact filesystem confinement, symlink/traversal rejection, `project.json` reservation, selected workspace passed to provider tool execution.
- PR #45 merged: refresh cancellation cleanup/propagation; screen lifecycle no longer swallows cancellation.
- PR #46 closed as a duplicate of PR #45; do not resurrect.
- PR #47 merged: render polling automatically retries Bridge failures; non-idle status requires job identity; render UI state is keyed by workspace to prevent cross-workspace leakage.
- Exact PR #47 CI on head `6e821ce23fd69830f3b4da583dac3302870257a2`: runs `48203480613` and `48203489374` both SUCCESS; 179 Python, 66 Node, Kotlin compile, JVM tests and instrumentation-source compile all passed.
- Main post-merge run `48203900428` on `cbde20c`: Python SUCCESS, Android compile/JVM/instrumentation job still running at this checkpoint. Verify before marking post-merge green.
- PR #43/#44/#45 post-merge runs `48201770843`, `48202275370`, `48202841912` all SUCCESS.
- No open PRs at checkpoint. 57 branches remain; no refs were deleted. Do not prune stacked historical branches without checking unique diff/PR/workflow dependencies.
- Product readiness **NOT READY**; numeric scorecards discontinued. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Physical ARM64, full user E2E, and live zero-cost provider gates remain open. No APK release or distribution.
- Next action: verify post-merge run `48203900428`, then pick the next confirmed mainline blocker with tests; keep one consolidated remediation stream.


## Mainline branch and remediation status — 9 December 2026 (after PR #51)

- Main: `ab7506c3dbac55bf4c0d05c1af8d2beffbfc81c0`; there are no open pull requests.
- PR #48 merged `16e2848`: media API key path, JSON request body bound, fail-closed workspace index metadata; post-merge CI `48205119683` SUCCESS.
- PR #49 merged `b904ae5`: render start requires a valid job ID; post-merge CI `48205241434` SUCCESS.
- PR #50 merged `8dcea1d`: stop render status polling when `isRendering` becomes false; post-merge CI `48206063948` SUCCESS.
- PR #51 merged `ab7506c`: usage ledger is thread- and process-serialized to prevent provider quota lost updates; post-merge CI `48206380121` SUCCESS, 188 Python / 78 Node and Android source/JVM/instrumentation checks passed.
- PRs #42–#47 and provider SSE terminal validation remain merged. PR #46 was a duplicate and is closed.
- Branch inventory currently has 61 refs. This checkpoint deleted no refs. Before pruning, classify which refs are merged/stale/active and ensure no unique commits or open workflow dependency is lost. Do not describe branch cleanup as completed.
- Product readiness **NOT READY**. numeric scorecards discontinued. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized.
- Outstanding gates: physical ARM64 Android/Termux bootstrap, Bridge/restart, FFmpeg/FFprobe, Gallery/media behavior, full UI-driven production E2E, live zero-cost provider billing/price/quota/fallback. CI is not device acceptance. No APK release.
- Next target: inspect provider free-tier allowlists against current authoritative provider plan/quota facts and real runtime fallback behavior; maintain explicit UNKNOWN/verified status until live validation. Continue with consolidated changes and exact-head CI.


## Addendum branch inventory — 9 Desember 2026 (setelah PR #55)

### Snapshot terverifikasi
- Main: 787f45165072b100a4820459bbebc90ca2cc56cd.
- Branch refs: 65. Pull request terbuka: 0. Issue terbuka: 0.
- PR #48–#55 seluruhnya merged; PR #46 closed sebagai duplikat PR #45.
- Main Engine Tests run 48209552950: SUCCESS pada exact SHA di atas; 193 Python tests, Android Kotlin compile, JVM unit tests, instrumentation-source compile. Tidak ada APK packaging.
- Sumber status audit: phase-0/audit-progress Sections 113–115; roadmap branch diperbarui 9 Desember.

### Ref tambahan setelah snapshot tabel lama
| Branch | PR/status | Keputusan |
|---|---|---|
| fix/bridge-media-keys-and-json-body-bound-20261209 | #48 merged | Arsip; jangan cherry-pick ulang |
| fix/render-start-require-job-id-20261209 | #49 merged | Arsip; jangan cherry-pick ulang |
| fix/render-polling-terminal-stop-20261209 | #50 merged | Arsip; jangan cherry-pick ulang |
| fix/usage-ledger-cross-process-serialization-20261209 | #51 merged | Arsip; jangan cherry-pick ulang |
| fix/openrouter-cached-price-evidence-20261209 | #52 merged | Arsip; jangan cherry-pick ulang |
| fix/provider-rpm-quota-reservation-20261209 | #53 merged | Arsip; jangan cherry-pick ulang |
| fix/openrouter-pricing-evidence-freshness-20261209 | #54 merged | Arsip; jangan cherry-pick ulang |
| fix/gemini-free-tier-unknown-auto-routing-20261209 | #55 merged | Arsip; jangan cherry-pick ulang |
| fix/gallery-cancellation-propagation-20261209 | #46 closed duplicate | Arsip; perubahan telah masuk melalui #45 |
| fix/memory-persistence-fail-closed-20261209 | Tidak ada PR terbuka; 0 ahead / 13 behind main | Kandidat prune; tidak memiliki commit unik relatif main |
| phase-0/device-acceptance-metadata-20261209 | Tidak ada PR terbuka; 0 ahead / 62 behind main | Kandidat prune; tidak memiliki commit/file berbeda relatif main |
| phase-0/remediate-aud-131-media-realpath | Tidak ada PR terbuka; 0 ahead / 131 behind main | Kandidat prune; tidak memiliki commit/file berbeda relatif main |

### Keputusan pembersihan
- Branch main, docs/content-studio-roadmap, dan phase-0/audit-progress dipertahankan.
- Branch hasil PR #48–#55 adalah arsip dari perubahan yang telah terintegrasi; jangan dipakai sebagai baseline baru.
- Branch audit/*, codex/*, stack phase-0/* lama, dan phase-1/security-data-integrity tetap dikarantina sampai setiap diff unik/ketergantungan diperiksa. Phase 1 belum diotorisasi.
- Tiga kandidat dengan 0 commit ahead di atas layak dihapus setelah pemeriksaan workflow/reference terakhir. Tidak ada ref yang dihapus pada update ini karena koneksi GitHub yang tersedia tidak menyediakan aksi delete branch. Jangan menyatakan branch cleanup selesai.
- Tidak ada open PR yang tertinggal. Semua perubahan baru harus bercabang dari main terkini dan satu remediasi terfokus per PR.


### Addendum PR #56–#57 — 9 Desember 2026
- fix/asset-writeback-fail-closed-20261209 (#56) merged sebagai ed68fe92126d8a227b636c1154c6b11b3612c006; arsip, jangan cherry-pick ulang.
- test/android-device-render-bridge-restart-acceptance-20261209 (#57) merged sebagai b98aa05212533502b3cc266907c4767e083137f9; arsip, jangan cherry-pick ulang.
- PR #56 exact-head push/PR CI lulus; post-merge run 48210659438 masih berjalan saat snapshot. PR #57 exact-head push/PR CI lulus; post-merge run 48210842203 queued. Tidak ada physical Firebase Test Lab run.
- Branch refs kini 67 dan open PR 0. Tiga kandidat prune yang telah diidentifikasi sebelumnya tetap belum dihapus; aksi delete-ref tidak tersedia.

### Addendum PR #58–#59 — 9 Desember 2026
- fix/context-memory-persistence-contract-20261209 (#58) merged sebagai 7ae6e9f16f067a545bcff2327d3e43b213ce2631; arsip, jangan cherry-pick ulang.
- fix/context-persistence-fail-closed-chat-warning-20261209 (#59) ditutup sebagai duplikat PR #58; tidak merged.
- PR #58 exact-head push/PR checks 48211579739 / 48211587824 SUCCESS. Post-merge run 48211944566 masih berjalan pada snapshot.
- Branch refs kini 69; open PR 0. Branch #59 dan kandidat lama tetap arsip; no branch refs deleted.

### Addendum PR #58–#59 — 9 Desember 2026
- PR #58 AUD-111 merged as `7ae6e9f16f067a545bcff2327d3e43b213ce2631`; exact-head push/PR checks passed (212 Python tests + Android Kotlin/JVM/instrumentation-source compile).
- PR #59 was closed unmerged as a duplicate of PR #58. Do not cherry-pick or reopen its branch for AUD-111.
- Main inventory at checkpoint: 69 refs, 0 open PRs. No branches deleted; connector does not expose a delete-ref action.
- Post-merge run `48211944566` Python SUCCESS; Android job still running at documentation checkpoint.

### Addendum PR #60 — AUD-134 (9 Desember 2026)
- Current PR #60 head `c49a99caa78c6eabe8b86e4f4914ec7b1abe3899`; 220 Python tests pass on exact push and PR runs `48212740637` / `48212747847`.
- Android Kotlin/JVM/instrumentation-source jobs are still in progress. Do not merge before both pass.
- Branch inventory 70 refs; 1 open PR (#60). No branches deleted.

### Addendum PR #60–#61 — 9 Desember 2026
- PR #60 AUD-134 merged as `204b139f5c37002d70c2f93398de62c8d2cd0368`; post-merge Engine Tests run `48213106325` SUCCESS (220 Python + Android Kotlin/JVM/instrumentation-source).
- PR #61 is the only open PR. Exact head `e968936acff28845c13069f2d96a03a5ec4ecac1`; Python 221 tests pass on push `48213545502` and PR `48213617203`; Android jobs in progress. This PR fixes OpenRouter Free Router empty-cache availability and visual/tools capabilities.
- Inventory: 71 branch refs, 1 open PR. No branches deleted.

### Addendum PR #61 — AUD-135 (9 Desember 2026)
- PR #61 merged as `f2801fb27b4c102705999cc691fb146f7d6f1b25`.
- Exact PR head push/PR runs `48213545502` / `48213617203` SUCCESS: 221 Python tests + Android Kotlin/JVM/instrumentation-source compile.
- Fix keeps `openrouter/free` available with empty cache and supports image/tool profiles; no reasoning capability or paid fallbacks are assumed.
- Post-merge Engine Tests `48214043248` queued; verify terminal result. No physical-device/live billing acceptance claimed.

### PR #61 post-merge verification
Run `48214043248` on main SHA `f2801fb27b4c102705999cc691fb146f7d6f1b25` SUCCESS: 221 Python tests, Android Kotlin compile, JVM tests and instrumentation-source compile all passed. PR #61 complete.

## Checkpoint rekonsiliasi — 9 Desember 2026 (setelah PR #63)

- Source baseline after PR #63 `7f0df192887c07e2d91c0b7e5ac0a8c7630bdfb6`; mainline documentation checkpoint `092fbdc1a961911348a70cf63b1b2b1c11c3154c` is docs-only. Branch refs 73; open PR 0.
- PR #62 Gallery state consolidation merged sebagai `81827f77e2937bbbf0dc05b07f0e78f6e02e210f`; exact-head push/PR runs `48215173139` / `48215216971` serta post-merge run `48215618177` SUCCESS.
- PR #63 Auto Router quota fail-closed merged sebagai `7f0df192887c07e2d91c0b7e5ac0a8c7630bdfb6`; exact-head push/PR runs `48215832572` / `48215879711` serta post-merge run `48216179956` SUCCESS.

### Branch lama yang telah dibandingkan dengan main
| Branch | Temuan pada main | Keputusan |
|---|---|---|
| `fix/chat-attachment-bounded-upload-20261209` | Kontrak, tes, dan fungsi staging berbatas byte yang diperiksa identik dengan main | Jangan cherry-pick ulang |
| `fix/chat-attachment-upload-fail-closed-20261209` | Controller/contract/tests dan alur UI fail-closed sudah tersedia di main | Jangan merge wholesale |
| `fix/chat-sse-truncated-stream-fail-closed-20261209` | Terminal contract, tes, dan EOF guard sudah tersedia di main | Jangan cherry-pick ulang |
| `fix/cli-bridge-auth-render-delete-20261209` | fd 3 token delegation, bearer auth, fail-closed render/delete, dan tes terkait ada di main | Jangan cherry-pick ulang |
| `fix/workspace-refresh-error-state-20261209` | Workspace response contract/test serta pengecualian folder internal sudah ada; handler cancellation branch tertinggal dan refresh Gallery tidak menjaga cancellation setara main | Karantina; jangan merge wholesale |
| `fix/gallery-cancellation-propagation-20261209` | Kontrak cancellation tercakup helper umum dan `RefreshCancellationContractTest` di main | Jangan cherry-pick ulang |
| `fix/gallery-single-refresh-state-20261209` | PR #62 sudah merged | Arsip |
| `fix/router-quota-unavailable-fail-closed-20261209` | PR #63 sudah merged | Arsip |

Tidak ada branch refs yang dihapus. Koneksi GitHub yang tersedia tidak memiliki operasi delete-ref; karena itu cleanup branch belum dinyatakan selesai. Branch audit, phase-0, dan phase-1 yang belum direkonsiliasi tetap dipertahankan/karantina sampai diff unik dan dependency ditelaah.

### Batas acceptance
- Readiness terakhir tetap NOT READY; Penilaian numerik audit/progres dihentikan. Fase 0 IN PROGRESS / NOT ACCEPTED; Fase 1 belum diotorisasi.
- Workflow Firebase physical-device acceptance manual dan memerlukan secret `FIREBASE_SERVICE_ACCOUNT_JSON` + variable `FIREBASE_PROJECT_ID`. Tidak ada run perangkat fisik yang diklaim.
- Instrumentation source mencakup bootstrap, Bridge, FFmpeg/FFprobe, direct Bridge render, Bridge Gallery listing, app-process restart, Bridge-process restart. Itu belum menguji alur UI produksi/provider live atau Android MediaStore/System Gallery.
- Tidak ada live provider zero-cost/billing/quota/fallback acceptance dan tidak ada release APK.
### Branch audit lanjutan — 9 Desember 2026

- Rekap GitHub: 63 PR historis; 32 merged, 31 closed-unmerged, 0 open. Branch refs berjumlah 73.
- Tiga branch tanpa PR memiliki `ahead_by = 0` terhadap main (tidak menyimpan commit unik yang belum masuk): `fix/memory-persistence-fail-closed-20261209` (0 ahead / 61 behind), `phase-0/device-acceptance-metadata-20261209` (0 / 110), dan `phase-0/remediate-aud-131-media-realpath` (0 / 179). Diklasifikasikan stale/sudah terintegrasi, bukan kandidat merge.
- Empat branch lama yang divergen masih memiliki diff unik besar dan tidak boleh di-merge wholesale: `audit/core-reliability-2026-12` (256 ahead / 368 behind), `audit/quality-validation` (30 / 368), `codex/stabilization-audit` (287 / 368), dan `phase-1/security-data-integrity` (62 / 277). Semuanya dipertahankan untuk referensi dan dikarantina; branch Phase 1 tidak diotorisasi untuk porting saat ini.
- PR #59 secara eksplisit ditutup sebagai duplikat PR #58. PR #46 dinyatakan superseded oleh cancellation fix yang sudah di main. PR #11 dinyatakan superseded oleh PR #33; PR #10 dinyatakan superseded oleh PR #15. PR #1 dan #2 ditutup dan dikarantina karena divergensi besar serta perubahan unik yang belum direkonsiliasi.
- Cleanup fisik ref belum selesai: koneksi GitHub yang tersedia tidak memiliki aksi delete-ref. Tidak ada branch dihapus atau di-force-update.
### Pemetaan closed-unmerged PR lama ke integrasi mainline

- PR #30 mengintegrasikan media descriptor hardening: validasi path canonical, pinned file descriptors, stream/thumbnail dan deletion guard.
- PR #31 mengonsolidasikan reliability stack Fase 0 di atas main, menggantikan rangkaian PR lama yang tumpang tindih: session deletion/tombstone, Gallery fail-closed + retry, Bridge/bootstrap lifecycle + ZIP path, chat/session persistence + attachment contracts, render lifecycle/validation, quota/provider evidence, project metadata dan media QA.
- PR #32 secara eksplisit mem-port tiga residual scope yang tidak masuk PR #31: AUD-053 chat-history persistence, AUD-125 bootstrap archive path, dan AUD-132 ChatController mutation lifecycle (asal PR lama #6, #12, #14).
- PR #33 menggantikan branch device-lab lama (#11) dengan workflow Firebase Test Lab dan instrumentation mainline.
- PR #34 hanya mem-port perubahan yang ditelaah dari PR lama #1: network URL validation/pinning untuk Python-owned fetch, media download isolation, render path confinement dan FFprobe QA. Batas yang tetap dicatat: request internal/segment yt-dlp tidak sepenuhnya berada di bawah transport IP-pinned Python; jangan menyebutnya sandbox egress penuh.
- PR #35 mem-port perubahan kredensial/persistence terpilih dari PR lama #2: API key melalui header, pembatasan redirect origin, serta error saat persistence provider-config gagal.
- PR #36 memperkuat pemilihan model gratis dan transport secret di Android/Bridge; PR #37 mengunci target symlink bootstrap ke staging/app prefix.
- Karena port terukur di atas sudah masuk main, branch PR lama #1–#29 yang ditutup tanpa merge bukan antrean merge. Jangan merge branch tersebut wholesale; hanya port ulang satu temuan spesifik jika ada bukti bahwa baseline terkini masih belum menanganinya.
## Rekonsiliasi PR #64 — 9 Desember 2026

- `fix/ytdlp-download-url-public-only-20261209` ditinjau dan merged sebagai PR #64, main merge `0b8f84715490dab5b4f830b522ed3832c7fe4421` dari exact head `03113debd4f73a618a2577796e2aa97995bfafef`.
- PR push run `48217726699` dan PR run `48217775430`: SUCCESS 2/2 (237 Python tests; Android Kotlin/JVM/instrumentation-source compile; tanpa APK packaging). Post-merge run `48218108242` masih berjalan pada waktu dokumentasi.
- Perubahan source: validasi awal URL yt-dlp melalui public-host policy, explicit zero-port rejection pada `engine.fetch`, dan hardening Stock Worker dengan pinned transport/redirects, bounded stream 512 MiB, temporary file serta atomic publish.
- Residual eksplisit: validasi URL awal tidak mengendalikan request internal yt-dlp untuk extractor/redirect/manifest/segment. Jangan merge/label status keamanan ini sebagai complete; perlu process egress proxy/sandbox yang tervalidasi.
- Inventaris repo: 74 branch refs, 64 PR historis (33 merged, 31 closed-unmerged), 0 open. Branch #64 merged source branch dipertahankan sebagai arsip; belum ada delete-ref operation.

### Addendum — PR #65 workspace path validation (9 Desember 2026)
- PR #65 merged sebagai `5201824f1f1714c4c579b0005ef73ed2c60d72fb` dari exact head `3a8ae73087e31ee5a8485bbedebf3b5a592d91b5`.
- AUD-136 menambahkan `engine/workspace_paths.py` dan mengganti basename-normalization yang tidak aman di Reference DNA, asset router, local/stock workers, serta Master CLI.
- Exact-head push/PR runs `48219001386` / `48219040743` SUCCESS; 244 Python, 78 Node, Kotlin/JVM/instrumentation-source checks lulus. Post-merge run `48219303256` SUCCESS.
- Branch hasil PR #65 dipertahankan sebagai arsip. Branch refs 76; 65 PR historis (34 merged,31 closed-unmerged), 0 open. Tidak ada branch ref dihapus.
- Residual yt-dlp HTTP(S) egress PR #64 ditangani melalui PR #66. Batas proxy non-OS-level tetap dicatat; physical-device/live-provider acceptance belum diuji.

## PR #66 — forced yt-dlp public egress proxy (9 Desember 2026)

- Source branch `fix/ytdlp-forced-public-egress-proxy-20261209` merged as PR #66.
- Exact PR head `98b850f2060fd164631ec1b4fd32cba985a32eef`; main merge `6cffdacba4b0f28a115d05d66f4be85cde7f98d8`.
- Push/PR/post-merge runs `48220729663`, `48220737224`, `48221065806`: all SUCCESS 2/2. Python 253 tests; Android Kotlin/JVM/instrumentation-source compilation passed. No APK packaging.
- Adds `engine/egress_proxy.py`; loopback-only proxy, each HTTP/HTTPS destination validated and pinned to public IP, port 80/443 only. `media_fetcher.py` forces `yt-dlp`/external FFmpeg through proxy, disables proxy bypass and config overrides, forces native HLS, filters unsupported protocols.
- Branch source kept as merged archive; no ref deleted. This repository has 76 refs and 66 historical PRs: 35 merged, 31 closed-unmerged, 0 open.
- Caveat: this enforces configured downloader HTTP(S) paths, not a kernel/OS egress firewall. No physical-device/live-provider proof yet. Do not call complete process-level egress sandbox or full SSRF closure.

### Addendum — Branch refs historis yang belum masuk peta tabel (9 Desember 2026)
| Branch | Head | Status/keputusan |
|---|---|---|
| fix/context-state-corruption-preserve-20261209 | c49a99caa78c | PR #60 AUD-134 merged; arsip, jangan cherry-pick ulang |
| fix/llm-artifact-workspace-confinement-20261209 | 47f2dde36d57 | PR #44 merged; arsip |
| fix/openrouter-free-router-capabilities-20261209 | e968936acff2 | PR #61 AUD-135 merged; arsip |
| fix/render-status-retry-visibility-20261209 | 6e821ce23fd6 | PR #47 merged; arsip |
| fix/workspace-path-validation-20261209 | 3a8ae73087e3 | PR #65 AUD-136 merged; arsip |
| fix/workspace-refresh-cancellation-20261209 | baaedb631a60 | PR #45 merged; arsip |
| fix/ytdlp-forced-public-egress-proxy-20261209 | 98b850f2060f | PR #66 AUD-137/AUD-138 merged; arsip |


### Addendum — PR #67/#68 (9 Desember 2026)
| Branch | Head | Status/keputusan |
|---|---|---|
| fix/media-download-workspace-name-validation-20261209 | 54835dc35ec3 | PR #67 merged; follow-up AUD-136 untuk menyatukan validasi nama workspace pada media_fetcher. Arsip. |
| fix/media-download-missing-project-fail-closed-20261209 | f55a9136af09 | PR #68 AUD-140 merged; missing requested workspace fails before download/copy. Arsip. |
- PR #67 merge SHA 57f520d203e49051728794e2fc822af8cd958bb1; exact push/PR and post-merge CI run 48222656348 SUCCESS 2/2; 253 Python / 78 Node / Android compile.
- PR #68 merge SHA dcfa6c3828fbca1a4cc01dc4238a13082266ac96; exact push/PR runs 48223048775 / 48223105905 and post-merge run 48223405187 SUCCESS 2/2; 255 Python / 78 Node / Android compile.
- Inventory 78 branch refs, 68 PR historical (37 merged,31 closed-unmerged), 0 open; no branch ref deleted.


### Addendum — PR #69 / AUD-141 (9 Desember 2026)
| Branch | Head | Status/keputusan |
|---|---|---|
| fix/legacy-router-cooldown-exhaustion-20261209 | eb44ece1e95c | PR #69 merged ke main sebagai `394138ee6ac07cedb685ca5e22519c6584d9c6c7`; arsip, jangan cherry-pick ulang. |
- AUD-141 memperbaiki jalur exhausted-provider pada `engine/router.py::route_call()` yang sebelumnya memakai `diff` dan `earliest_str` tanpa definisi.
- Exact-head push/PR runs `48244746283` / `48244752494`: SUCCESS. Python 257 tests, Node 78 tests, Android Kotlin/JVM/instrumentation-source compile lulus.
- Post-merge Engine Tests run `48245109402` pada exact merge SHA `394138ee6ac07cedb685ca5e22519c6584d9c6c7`: SUCCESS 2/2; Python 257, Node 78, Android Kotlin/JVM/instrumentation-source compile lulus.
- Inventory setelah PR #69: 79 branch refs, 69 PR historis (38 merged, 31 closed-unmerged), 0 open. Branch ref hasil PR tetap disimpan sebagai arsip; tidak ada ref yang dihapus.
- Tidak ada APK packaging, physical-device test, atau live-provider request dari PR ini.


### Addendum — PR #70 / AUD-142 (9 Desember 2026)
| Branch | Head | Status/keputusan |
|---|---|---|
| fix/legacy-router-state-fail-closed-20261209 | 8f5a408f3dc4 | PR #70 merged ke main sebagai `8ea642c17c4174978c689812e7c352302844d072`; arsip, jangan cherry-pick ulang. |
- AUD-142 menutup fail-open persistence pada legacy `engine/router.py`: corrupt/unreadable state tidak lagi reset ke kosong; write/replace failure tidak lagi ditelan.
- Exact-head push/PR runs `48245664568` / `48245697255` SUCCESS: Python 263 tests, Node 78 tests (push), Android Kotlin/JVM/instrumentation-source compile PASS.
- Post-merge Engine Tests run `48246046019` pada exact merge SHA `8ea642c17c4174978c689812e7c352302844d072`: **SUCCESS 2/2**; Python 263, Node 78, Android Kotlin compile, JVM unit tests, dan instrumentation-source compile PASS.
- Inventory setelah PR #70: 80 branch refs, 70 PR historis (39 merged, 31 closed-unmerged), 0 open. Branch refs hasil PR #69/#70 dipertahankan sebagai arsip; tidak ada ref yang dihapus.
- Tidak ada APK packaging, physical-device test, filesystem fault injection pada Android, atau live-provider test dari PR ini.


### Addendum — PR #71 / AUD-143 (9 Desember 2026)
| Branch | Head | Status/keputusan |
|---|---|---|
| fix/legacy-router-pacing-serialization-20261209 | 6b0c40511b9d | PR #71 merged ke main sebagai `58f4082626cb07e460e0b7796c21ab4937331aa9`; arsip, jangan cherry-pick ulang. |
- AUD-143 menutup race read→wait→write pada legacy router pacing dan cooldown mutation. Lock file stabil menggabungkan RLock + POSIX flock; slot start direservasi saat lock dipegang, sleep dilakukan setelah lock dilepas.
- Exact-head push/PR runs `48246921058` / `48247037533`: SUCCESS; Python 265 tests, Node 78 tests pada push, Android Kotlin/JVM/instrumentation-source compile PASS.
- Post-merge Engine Tests run `48247365047` pada exact merge SHA `58f4082626cb07e460e0b7796c21ab4937331aa9`: **SUCCESS 2/2**; Python 265, Node 78, Android Kotlin compile, JVM unit tests, instrumentation-source compile PASS.
- Inventory setelah PR #71: **81 branch refs**, **71 PR historis** (40 merged, 31 closed-unmerged), **0 open**. Branch hasil PR #69–#71 disimpan sebagai arsip; tidak ada branch ref yang dihapus.
- Tidak ada physical-device, live-provider, UI end-to-end atau APK packaging dalam PR ini.


### Addendum — PR #72 / AUD-144 (9 Desember 2026)
| Branch | Head | Status/keputusan |
|---|---|---|
| fix/android-crash-recovery-launch-20261209 | 324dab34ec8a | PR #72 merged ke main sebagai `503e40fd308f4730082e83ff92713624356de010`; arsip, jangan cherry-pick ulang. |
- AUD-144 memperbaiki peluncuran CrashActivity yang sebelumnya dipost ke main looper yang dapat sedang macet oleh uncaught exception. CrashActivity kini berjalan di proses `:crash`; crash handler utama memanggil startActivity langsung dan proses recovery tidak memasang handler recursive.
- Exact-head push/PR runs `48248136949` / `48248182995`: SUCCESS; Python 265, Node 78, Android Kotlin/JVM/instrumentation-source compile PASS.
- Post-merge Engine Tests run `48248616653` pada exact merge SHA `503e40fd308f4730082e83ff92713624356de010`: **SUCCESS 2/2**; Python 265, Node 78, Android Kotlin compile, JVM unit tests, instrumentation-source compile PASS.
- Inventory setelah PR #72: **82 branch refs**, **72 PR historis** (41 merged, 31 closed-unmerged), **0 open**. Branch hasil PR #69–#72 disimpan sebagai arsip; tidak ada branch ref yang dihapus.
- Tidak ada crash injection pada Android nyata, physical-device acceptance, live-provider, UI end-to-end, atau APK packaging dari PR ini. Perbaikan launch diagnostics bukan bukti akar crash telah teratasi.

## Addendum status branch — 10 Desember 2026 (PR #90, run #51)

- Satu-satunya PR terbuka yang diverifikasi: #90, branch `test/phase0-live-provider-ui-acceptance-20261210`, head `33d5dbe0f87114d0f4b32f8d1c5e62f8e05f45d4`, base `main@ce067d4e411948d68f4706f663eed83d253958a3`. Jangan buat branch remediation paralel.
- Engine Tests run `48509102673`: SUCCESS; Python 299/299, Node/Bridge 91/91, Kotlin/JVM/instrumentation-source build lulus.
- Android Emulator Acceptance run `48509102499`: SUCCESS; JUnit 7/7, 0 failure/error/skip, Android 35 x86_64. Lulus local-provider Chat UI, bootstrap + FFmpeg/FFprobe, Gallery, app/Bridge restart, Edge TTS mux, serta sample media/Wikimedia stock acquisition.
- YouTube extractor search tetap NOT-VERIFIED karena public CI egress mendapat bot challenge. OpenRouter live test dilewati. Tidak ada uji ARM64 fisik pada run ini.
- PR #90 belum memenuhi acceptance boundary-nya: physical ARM64 Firebase + real OpenRouter Chat UI/Master CLI dan full production content-to-video journey masih wajib dibuktikan. Fase 0 IN PROGRESS / NOT ACCEPTED; APK deferred.

## Addendum PR #90 — media assignment, proxy cleanup, dan TTS CLI

- `29bed47d3b692f65dd1cb76dedbcfcb0fb918c19`: Master CLI media assign diperbaiki untuk membaca `projectFile`, memeriksa index sebelum download, dan membatasi path output di workspace. Empat regresi baru lulus.
- `6c06d64a9f0bbe593c2fb702988d669a2a36b02a`: local/live Chat UI acceptance diperluas dengan tool media assign dan pemeriksaan scene visual.
- `8d329bd90f39d3945802569ee443055b64676ec2`: proxy coordinator hanya mengirim shutdown event; handler memiliki socket teardown sendiri. Python 303/303 dan Node 91/91, Kotlin/JVM/instrumentation-source compile lulus. Scudo fix belum dianggap runtime-accepted sebelum emulator run terminal dan logcat diperiksa.
- Emulator run `48574412163` gagal dengan Scudo corruption/SIGABRT setelah yt-dlp YouTube bot challenge. Jangan menurunkan fatal signal menjadi environment skip.
- CLI `voice generate` masih bypass Bridge TTS pinned version contract; remediasi berikutnya wajib sebelum TTS CLI dianggap konsisten.
- Phase 0 IN PROGRESS / NOT ACCEPTED; physical ARM64 + live provider + full production flow tetap wajib. No APK release packaging.

## Addendum — FFmpeg/libcurl Android runtime blocker (11 December 2026)

- PR #90 remains the single active PR; do not create parallel remediation branches.
- Emulator logcat proves the FFmpeg loader failure is a libcurl/ngtcp2 ABI mismatch: required symbol `ngtcp2_crypto_get_path_challenge_data2_cb` is absent from the installed ngtcp2 library.
- `f35d7b3d` restores the source structure of `BootstrapInstaller.kt` after the prior malformed duplicated edits. `3a94c1e` removes global `LD_LIBRARY_PATH` and updates the FFmpeg extraction transaction to include libcurl and its linked HTTP/3/SSH/TLS/zlib dependencies in the same APT download.
- Exact-head CI/device proof for `3a94c1e` remains PENDING at this checkpoint. Prior failed compile and emulator runs stay classified as FAIL; never relabel them PASS.
- Phase 0 IN PROGRESS / NOT ACCEPTED; physical ARM64, live-provider Chat UI/tool execution, full stock asset → TTS → FFmpeg → Gallery/restart acceptance remain mandatory. No release APK packaging.

## Addendum — path-validation regression follow-up (11 December 2026)

- `3a94c1e`: production Kotlin compile succeeded; JVM suite failed one assertion because `/tmp/unsafe;prefix` was not rejected by the prefix validator.
- `31b5d6e`: shared safe absolute-path validator added and wired into symlink relocation, executable verification, and package extraction. It rejects shell metacharacters, non-allowlisted path characters, and `.`/`..` path segments.
- Exact-head PR Engine `48684255382`, PR Emulator `48684255355`, and push Engine `48684249507` were active at checkpoint time. Python deterministic tests had completed; no latest-head Kotlin/JVM or emulator result is claimed yet.
- Do not close PR #90 or accept Phase 0 from source/compile evidence alone. Physical ARM64 + live-provider Chat UI/tool execution + complete video workflow remain outstanding. No release APK packaging.

## Addendum — Termux linker environment correction (11 December 2026)

- PR #90 exact-head Engine run `48684255382` on source `31b5d6e`: **SUCCESS** (Python, Kotlin compile, JVM tests, instrumentation-source compile).
- Removing global `LD_LIBRARY_PATH=$PREFIX/lib` was an incorrect broad change: emulator logcat showed Termux `apt-get` missing `libandroid-glob.so` and `rm` missing `libandroid-support.so`. Those failures happen before the FFmpeg runtime check and invalidate that emulator attempt for FFmpeg acceptance.
- Commit `81dab378` restores the required Termux library search path and preserves the synchronized FFmpeg/libcurl/nghttp2/nghttp3/ngtcp2/libssh2/OpenSSL/zlib package refresh. Latest push Engine `48684751255`, PR Engine `48684762494`, and PR Emulator `48684762181` are the exact-head checks; final results pending at this checkpoint.
- Do not claim emulator or physical ARM64 acceptance until the latest run passes and JUnit/log evidence is reviewed. Physical ARM64/live-provider Chat UI/Master CLI and complete stock → TTS → FFmpeg → Gallery workflow remain open. Phase 0 NOT ACCEPTED; no release APK packaging.

## Addendum — latest Termux runtime acceptance status (11 December 2026)

- `81dab378` restores the Termux prefix library path and keeps the matched FFmpeg/libcurl dependency refresh.
- Exact-head push Engine `48684751255` and PR Engine `48684762494` are **SUCCESS**, including Kotlin, JVM and instrumentation-source compilation.
- Emulator run `48684255355` on superseded source `31b5d6e` without the Termux library path is **FAIL (6/7)**; all affected tests stopped at Node/Python package installation before FFmpeg or product-flow acceptance.
- Corrected emulator run `48684762181` on `81dab378` reached instrumentation after successful test APK assembly; final result pending.
- Do not close PR #90 or accept Phase 0 until corrected emulator evidence, physical ARM64 Firebase evidence, live-provider Chat UI/tool execution, and full production prompt-to-video acceptance are complete. No release APK packaging.

## Addendum — stock-worker min_bytes contract bug (11 December 2026)

- PR #90 source review found `stock_worker._download()` passed `min_bytes=1024` to `media_fetcher._download_file()`, but the helper signature omitted the parameter. The mocked stock test used `**kwargs` and failed to exercise the real signature.
- Commit `4dd08b7` adds `min_bytes` to the wrapper and forwards it to `_curl_download`; adds a regression test for the wrapper's timeout/max/min forwarding.
- Exact-head push Engine `48685951845`, PR Engine `48685958360`, PR Emulator `48685958408` are running; no validation result claimed yet.
- Keep PR #90 open. Phase 0 remains NOT ACCEPTED until corrected emulator, physical ARM64, live provider and full production workflow acceptance pass. No release APK packaging.

## Addendum — stock media and TTS mastering fixes (11 December 2026)

- `4dd08b7` fixes a real stock download TypeError by adding `min_bytes` to `media_fetcher._download_file` and forwarding it to the bounded curl transport. Exact-head push and PR Engine runs `48685951845` / `48685958360` are **SUCCESS**.
- `2ee1b77` fixes TTS → mastering handoff: the Bridge's timestamped `audio/tts_*.mp3` is now read from `project.audio.vo_file`, source path preserved in `audio.vo_source_file`, input constrained to a regular file under audio/, preset paths allowlisted, temp render verified and atomically published.
- Exact-head runs `48686323518` (push Engine), `48686333446` (PR Engine) and `48686333431` (PR Emulator) are pending.
- Keep PR #90 open pending exact-head runtime, physical ARM64, live-provider Chat UI/tool execution and full prompt-to-video acceptance. Phase 0 remains NOT ACCEPTED; no release APK packaging.

## Addendum — TTS source-metadata refresh (11 December 2026)

- 03c55dc updates TTS generation to reset both vo_file and vo_source_file to the new timestamped MP3, avoiding stale source reuse after re-generation.
- Exact-head push Engine 48686717228 and PR Engine 48686724651 SUCCESS (Python/Node, Kotlin, JVM and instrumentation-source compile).
- Emulator PR 48686724692 passed bootstrap preparation and APK assembly and is still running instrumentation; final JUnit/logcat is pending.
- Live-provider opt-in not enabled. Physical ARM64 Firebase evidence absent. Keep Phase 0 IN PROGRESS / NOT ACCEPTED, PR #90 open, and APK release deferred.
