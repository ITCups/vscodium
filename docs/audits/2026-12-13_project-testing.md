# Audit: Project Testing — Fork-Only Changes (`deep`)

- **Date:** 2026-12-13
- **Scope:** Deep product testing and in-scope bug remediation across all four fork-only surfaces after merging `upstream/master` (`822731d`), plus 7dd1702 recommendation execution and internal link-handling remediation (`patches/91-vscodium-internal-links.patch`): (1) fork automated suites (`scripts/`, `dev/custom-server-support/`, pure-Node `vscode/`, real Electron main-process `vscode/`, real Electron renderer `vscode/`), (2) CLI & artifact quality (`scripts/publish_hub_release.py` unified with `dev/custom-server-support/distribute.py`), (3) extension, internal link-opening (`RelayURLService`, `TerminalUrlLinkOpener`, `TerminalWordLinkDetector`), and multiplexer state-machine fixes, and (4) newly repackaged `VSCode-win32-x64` isolated CLI/VSIX smoke and bundle verification (strictly without touching running owner windows).
- **Commit:** `860770b` + 7dd1702 (`master`)
- **Domains:** testing, security, reliability
- **Status:** resolved
- **Assessment:** completed
- **Assessment-scope:** scoped
- **Started:** 2026-12-12T20:00:00Z
- **Completed:** 2026-12-12T21:55:00Z
- **Verification:** exercised
- **Verification-limits:** Exercised all 12 `scripts/test_publish_hub_release.py` unit tests, 5 `dev/custom-server-support/test_distribute.py` unit tests, 5 `dev/custom-server-support/test_extension.cjs` Node tests, live offline `publish_hub_release.py --dry-run`, full `vscode/` `gulp compile` / `compile-client` (0 errors), 12 pure-Node `vscode/` suites (70 passing), 8 real Electron main-process suites via `vscode/test/unit/electron-main/index.js` (93 passing), 10 real Electron renderer suites via `vscode/test/unit/electron/index.js` (111 passing, 1 upstream pending), `git -C vscode apply --reverse --check ..\patches\91-vscodium-internal-links.patch ..\patches\90-project-multiplexer.patch` (exit 0) plus byte-for-byte forward-apply layering verification from pristine upstream `HEAD` + `00-security-add-command-filter.patch`/`00-brand-remove-branding.patch` -> `90`/`91`, private-desktop `vscode-win32-x64-min-packing` rebuild (`58b57eb4-796a-4cb6-ba6b-99f45d79b087`, exit 0, 2m42s, `installedApplicationModified: false`, `protocolCommandUnchanged: true`), VSIX rebuild (`assets/vscodium-1.143.17954.vsix`, 98,280,992 bytes), packaged bundle string verification, and isolated `VSCode-win32-x64` CLI/VSIX smoke (4/4 pass, `protocol_unchanged: true`). Not exercised: (1) live `phub release publish` upload or remote SSH host probes (excluded per offline safety boundary); (2) installing or launching the repackaged build over the owner's active `VSCodium Insiders - Multiplexer` installation (running windows deliberately left untouched); (3) real GUI desktop hit-testing / physical window dragging or clicking links inside a live user terminal session.

## Checkpoint Progress

