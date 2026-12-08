# Branch Guide — Content Studio

Diperbarui: 8 Desember 2026  
Baseline: `main`  
Fase aktif: **Fase 0 — 84/100, belum diterima**

Dokumen ini adalah peta kerja branch, bukan bukti bahwa kandidat telah lulus atau di-merge. Periksa head SHA dan CI terbaru sebelum melakukan tindakan.

## Aturan dasar

- `main` adalah satu-satunya baseline produk.
- Branch `phase-0/*` adalah kandidat atau bukti audit. Jangan menganggapnya sudah menjadi bagian dari produk sebelum PR di-review dan di-merge.
- Jangan merge PR draft hanya karena CI hijau. Verifikasi diff, dampak, test scope, dan bukti runtime.
- Jangan membuat branch kerja dari branch yang divergen. Mulai dari `main` atau branch closeout yang secara eksplisit menjadi dasar PR.
- Branch `phase-1/*` dikarantina. Fase 1 belum diotorisasi.
- Jangan build/package APK untuk mengejar progres selama alur produk dan acceptance Fase 0 belum selesai.

## Kandidat Fase 0 — PR terbuka

| PR | Branch | Tujuan | Status |
|---|---|---|---|
| #11 | `phase-0/android-device-test-lab` | Menyiapkan lane uji Android fisik melalui Firebase Test Lab/USB | Draft; CI compile lulus. Workflow fisik belum dijalankan, jadi FFmpeg/FFprobe, Gallery, dan restart belum terbukti. |
| #12 | `phase-0/fix-bootstrap-archive-paths` | Hardening ekstraksi arsip bootstrap dan symlink manifest | Draft; CI lulus. Kompatibilitas arsip Termux dan instalasi pada perangkat nyata belum diverifikasi. |
| #13 | `phase-0/fix-gallery-refresh-error-state` | Menjaga data Gallery terakhir dan menampilkan error/retry saat refresh gagal | Draft; CI lulus. Belum ada bukti MediaStore/perangkat fisik. |
| #14 | `phase-0/fix-chat-session-mutation-lifecycle` | Mutasi sesi chat fail-safe, rename/delete, dan stale-load guard | Draft; CI lulus pada head yang tercatat. Pemulihan setelah restart perangkat belum diterima. |
| #15 | `phase-0/accelerated-closeout-2026-12-08` | Batch AUD-129 (session tombstones) + AUD-131 (canonical media path) dan peta branch | 54 ahead / 0 behind. Exact-head CI run 48024146701 completed SUCCESS; Python/Node tests and Android Kotlin compile pass. Still source-level only; physical-device acceptance remains open. |

## Kandidat lama yang harus direkonsiliasi