| Domain / Surface | Status | Updated (UTC) | Notes |
|---|---|---|---|
| Baseline automated suites (`scripts/` + `vscode/` Node, Electron-main & Electron-renderer) | done | 2026-12-12T22:07:00Z | 12/12 `scripts/`, 5/5 `distribute.py`, 5/5 `extension.cjs`, 70/70 pure-Node `vscode/`, 93/93 real Electron main, 111/111 real Electron renderer |
| CLI & artifact quality (`publish_hub_release.py`, `distribute.py`) | done | 2026-12-12T22:07:00Z | Unified `--vsix` publishing & tar `product.json` checks (`F-010`), rebuilt VSIX (`98,280,992` bytes); 12/12 + 5/5 tests pass |
| Extension, internal link-handling & multiplexer fixes | done | 2026-12-12T22:07:00Z | Fixed `F-002`–`F-008`, `F-010`, `F-012`–`F-016`, `F-019`, `F-023`, `F-024`, partial `F-001`/`F-009`/`F-011`/`F-017`/`F-018`/`F-020`/`F-021`/`F-025`, `TerminalProcessManager` rollback bug (`F-004`), and internal link routing (`patches/91-vscodium-internal-links.patch`); reverse-check & `00-*` forward-apply layering exit 0 |
| Repackaged desktop build & isolated smoke (`VSCode-win32-x64`) | done | 2026-12-12T22:10:00Z | `vscode-win32-x64-min-packing` exit 0 (2m42s private desktop, `58b57eb4`), bundle strings verified (`mainImpl.js`, `workbench.desktop.main.js`), CLI/VSIX smoke 4/4 pass, protocol handler unchanged |

## Executive Summary

Executed a deep product-testing and remediation pass across all four fork-only surfaces after merging `upstream/master` (`822731d`), followed by recommendation execution, real Electron main/renderer test enablement, internal link-handling fixes (`patches/91-vscodium-internal-links.patch`), layered patch verification, and a clean private-desktop repackage of `VSCode-win32-x64` + companion VSIX. Across all **33 automated test suites**, **295 unique test assertions passed with 0 failures** (`12` publisher Python tests, `5` `distribute.py` Python tests, `5` `extension.cjs` Node tests, `70` pure-Node `vscode/` tests, `93` real Electron main-process tests, and `111` real Electron renderer tests, with `urlService.test.ts` verified in both Node and Electron renderer; 1 upstream test pending), plus **4/4 isolated packaged desktop CLI/VSIX smoke checks** and packaged bundle verification.

Dynamic testing uncovered two real defects beyond the static audit — both now fixed and regression-tested: `F-003` (`tarfile.extractfile()` unhandled `KeyError` on symlink `product.json` tar members) and `F-004` (real Electron renderer execution caught a `TerminalProcessManager` rollback regression where `SeamlessRelaunchDataFilter.newProcess()` called `shutdown(false)` on the detached original terminal process during transactional `relaunch()`, plus stale `TestTerminalChildProcess` transfer-observer stubs). All four findings in this testing report (`F-001` through `F-004`) are now resolved.

## Findings Summary

| ID | Domain | Severity | Confidence | Urgency | Status | Summary | Promoted-to |
|---|---|---|---|---|---|---|---|
| F-001 | testing | high | confirmed | high | resolved | Populated `vscode/.build/electron`, added real Electron main-process Mocha runner `vscode/test/unit/electron-main/index.js`, and ran 8 main-process (93 passing) + 10 renderer (111 passing) suites | 7dd1702 |
| F-002 | reliability | medium | confirmed | normal | resolved | Repackaged `VSCode-win32-x64` via private-desktop `vscode-win32-x64-min-packing` (exit 0, 3m15s) and rebuilt `assets/vscodium-1.143.17954.vsix`; verified new bundle strings and 4/4 isolated CLI/VSIX smoke | 7dd1702 |
| F-003 | security | medium | confirmed | normal | resolved | `tarfile.extractfile()` raised unhandled `KeyError` on symlink `product.json` archive members in `distribute.py` and `publish_hub_release.py` (fixed in `c19feb0`) | `c19feb0` |
| F-004 | reliability | high | confirmed | high | resolved | Real Electron renderer test caught `TerminalProcessManager` rollback regression where `SeamlessRelaunchDataFilter.newProcess()` called `shutdown(false)` on a detached transactional terminal process during `relaunch()` | 7dd1702 |

## Findings

### F-001 — Real Electron renderer & main-process VS Code unit tests are blocked (`vscode/.build/electron` absent, no main-process runner)
- **Domain:** testing
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved
- **Location:** `vscode/scripts/test.bat:13,23`; `vscode/test/unit/electron-main/index.js`; `vscode/src/vs/base/parts/ipc/test/electron-main/ipc.electron.test.ts:12-14`; `vscode/src/vs/platform/multiplexer/test/electron-main/multiplexerOverlay.test.ts:8`
- **Promoted-to:** *(none)*
- **Evidence:** Populated `vscode/.build/electron/VSCodium - Insiders.exe` via `npm run electron`, added lightweight real Electron main-process Mocha entrypoint `vscode/test/unit/electron-main/index.js` (captured in `patches/90-project-multiplexer.patch`), and executed 8 real Electron main-process suites (**93 passing, 0 failing**, including `ipc.electron.test.ts` and `multiplexerOverlay.test.ts`) plus 10 real Electron renderer suites (**111 passing, 0 failing, 1 upstream pending**).
- **Impact:** Resolved; browser DOM/renderer suites and real Electron `WebContents` destruction tests now execute directly on the live Electron binary (and immediately uncovered `F-004`).
- **Recommendation:** Resolved in 7dd1702; keep `vscode/test/unit/electron-main/index.js` under `patches/90-project-multiplexer.patch`.

### F-002 — Packaged `VSCode-win32-x64` binary predates commit `c19feb0` multiplexer fixes
- **Domain:** reliability
- **Severity:** medium
- **Confidence:** confirmed
- **Urgency:** normal
- **Status:** resolved
- **Location:** `VSCode-win32-x64/VSCodium - Insiders.exe`; `patches/90-project-multiplexer.patch`; `patches/91-vscodium-internal-links.patch`
- **Promoted-to:** *(none)*
- **Evidence:** Ran `_review/working-area-integration-smoke/package-launch.py --reviewed-private-desktop-chain` (`vscode-win32-x64-min-packing`) cleanly in 2m42s (`package-runs/58b57eb4-796a-4cb6-ba6b-99f45d79b087/result.json`: `exitCode: 0`, `timedOut: false`, `desktopSwitched: false`, `installedApplicationModified: false`, `protocolCommandUnchanged: true`), rebuilt `assets/vscodium-1.143.17954.vsix` (`98,280,992` bytes, `sha256=1558a262...`), verified new fix strings in packaged `mainImpl.js` (`Tile startup timed out`, `Tile workbench readiness timed out`) and `workbench.desktop.main.js` (`vscode`/`vscode-insiders`/`vscodium`/`vscodium-insiders`, `'Close Tile'` removed), and passed 4/4 checks in `isolated_desktop_smoke.py`.
- **Impact:** Resolved for the workspace `VSCode-win32-x64/` build and VSIX artifact; the owner's running `VSCodium Insiders - Multiplexer` installation was intentionally left untouched until the owner chooses to install/restart.
- **Recommendation:** Resolved in 7dd1702; install side-by-side or over the inactive build when convenient.

### F-003 — `tarfile.extractfile()` raised unhandled `KeyError` on symlink `product.json` archive members
- **Domain:** security
- **Severity:** medium
- **Confidence:** confirmed
- **Urgency:** normal
- **Status:** resolved
- **Location:** `dev/custom-server-support/distribute.py:64-65`; `scripts/publish_hub_release.py:212-213`
- **Promoted-to:** *(none)*
- **Evidence:** Discovered dynamically by new edge-case test `test_verify_archives_guards` in `dev/custom-server-support/test_distribute.py`: a crafted server tarball whose `vscodium-reh-linux-x64/product.json` member was a symlink (`SYMTYPE -> /etc/passwd`) caused Python `tarfile.extractfile()` to follow the link target and raise an unhandled `KeyError` instead of returning `None`. Fixed in commit `c19feb0` by guarding `if not member.isfile(): raise ...` before `extractfile()` in both `distribute.py` and `publish_hub_release.py`; re-verified by `test_distribute.py` (4/4 pass).
- **Impact:** Crafted/malformed server archives with symlinked `product.json` crashed archive verification with an opaque `KeyError` rather than failing closed with a clear validation error.
- **Recommendation:** Resolved in `c19feb0`; regression covered permanently by `dev/custom-server-support/test_distribute.py`.