| Branch | Isi / relasi | Keputusan |
|---|---|---|
| `phase-0/fix-project-json-fail-closed` (PR #3) | Workspace/project persistence, render artifact isolation, runtime contracts | Divergen 76 ahead / 53 behind. Jangan merge; port perubahan unik satu per satu ke baseline terbaru. |
| `phase-0/remediate-aud-121` (PR #4) | Usage ledger persistence | Divergen 3 ahead / 24 behind. Port terisolasi dan jalankan ulang tes. |
| `phase-0/remediate-aud-054` (PR #5) | Session deletion contract | Divergen 2 ahead / 24 behind. Bandingkan dengan kandidat AUD-129 terbaru; hindari duplikasi. |
| `phase-0/remediate-aud-053` (PR #6) | Chat history persistence | Divergen 2 ahead / 24 behind. Port terisolasi; jangan merge wholesale. |
| `phase-0/remediate-aud-122` (PR #7) | Multimodal attachment handling | Divergen 6 ahead / 24 behind. Port terisolasi dan jalankan ulang tes. |
| `phase-0/remediate-aud-123-validation` (PR #8) | Render output validation | Divergen 5 ahead / 24 behind. Port terisolasi; jangan merge wholesale. |
| `phase-0/remediate-aud-128-quota-fail-closed` (PR #9) | Provider quota fail-closed routing | 8 ahead / 0 behind. Candidate terpisah, CI sebelumnya lulus; perlu review dan live provider/quota verification tetap terbuka. |
| `phase-0/remediate-aud-131-canonical-media-path` (PR #10) | Modul canonical media path dan tes awal | PR #10 ditutup sebagai superseded oleh PR #15; jangan merge branch terpisah. |
| `phase-0/remediate-aud-131-media-realpath` | Percobaan lama tanpa perubahan unik dibanding baseline (0 ahead / 5 behind pada pemeriksaan terakhir) | Tidak digunakan. Aman dipertimbangkan untuk dihapus setelah memastikan tidak ada automation yang merujuknya. |

## Branch audit / dokumentasi yang ditahan

| Branch | Isi / kondisi | Keputusan |
|---|---|---|
| `phase-0/audit-progress` | Laporan audit dan bukti yang belum seluruhnya dipindahkan; 114 ahead / 103 behind | Arsip bukti saja; jangan dijadikan basis implementasi. Migrasikan bukti unik sebelum dihapus. |
| `docs/content-studio-roadmap` | Roadmap dan laporan audit; 89 ahead / 118 behind | Dokumentasi historis divergen. Sinkronkan dokumen yang masih berlaku ke `main`, lalu arsipkan. |
| `audit/core-reliability-2026-12` | Snapshot audit dan perubahan reliabilitas besar; 256 ahead / 194 behind | Ditahan; audit perubahan unik sebelum keputusan penghapusan. |
| `audit/quality-validation` | Snapshot quality gate dan tes; 30 ahead / 194 behind | Ditahan; deduplikasi tes dan periksa dependensi sebelum penghapusan. |
| `audit/security-workspace-provider-fixes` (PR #2) | Kandidat keamanan/workspace/provider; 120 ahead / 194 behind | Draft lama, divergen; jangan merge wholesale. |
| `codex/security-hardening` (PR #1) | Kandidat security hardening; 274 ahead / 194 behind | Draft lama, divergen; jangan merge wholesale. |
| `codex/stabilization-audit` | Snapshot stabilisasi/audit; 287 ahead / 194 behind | Referensi historis saja; jangan dijadikan baseline. |
| `phase-1/security-data-integrity` | Kandidat pekerjaan fase berikutnya; 62 ahead / 103 behind | Karantina. Jangan lanjutkan atau merge sebelum Fase 0 diterima dan pengguna mengotorisasi Fase 1. |

## Pembersihan branch

Tidak ada branch aktif PR yang dihapus. Branch divergen yang masih menyimpan perubahan unik dipertahankan sampai perubahan tersebut diinventarisasi dan dipindahkan atau dinyatakan tidak diperlukan. Branch tanpa commit unik dan tanpa referensi PR/automation dapat dihapus setelah pemeriksaan akhir.

## Gerbang penerimaan Fase 0

- [ ] Audit UI → API/Bridge → engine/provider → artifact → persistence lengkap.
- [ ] Perbaikan P0/P1 terintegrasi ke `main`, bukan hanya berada di branch draft.
- [ ] Tes regresi deterministik berjalan pada exact head.
- [ ] Provider gratis, quota/fallback, kegagalan jaringan, dan penyimpanan key diverifikasi.
- [ ] Alur produksi lengkap dari input sampai video final diuji.
- [ ] FFmpeg dan FFprobe diuji pada Android fisik.
- [ ] Gallery/MediaStore dan pemulihan setelah restart diuji pada Android fisik.
- [ ] Tidak ada blocker kritis terbuka; backlog dan keputusan fase berikutnya disetujui.

**Status saat ini:** Fase 0 tetap 84/100. Fase 1 belum dimulai. Build APK bukan acceptance gate dan tetap ditunda.


## Phase 0 stacked remediation PRs — 2026-12-08

The following candidate PRs are deliberately stacked. They are all OPEN/DRAFT and none is merged to `main`. Merge/rebase order is strict; do not merge a downstream PR before its base branch is integrated.

| PR | Branch | Base | Scope | Exact head |
|---|---|---|---|---|
| #16 | `phase-0/fix-session-process-termination-wait` | `phase-0/accelerated-closeout-2026-12-08` (#15) | AUD-129 process termination; AUD-131 pinned media access | `22b5016` |
| #17 | `phase-0/fix-gallery-stale-state` | PR #16 branch | AUD-130 Gallery stale-state/error/retry | `3c384cd` |
| #18 | `phase-0/fix-bootstrap-zip-slip` | PR #17 branch | AUD-125 ZIP Slip + JUnit test harness | `9ef62ec` |
| #19 | `phase-0/fix-bridge-startup-race` | PR #18 branch | AUD-126 serialized Bridge lifecycle + generation guard | `3efc938` |
| #20 | `phase-0/fix-multimodal-attachment-contract` | PR #19 branch | AUD-122 multimodal attachment fail-closed | `b5b0598` |
| #21 | `phase-0/fix-render-delete-race` | PR #20 branch | AUD-124 render/delete/create race guard | `8860f72` |

All exact heads above have passing Engine Tests at the recorded checkpoints, including Android Kotlin compile and Android JVM unit tests for PRs #18–#21. Passing CI is not Android device acceptance. Keep PRs as DRAFT until code review, dependency order, and remaining runtime acceptance are complete. Do not delete these branches while the stack is open.


## Phase 0 remediation stack update — 2026-12-08 (PR #22–#24)
| PR | Branch | Base | Scope | Exact head / CI |
|---|---|---|---|---|
| #22 | `phase-0/fix-render-job-durability` | #21 | Render job persistence/recovery, cancellation, FFprobe validation | `0ab62fe` — Engine Tests SUCCESS, Kotlin + JVM tests PASS |
| #23 | `phase-0/fix-quota-ledger-fail-closed` | #22 | AUD-128 quota ledger fail-closed and provider fallback | `ec1aaef` — 76 Python + 37 Node, Kotlin + JVM tests PASS |
| #24 | `phase-0/fix-media-stream-fd-reopen` | #23 | AUD-131 pinned-FD Gallery streaming and byte-range fix | `263a513` — 76 Python + 37 Node PASS; Kotlin/JVM still running at update |

Stack order is #15 → #16 → #17 → #18 → #19 → #20 → #21 → #22 → #23 → #24. These remain DRAFT and none is merged. Never merge a downstream branch before integrating its base. CI success is not Android device acceptance. Phase 0 remains 84%; no APK packaging.


PR #24 exact-head CI is now fully green: run 48042494355, 76 Python + 37 Node tests, JS syntax/auth contract, Kotlin compile and Android JVM tests. PR remains DRAFT and stacked; device-level Gallery/media acceptance remains outstanding.


| #25 | `phase-0/fix-gallery-scan-fail-closed` | #24 | AUD-130 fail-closed Gallery scan and explicit HTTP 503 on scan failure | `908ac6c` — Engine Tests SUCCESS: Python 76, Node 40, Kotlin + JVM PASS |

| #26 | `phase-0/fix-render-process-group-cancel` | #25 | Render cancellation signals detached process group incl descendants | `72b3a4a` — Engine Tests SUCCESS: Python 76, Node 41, Kotlin + JVM PASS |
| #27 | `phase-0/fix-session-history-atomic-save` | #26 | AUD-53 atomic history persistence and fail-closed chat | `969ad53` — Engine Tests SUCCESS: Python 76, Node 45, Kotlin + JVM PASS |
| #28 | `phase-0/fix-provider-capability-evidence` | #27 | AUD-100 capability evidence + AUD-116 free-price consistency | `ea68570` — CI pending |

Current dependency order extends #15 → #16 → #17 → #18 → #19 → #20 → #21 → #22 → #23 → #24 → #25 → #26 → #27 → #28. All remain Draft; no branch is to be merged out of order.


## Consolidation checkpoint — 2026-12-08 (PR #30 and #31)

- PR #30 merged to `main` as `ba8096682d393be0df7e4dc2f581ba58522c5e00`: canonical media path validation, descriptor-pinned Gallery reads/thumbnails, descriptor-relative deletion. Exact-head CI: 49 Python, 9 Node, Kotlin compile PASS.
- PR #31 merged to `main` as `0170ffe356a6d77b9b92f3dfa47aaf6cf51a08cc`. Its exact candidate head `882cebadba78562c3a68e825508533101878634d` was 34 commits ahead / 0 behind main and covered the cumulative Phase 0 reliability stack. Exact-head Engine Tests run `48085882937` SUCCESS: 114 Python tests, 62 Node tests, Kotlin compile and Android JVM unit tests PASS.
- The old stacked remediation PRs #15–#29 and overlapping older PRs #3–#5, #7–#9, #13 are closed as superseded. Their remote branches are retained as audit history; they have NOT been deleted.
- Still open because they contain distinct work not included in #31: PR #6 (engine/operator chat history persistence), PR #11 (physical Android test lane), PR #12 (BootstrapInstaller path hardening), PR #14 (ChatController session mutation). Broad legacy drafts #1/#2 remain quarantined for diff inventory; do not merge wholesale.
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. The consolidation is a source-code integration milestone, not proof of full product readiness.
- Remaining acceptance blockers: integrate/reconcile the distinct PR #6/#12/#14 work; verify live free-provider behavior; run full project → AI → render → Gallery → restart E2E; run real Android FFmpeg/FFprobe, Gallery/MediaStore and restart tests on a physical device. Do not infer these from CI.
- APK packaging remains deferred. No branch deletion is authorized until unique changes and automation references are checked.


## Residual consolidation checkpoint — 2026-12-08 (PR #32)

- PR #32 merged to main as 8e18d15964ce7f3e299204f5a1ecd7acc85a190c. It integrated AUD-053 atomic chat history persistence, AUD-125 bootstrap ZIP/SYMLINKS path checks, and AUD-132 ChatController fail-safe session mutation/load generation.
- Exact-head Engine Tests run 48087459031 SUCCESS: 116 Python tests, 62 Node tests, Kotlin compile, and Android JVM unit tests PASS.
- PRs #6, #12, and #14 are closed as superseded by PR #32. PRs #1 and #2 are closed as quarantined legacy drafts; their branches are NOT merged and contain unique historical changes that require separate inventory before reuse.
- PRs #3–#5, #7–#9, #13, and #15–#29 are closed as superseded by the consolidated baseline. PR #30, #31, and #32 are merged.
- PR #11 is the only retained open product-validation PR: Firebase Test Lab/USB physical Android acceptance lane. It still requires its Firebase QA project secrets/variables and an actual run; no device result is claimed.
- Branch cleanup is partial: obsolete PRs are closed, but remote branch refs remain as historical evidence. Do not delete the quarantined #1/#2 refs or audit/docs branches until unique contents and automation references have been reviewed.

## Phase 0 closeout — measurable acceptance still required

Code-level consolidation and CI gates are green. Phase 0 remains IN PROGRESS / NOT ACCEPTED until all applicable acceptance evidence is attached:

1. On a real supported ARM64 Android device, bootstrap installs from the bundled Termux archive; the real SYMLINKS.txt manifest is compatible and no extraction escapes staging.
2. The on-device Bridge starts once and reports healthy; concurrent start/stop and app resume do not leave duplicate processes or stale ports.
3. Execute FFmpeg video encoding and FFprobe inspection on-device; record command exit status, output file size, codec/streams, dimensions, and duration. No fake binary.
4. Execute the complete project → prompt/AI → scene/asset → render → validated final output → Gallery workflow; each failed stage must surface an error rather than success/empty output.
5. Confirm Gallery/MediaStore visibility, byte-range playback where applicable, delete/refresh behavior, and preservation of the last-known-good view after a refresh error.
6. Force-stop/restart the app and Bridge; verify chat history, project metadata, render job/result, and Gallery state recover without resurrecting deleted sessions or losing completed output.
7. Verify at least one current zero-cost provider end-to-end with actual provider response and quota/fallback evidence; do not infer free behavior solely from model catalogue labels or mocks.
8. Run the existing regression suites on the final main HEAD and record exact SHA + CI result. Keep APK packaging separate from these product acceptance gates.

Evidence for items 1–7 must come from the configured PR #11 real-device lane or a documented local USB test. Deterministic CI tests do not satisfy these device/live gates.

 
### 2026-12-08 — PR #33–#36 integrated
- PR #33 merged `f8cf8a02f99719362589ffbba3b4a56cc4a26912`: manual physical Android acceptance workflow and instrumentation for runtime/bootstrap, FFmpeg/FFprobe, Gallery and process restart; normal CI compiles instrumentation sources without packaging APKs. The real device matrix remains NOT RUN.
- PR #34 merged `4471bb51ebee72a3a69b663ef35a1059742acdce`: renderer input/output canonical containment, SSRF protection and pinned IP for Python-owned urllib fetches, isolated downloads and size/time caps, FFprobe stream-required media QA, and active PREFIX binary resolution. Limitation retained: yt-dlp's own internal extractor/segment network requests are not fully sandboxed by the custom pinned transport.
- PR #35 merged `357b328d594f1261d925ed4d0aee374ea3a7d078`: Gemini usage key sent in header, same-origin HTTPS catalog redirects, and explicit provider config persistence failure.
- PR #36 merged `980e02f47e933d3986ea29ff6d12c021153011ef`: Android UI only activates backend-confirmed explicitly-free models; fail-visible provider state save; API-key input retained on failure; Android cleartext allowed only to Bridge loopback; API key/settings JSON/OAuth code sent to Python stdin rather than argv.
- Exact-head run #36 `48108379573`: 148 Python and 64 Node tests passed; bootstrap shell syntax, Android Kotlin compile, Android JVM tests, and instrumentation-source compilation all passed. No APK packaged.
- Merge commit main CI run `48108926315` is queued at this checkpoint. Do not report post-merge CI completed until checked.
- No open PR remains. Superseded PRs closed; legacy PR #1/#2 remain quarantined without bulk merge. Historical branch refs retained, not deleted.

### Phase 0 remains IN PROGRESS — product acceptance blockers
The source-code/CI consolidation has moved forward, but Phase 0 is NOT ACCEPTED. The historical 84/100 is an audit-document score, not product readiness. Real-device/live-service acceptance still required:
- physical Android matrix via PR #33 or local USB, with retained logs/video;
- actual Termux bootstrap/SYMLINKS compatibility and Bridge startup;
- real device FFmpeg encode/FFprobe inspection;
- full UI-driven project → live AI/provider → scenes/assets → render → output → Gallery flow;
- Gallery/MediaStore and app/Bridge force-stop/restart recovery;
- live zero-cost provider proof, including zero input/output pricing and quota/fallback behavior.
- final CI rerun against the post-merge main SHA after run `48108926315` completes.

No release APK was built. Normal CI compiles instrumentation sources without packaging APKs. Manual device QA packages debug-only APKs as an explicit test input; this does not count as a release build or product readiness. Phase 1 remains unauthorized / NOT STARTED.


### Addendum — post-merge main CI completed (2026-12-08)
- Engine Tests run `48108926315` completed **SUCCESS** on main merge commit `980e02f47e933d3986ea29ff6d12c021153011ef`.
- Python: **148/148 tests PASS**; Node: **64/64 tests PASS**; bootstrap downloader shell syntax PASS; Android Kotlin compile PASS; Android JVM unit tests PASS; Android instrumentation-source compile PASS.
- Normal CI did not package any APK. The physical-device matrix, live provider validation, full UI-to-final-video E2E and Gallery/MediaStore/restart acceptance remain NOT RUN.


### 2026-12-08 — PR #37 bootstrap symlink target confinement merged
- PR #37 merged to main as `07f8fc71a784058044f9cd818ef11f1e8db77848`.
- BootstrapInstaller now validates each SYMLINKS.txt target before recording and immediately before creation: relative paths must resolve within staging; absolute paths must remain inside the final app-private PREFIX. Legitimate internal relative targets remain supported.
- Symlink creation is verified with `Os.readlink()` against the exact target. This avoids following an absolute link whose target is deliberately located in the final prefix before the staging directory is promoted.
- Exact candidate head `d40a50fe193d3ad6f21217760fe2fb4cb5c54bbc`, Engine Tests run `48110428822` SUCCESS: 148 Python, 64 Node, bootstrap shell syntax, Kotlin compile, Android JVM unit tests and instrumentation-source compile passed.
- Main post-merge Engine Tests run `48111163763` is IN_PROGRESS at this checkpoint; record its result after completion.
- The real Termux ARM64 archive and real SYMLINKS.txt manifest have not been installed/tested on a physical device. This remains an explicit PR #33 acceptance gate.
- PR #37 is merged. No open PRs remain at this checkpoint. No APK was packaged.


### Addendum — post-merge PR #37 CI completed (2026-12-08)
- Engine Tests run `48111163763` completed **SUCCESS** on main merge commit `07f8fc71a784058044f9cd818ef11f1e8db77848`.
- Python: **148/148 tests PASS**; Node: **64/64 tests PASS**; bootstrap downloader shell syntax PASS; Android Kotlin compile PASS; Android JVM unit tests PASS; instrumentation-source compile PASS.
- Normal CI did not package an APK. Physical device/Termux manifest, live provider and full workflow acceptance remain open.


### 2026-12-08 — Branch/PR consolidation verification after PR #37
- Current repository branch inventory: 45 refs total (44 non-main refs, including the roadmap docs branch); no open PRs were returned by the GitHub PR inventory.
- PR #30–#37 are merged to main. PR #11 is closed as superseded by PR #33. PR #1/#2 are closed as quarantined without wholesale merge. Other old PRs are closed/superseded.
- Compared 43 non-main/non-roadmap refs against main. The legacy remediation/audit refs are predominantly diverged, with some carrying 100–287 unique commits and 57–251 commits behind main; a few are already behind-only. Do not merge these refs wholesale.
- Remote branch refs were not deleted. The available GitHub connector exposes branch search/compare but no branch-delete operation. README.md now records this honestly and designates main as the only product baseline. Final deletion requires an authorized GitHub UI/API action after archive/retention review.
- PR #37 post-merge Engine Tests run 48111163763 SUCCESS on main@07f8fc71a784058044f9cd818ef11f1e8db77848: Python 148/148, Node 64/64, bootstrap shell syntax, Kotlin compile, Android JVM tests, and Android instrumentation-source compilation PASS. No APK packaging occurred. Later main commits in this checkpoint are documentation-only.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. Historical 84/100 is the audit deliverable score, not product readiness. Real device/Termux SYMLINKS manifest, loopback Bridge, on-device FFmpeg/FFprobe, UI-driven production E2E, Gallery/MediaStore/restart, and live zero-cost provider acceptance remain unproven.
- The PR #33 Firebase Test Lab workflow exists but has not been dispatched. Repository secret FIREBASE_SERVICE_ACCOUNT_JSON and variable FIREBASE_PROJECT_ID must be configured by the repository owner; credentials must not be sent in chat. The workflow's debug APK is QA input only, not release packaging.
- No further broad audit or overlapping remediation branch should be opened. Next work must execute the existing physical-device lane when repository credentials are configured, or use a documented local USB run; fix only failures reproduced by that acceptance run. Phase 1 remains unauthorized.