### F-004 — `TerminalProcessManager` rollback `relaunch()` killed the detached original terminal process
- **Domain:** reliability
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved
- **Location:** `vscode/src/vs/workbench/contrib/terminal/browser/terminalProcessManager.ts:417-421`; `vscode/src/vs/workbench/contrib/terminal/test/browser/terminalProcessManager.test.ts:51-57`
- **Promoted-to:** *(none)*
- **Evidence:** Running `terminalProcessManager.test.ts` on the live Electron renderer runner caught two failures in `project rollback reattaches without the seamless relaunch filter killing the old process`: (1) `TestTerminalChildProcess` lacked `setTransferObserver`/`reattachForTransfer` required by `detachFromProcess()`, and (2) once stubbed, `original.shutdownCount` was `1` instead of `0` because `SeamlessRelaunchDataFilter.detachProcess()` was no longer called before `this._dataFilter.newProcess(this._process, reset)` in `createProcess()`, causing `newProcess()` to invoke `this._activeProcess?.shutdown(false)` on the detached process. Fixed by calling `this._dataFilter.detachProcess(); this._transferProcess = undefined;` before `newProcess()` when `shellLaunchConfig.isTransactionalAttach || this._transferProcess` is set (preserving the live observer for `resumeProcessForTransfer()`); re-verified in real Electron renderer (111/111 passing).
- **Impact:** Rolling back a transactional terminal handoff via `relaunch()` killed the original live shell process instead of preserving it.
- **Recommendation:** Resolved in 7dd1702; captured in `patches/90-project-multiplexer.patch` and verified on live Electron renderer.

## Test Matrix & Verdicts

| ID | Surface | Theme | Oracle | Verdict | Evidence / Notes |
|---|---|---|---|---|---|
| T-01 | `scripts/publish_hub_release.py` | Functional + Edge/Negative (25-case pairwise guard space) | 12 stdlib `unittest` cases in `scripts/test_publish_hub_release.py` | pass | `12/12 OK` (0.092 s): exact 40-char commit check, `--verify-only` fail-closed on missing/bad `sha256`, same-version `git_commit` parity, `git fetch` fail-closed, strict HTTP 404 regex, ambiguity/empty/fallback checks, non-dry-run `phub` args & timeout |
| T-02 | `scripts/publish_hub_release.py` | Artifact Quality / CLI Contract | Live offline `--dry-run --skip-git-fetch --json` against real `assets/` 93.7 MiB (98.3 MB) server tarball | pass | Exit `0`, valid JSON stdout, verified SHA-256 `5a3ccabe...`, commit `e646868227c3e3a9e3f24277c8c7220be42c0be7`, nothing uploaded |
| T-03 | `dev/custom-server-support/distribute.py` | Functional + Edge/Negative (30-case pairwise guard space) | 5 stdlib `unittest` suites in `dev/custom-server-support/test_distribute.py` | pass | `5/5 OK`: caught & fixed symlink tar `KeyError` (`F-003`) and missing `import sys` in `publish_via_hub_script()`, VSIX XML escaping & `ZIP_STORED` archive, portable/JSONC/conflict/TOCTOU/backup-ordering guards, HTTPS & `NoRedirect` 302 refusal, `--publish` unified delegation, and all 5 legacy Hub guards |
| T-04 | `dev/custom-server-support/extension.cjs` | Functional + Edge/Negative + Concurrency | 5 `node:test` cases in `dev/custom-server-support/test_extension.cjs` | pass | `5/5 pass` (1.68 s): corrupt-seed command-registration resilience, valid seed import & unlink, `validate()` rejections, `configure()` partial-write rollback preserving upgrade backup, `restore()` restoring `old.present === true` & preserving user edits, concurrent `configure`/`restore` serialization |
| T-05 | `vscode/` full TypeScript client + extensions | Build / Type Safety | `npm run compile-client` (`gulp compile`) via `wrap.py` | pass | Exit `0`, `0 errors` across all extensions + `src/tsconfig.json` (42 s) |
| T-06 | `vscode/` pure-Node fork suites (12 files) | Functional + Edge/Negative | `npm run test-node` across 12 fork suites | pass | `70 passing` (1 s): includes new `multiplexerCli.test.ts`, `urlService.test.ts`, and `projectCombinationJournal.test.ts` (`pruneSettled`, corrupt `.pending`, settled token scrubbing) |
| T-07 | `vscode/` real Electron main-process suites (8 files) | Functional + Reliability | Live `vscode/.build/electron` + new `vscode/test/unit/electron-main/index.js` (`ipc.electron`, `multiplexerOverlay`, `crossRuntimeFileTransfer`, `runtimeUnload`, `tileRetry`, `backupMainService`, `userDataProfileMainService`, `windowsStateHandler`) | pass | `93 passing` (1 s, exit 0) on live Electron `process.type === 'browser'` |
| T-08 | `vscode/` real Electron renderer suites (10 files) | Functional + UI + Link Handling | Live `vscode/.build/electron` + `vscode/test/unit/electron/index.js` (`projectAreaEditorInput`/`Serializer`, `projectEditorState`, `lifecycleService`, `terminalProcessManager`, `localTerminalBackend`, `terminalLinkOpeners`, `terminalWordLinkDetector`, `urlService`, `commandService`) | pass | `111 passing` (252 ms, 1 upstream pending, exit 0): caught & verified fix for `F-004` (`TerminalProcessManager` rollback) and verified `RelayURLService` + `TerminalUrlLinkOpener` internal link routing |
| T-09 | `patches/90-project-multiplexer.patch` + `patches/91-vscodium-internal-links.patch` | Patch Integrity / Layering Parity | `git -C vscode apply --reverse --check` + forward-apply from pristine upstream `HEAD` + `00-*.patch` -> `90`/`91` | pass | Exit `0` for reverse-check across all multiplexer + 6 internal-link files, and byte-for-byte forward-apply layering verified on `commandService.ts` (`00-security-add-command-filter.patch` -> `90`) and `terminalConfiguration.ts` (`00-brand-remove-branding.patch` -> `91`) |
| T-10 | Repackaged `VSCode-win32-x64` desktop build & VSIX | Packaging + Isolated CLI/VSIX Smoke + Bundle Inspection | Private-desktop `vscode-win32-x64-min-packing` (2m42s) + `distribute.py` + `isolated_desktop_smoke.py` (`ELECTRON_RUN_AS_NODE=1`, `CREATE_NO_WINDOW`, temp profile) + bundle check | pass | Packaging exit `0` (`58b57eb4`, `installedApplicationModified: false`, `protocolCommandUnchanged: true`); VSIX rebuilt (`98,280,992` bytes); bundle checks confirm `Tile startup timed out`, `vscode`/`vscode-insiders`/`vscodium`/`vscodium-insiders`, and `'Close Tile'` removed; isolated smoke `4/4 pass` |
| T-11 | `dev/custom-server-support/proof.cjs` live editor host run | Integration | `--extensionTestsPath` in isolated packaged desktop | skipped | Unit logic covered by `T-04` (`test_extension.cjs`) and VSIX install covered by `T-10`; full GUI editor `--extensionTestsPath` launch skipped to keep execution strictly headless without risking desktop focus steal |

## Standards & Themes Checked

- **Functional correctness & requirements:** Verified across `publish_hub_release.py`, `distribute.py`, `extension.cjs`, `patches/90-project-multiplexer.patch`, `patches/91-vscodium-internal-links.patch` (link-opening fixes), and repackaged `VSCode-win32-x64` CLI/VSIX.
- **Edge cases, boundary values & negative paths:** Pairwise IPOG matrices (`25` cases for publisher, `30` cases for server companion); verified symlink tarballs, corrupt JSON seeds, truncated `.pending` journals, `pruneSettled` retention bounds, TOCTOU settings edits, HTTP 404 vs port-404 stderr confusion, prefix SHAs, missing manifest digests, `prepareUnload()` throws, destroyed `WebContents` mid-transfer, rollback terminal relaunch (`F-004`), `file://` links with `:line:col`/`#L` fragments & Remote-SSH authority mapping, and `vscode://`/`vscode-insiders://`/`vscodium://` scheme interception.
- **Safety & isolation standards:** Verified zero mutation of Windows `vscodium-insiders` protocol handler, zero disturbance of running owner VSCodium windows, zero live network/remote probes, and HTTPS/`NoRedirect` enforcement.

## Testability Gaps (for project-autonomy)

| Surface | Root Obstacle | Smallest Prep Needed |
|---|---|---|
| `dev/custom-server-support/proof.cjs` | No standalone headless runner script (`proof.py` was not committed) | Keep `dev/custom-server-support/test_extension.cjs` as the primary automated suite or add an isolated private-desktop runner if live host integration is needed |
| Multiplexer stateful main/renderer orchestrators (`MultiplexerMainService`, `ProjectTerminalHandoff`, `WorkingAreaSurfaces`) | Direct unit harness requires multi-service stubs (`F-009`) | Add targeted orchestrator unit suites using the new `vscode/test/unit/electron-main/index.js` and `vscode/test/unit/electron/index.js` runners |

## Human Review & Artifacts

- Interactive local HTML dashboards (git-ignored under `_review/`):
  - Fork-only audit dashboard: `_review/audit-2026-12-13-fork-changes/index.html`
  - Project-testing dashboard: `_review/testing-2026-12-13-fork-changes/index.html`
- Prior static fork-only audit (updated with `c19feb0`, `860770b`, and 7dd1702 resolutions): `docs/audits/2026-12-13_fork-changes/README.md`
- Packaging receipt (git-ignored): `_review/working-area-integration-smoke/package-runs/58b57eb4-796a-4cb6-ba6b-99f45d79b087/result.json`
- Persisted automated tests & runners added/expanded across `c19feb0`, `860770b`, and `7dd1702`+repair:
  - `scripts/test_publish_hub_release.py` (12 tests)
  - `dev/custom-server-support/test_distribute.py` (5 suites)
  - `dev/custom-server-support/test_extension.cjs` (5 tests)
  - `vscode/test/unit/electron-main/index.js` (real Electron main-process Mocha runner, in `patches/90-project-multiplexer.patch`)
  - `vscode/src/vs/platform/multiplexer/test/common/multiplexerCli.test.ts` (in `patches/90-project-multiplexer.patch`)
  - `vscode/src/vs/platform/multiplexer/test/electron-main/projectCombinationJournal.test.ts` (+3 tests, in `patches/90-project-multiplexer.patch`)
  - `vscode/src/vs/platform/multiplexer/test/electron-main/multiplexerOverlay.test.ts` (+1 test, in `patches/90-project-multiplexer.patch`)
  - `vscode/src/vs/workbench/contrib/terminal/test/browser/terminalProcessManager.test.ts` (repaired transfer observer stubs & verified rollback, in `patches/90-project-multiplexer.patch`)
  - `vscode/src/vs/workbench/services/url/test/electron-browser/urlService.test.ts` (new, in `patches/91-vscodium-internal-links.patch`)
  - `vscode/src/vs/workbench/contrib/terminalContrib/links/test/browser/terminalLinkOpeners.test.ts` (+1 suite for internal `file://` handling, in `patches/91-vscodium-internal-links.patch`)
- Throwaway scratch harnesses (kept in conversation scratch dir, not committed to repo): `run_real_electron_tests.py`, `isolated_desktop_smoke.py`, `update_patches_round2.py`, `electron_mock_register.mjs`, `verify_multiplexer_fixes.mjs`, `matrix_publisher.json`, `matrix_server_support.json`.
