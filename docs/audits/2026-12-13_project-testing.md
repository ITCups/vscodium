# Audit: Project Testing — Fork-Only Changes (`deep`)

- **Date:** 2026-12-13
- **Scope:** Deep product testing and in-scope high-severity bug remediation across all four fork-only surfaces after merging `upstream/master` (`822731d`): (1) existing fork automated suites (`scripts/`, `vscode/` Node and Electron-main multiplexer suites), (2) CLI & artifact quality (`scripts/publish_hub_release.py` and `dev/custom-server-support/distribute.py`), (3) extension & multiplexer state-machine edge cases (`extension.cjs`, `proof.cjs`, and high-severity audit defects `F-001`–`F-006`, `F-012`, `F-014`, `F-015`, `F-016`, `F-019`), and (4) isolated packaged desktop CLI/VSIX smoke (`VSCode-win32-x64`, strictly without touching running owner windows).
- **Commit:** `c19feb0` (`master`)
- **Domains:** testing, security, reliability
- **Status:** partial
- **Assessment:** completed
- **Assessment-scope:** scoped
- **Started:** 2026-12-12T20:00:00Z
- **Completed:** 2026-12-12T20:16:00Z
- **Verification:** exercised
- **Verification-limits:** Exercised all 12 `scripts/test_publish_hub_release.py` unit tests, 4 `dev/custom-server-support/test_distribute.py` unit tests, 5 `dev/custom-server-support/test_extension.cjs` Node tests, live offline `publish_hub_release.py --dry-run`, full `vscode/` `gulp compile` (0 errors, 42 s), 12 pure-Node `vscode/` multiplexer suites (110 passing), 4 Electron-main `vscode/` suites via in-process ESM Electron shim (47 passing), 4 direct behavioral checks against compiled `vscode/out/` (`F-001`, `F-002`, `F-003`, `F-006`/`F-016`), `git -C vscode apply --reverse --check ..\patches\90-project-multiplexer.patch` (exit 0), and isolated `VSCode-win32-x64` CLI/VSIX smoke (`protocol_unchanged: true`). Not exercised: (1) real Electron renderer/main UI tests under `vscode/scripts/test.bat` (blocked because `vscode/.build/electron` is absent on disk and no main-process Mocha runner is checked in); (2) live `phub release publish` upload or remote SSH host probes (excluded per offline safety boundary); (3) repackaging `VSCode-win32-x64` after commit `c19feb0` (the isolated desktop smoke exercised the pre-`c19feb0` packaged binary; `c19feb0` multiplexer fixes are compiled in `vscode/out/` and captured in `patches/90-project-multiplexer.patch`, not yet repackaged into `VSCode-win32-x64`); (4) real GUI desktop hit-testing / physical window dragging.

## Checkpoint Progress

| Domain / Surface | Status | Updated (UTC) | Notes |
|---|---|---|---|
| Baseline automated suites (`scripts/` + `vscode/` Node & Electron-main) | done | 2026-12-12T20:11:00Z | 12/12 `scripts/`, 110/110 pure-Node `vscode/`, 47/47 Electron-main via ESM shim |
| CLI & artifact quality (`publish_hub_release.py`, `distribute.py`) | done | 2026-12-12T20:06:00Z | Fixed `F-015`, `F-019`, plus real tar symlink `KeyError`; 12/12 + 4/4 tests + live dry-run pass |
| Extension & multiplexer bug reproducers + fixes | done | 2026-12-12T20:24:00Z | Fixed `F-002`–`F-006`, `F-008`, `F-012`, `F-013`, `F-015`, `F-019`, plus partial `F-001` (`agent`/`outsideResource`), `F-014` (`transfer.token` scrub), `F-016` (core); `gulp compile` 0 errors; patch reverse-check 0 |
| Isolated packaged desktop smoke (`VSCode-win32-x64`) | done | 2026-12-12T20:09:00Z | CLI `--version`, `--help --project-multiplexer`, isolated VSIX install, server archive, protocol handler unchanged |

## Executive Summary

Executed a deep product-testing and in-scope remediation pass across all four fork-only surfaces after merging `upstream/master` (`822731d`). All **182 automated tests** (`12` publisher Python tests, `4` `distribute.py` Python tests, `5` `extension.cjs` Node tests, `110` pure-Node `vscode/` tests, `47` Electron-main `vscode/` tests via ESM shim, and `4` direct behavioral checks against compiled `vscode/out/`) plus **4 isolated packaged desktop CLI/VSIX checks** passed after fixes committed at `c19feb0`.

Testing also uncovered one brand-new runtime defect beyond the static audit (`F-003`, resolved in `c19feb0`: `tarfile.extractfile()` raised unhandled `KeyError` on symlink `product.json` tar members in both `distribute.py` and `publish_hub_release.py`). Two runtime testability/packaging gaps remain open (`F-001` and `F-002` below) because `vscode/.build/electron` is absent for real Electron UI unit suites and `VSCode-win32-x64` has not yet been repackaged with our multiplexer fixes.

## Findings Summary

| ID | Domain | Severity | Confidence | Urgency | Status | Summary | Promoted-to |
|---|---|---|---|---|---|---|---|
| F-001 | testing | high | confirmed | high | open | Real Electron renderer & main-process VS Code unit tests (`test.bat`, `ipc.electron.test.ts`, browser/workbench suites) are blocked because `vscode/.build/electron` is absent and no main-process Mocha runner exists | — |
| F-002 | reliability | medium | confirmed | normal | open | Packaged `VSCode-win32-x64` binary predates commit `c19feb0` multiplexer fixes (compiled in `vscode/out/` and captured in `patches/90-project-multiplexer.patch`, not yet repackaged) | — |
| F-003 | security | medium | confirmed | normal | resolved | `tarfile.extractfile()` raised unhandled `KeyError` on symlink `product.json` archive members in `distribute.py` and `publish_hub_release.py` (fixed in `c19feb0`) | — |

## Findings

### F-001 — Real Electron renderer & main-process VS Code unit tests are blocked (`vscode/.build/electron` absent, no main-process runner)
- **Domain:** testing
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** open
- **Location:** `vscode/scripts/test.bat:13,23`; `vscode/src/vs/base/parts/ipc/test/electron-main/ipc.electron.test.ts:12-14`; `vscode/src/vs/platform/multiplexer/test/electron-main/multiplexerOverlay.test.ts:8`
- **Promoted-to:** *(none)*
- **Evidence:** `Test-Path vscode\.build\electron` returned `False`. While pure-Node suites (110 tests) and 4 Electron-main suites via an in-process ESM `'electron'` shim (47 tests, including `multiplexerOverlay.test.ts`) ran and passed, browser/workbench suites (`projectAreaEditorInput.test.ts`, `projectAreaEditorSerializer.test.ts`, `projectEditorState.test.ts`, `lifecycleService.test.ts`, `terminalProcessManager.test.ts`, `localTerminalBackend.test.ts`) and real-Electron `ipc.electron.test.ts` could not run against a live Chromium/Electron runtime in this session.
- **Impact:** Browser DOM/renderer suites and real Electron `WebContents` destruction tests remain unexercised on the live Electron binary after `c19feb0`.
- **Recommendation:** Run `npm run electron` in `vscode/` to populate `.build/electron`, add a lightweight Electron main-process Mocha entrypoint for `process.type === 'browser'` tests, and execute the full browser/electron-browser multiplexer test list.

### F-002 — Packaged `VSCode-win32-x64` binary predates commit `c19feb0` multiplexer fixes
- **Domain:** reliability
- **Severity:** medium
- **Confidence:** confirmed
- **Urgency:** normal
- **Status:** open
- **Location:** `VSCode-win32-x64/VSCodium - Insiders.exe`; `patches/90-project-multiplexer.patch`
- **Promoted-to:** *(none)*
- **Evidence:** Commit `c19feb0` fixed `F-001`–`F-006`, `F-012`, `F-014` (token scrub), and `F-016` (core) in `vscode/src/`, compiled them cleanly into `vscode/out/` (`gulp compile`, 0 errors), and captured them in `patches/90-project-multiplexer.patch` (`git -C vscode apply --reverse --check` exited 0). The existing packaged folder `VSCode-win32-x64/` was built earlier and was not repackaged during this testing pass.
- **Impact:** Any installed/packaged Working Area desktop build will not contain the `c19feb0` security/reliability fixes until rebuilt and installed side-by-side.
- **Recommendation:** Run a Windows min-packing build (`vscode-win32-x64-min-packing`) and rebuild the VSIX (`python dev/custom-server-support/distribute.py`) when ready to roll out `c19feb0`, keeping running owner windows untouched.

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

## Test Matrix & Verdicts

| ID | Surface | Theme | Oracle | Verdict | Evidence / Notes |
|---|---|---|---|---|---|
| T-01 | `scripts/publish_hub_release.py` | Functional + Edge/Negative (25-case pairwise guard space) | 12 stdlib `unittest` cases in `scripts/test_publish_hub_release.py` | pass | `12/12 OK` (0.092 s): exact 40-char commit check, `--verify-only` fail-closed on missing/bad `sha256`, same-version `git_commit` parity, `git fetch` fail-closed, strict HTTP 404 regex, ambiguity/empty/fallback checks, non-dry-run `phub` args & timeout |
| T-02 | `scripts/publish_hub_release.py` | Artifact Quality / CLI Contract | Live offline `--dry-run --skip-git-fetch --json` against real `assets/` 93.7 MiB (98.3 MB) server tarball | pass | Exit `0`, valid JSON stdout, verified SHA-256 `5a3ccabe...`, commit `e646868227c3e3a9e3f24277c8c7220be42c0be7`, nothing uploaded |
| T-03 | `dev/custom-server-support/distribute.py` | Functional + Edge/Negative (30-case pairwise guard space) | 4 stdlib `unittest` suites in `dev/custom-server-support/test_distribute.py` | pass | `4/4 OK`: caught & fixed symlink tar `KeyError` (`F-003`), VSIX XML escaping & `ZIP_STORED` archive, portable/JSONC/conflict/TOCTOU/backup-ordering guards, HTTPS & `NoRedirect` 302 refusal, all 5 Hub publish guards |
| T-04 | `dev/custom-server-support/extension.cjs` | Functional + Edge/Negative + Concurrency | 5 `node:test` cases in `dev/custom-server-support/test_extension.cjs` | pass | `5/5 pass` (1.68 s): corrupt-seed command-registration resilience, valid seed import & unlink, `validate()` rejections, `configure()` partial-write rollback preserving upgrade backup, `restore()` restoring `old.present === true` & preserving user edits, concurrent `configure`/`restore` serialization |
| T-05 | `vscode/` full TypeScript client + extensions | Build / Type Safety | `npm run compile-client` (`gulp compile`) via `wrap.py` | pass | Exit `0`, `0 errors` across all extensions + `src/tsconfig.json` (42 s) |
| T-06 | `vscode/` pure-Node multiplexer suites (12 files) | Functional + Edge/Negative | `npm run test-node` across 12 fork suites | pass | `110 passing`, including new `projectCombinationJournal.test.ts` regression tests for corrupt `.pending` isolation (`F-004`), `.json`-first ordering, and settled `terminal.transfer.token` scrubbing (`F-014`) |
| T-07 | `vscode/` Electron-main multiplexer suites (4 files) | Functional + Reliability | Mocha via in-process ESM Electron shim (`crossRuntimeFileTransfer`, `runtimeUnload`, `tileRetry`, `multiplexerOverlay`) | pass | `47 passing` (39 ms), including new `focusTile` overlay focus-steal guard test (`F-016`) |
| T-08 | `vscode/out/` direct behavioral fix checks | Security + Reliability (`F-001`, `F-002`, `F-003`, `F-006`, `F-016`) | Direct execution of `verify_multiplexer_fixes.mjs` against compiled `vscode/out/` | pass | `4/4 pass`: renderer agent/outside-resource confirmation cancellation (`F-001`), destroyed `WebContents` release not poisoning `unsafeTiles` (`F-002`), `closeForTransfer` releasing `transferCloseByWindow` on `prepareUnload()` throw & renderer `'failed'` (`F-003`), `HostedSurface` overlay visibility + `closeSurface` `removeChildView` (`F-006`/`F-016`) |
| T-09 | `patches/90-project-multiplexer.patch` | Patch Integrity / Parity | `git -C vscode apply --reverse --check ..\patches\90-project-multiplexer.patch` | pass | Exit `0` (zero drift across all 145 owned files after updating 14 edited sections) |
| T-10 | `VSCode-win32-x64` packaged desktop binary | Isolated CLI & VSIX Smoke | `isolated_desktop_smoke.py` (`ELECTRON_RUN_AS_NODE=1`, `CREATE_NO_WINDOW`, temp profile/extensions) | pass | `4/4 pass`: `--version` matches `1.143.17954-insider` / `e646868227c3`, `--help` exposes `--project-multiplexer`, VSIX installs into temp `--extensions-dir`, 93.7 MiB (98.3 MB) server tarball extracted, `vscodium-insiders` protocol handler unchanged, owner windows untouched |
| T-11 | `vscode/` Electron browser/workbench & `ipc.electron.test.ts` suites | Functional / UI | `vscode/scripts/test.bat` & real Electron main-process runner | blocked | `vscode/.build/electron` absent on disk; no main-process Mocha runner (`F-001`) |
| T-12 | `dev/custom-server-support/proof.cjs` live editor host run | Integration | `--extensionTestsPath` in isolated packaged desktop | skipped | Unit logic covered by `T-04` (`test_extension.cjs`) and VSIX install covered by `T-10`; full GUI editor `--extensionTestsPath` launch skipped to keep execution strictly headless without risking desktop focus steal |

## Standards & Themes Checked

- **Functional correctness & requirements:** Verified across `publish_hub_release.py`, `distribute.py`, `extension.cjs`, `patches/90-project-multiplexer.patch` (`vscode/out/`), and isolated `VSCode-win32-x64` CLI/VSIX.
- **Edge cases, boundary values & negative paths:** Pairwise IPOG matrices generated (`25` cases for publisher, `30` cases for server companion); verified symlink tarballs, corrupt JSON seeds, truncated `.pending` journals, TOCTOU settings edits, HTTP 404 vs port-404 stderr confusion, prefix SHAs, missing manifest digests, `prepareUnload()` throws, destroyed `WebContents` mid-transfer, and unauthorized agent/outside-resource launches.
- **Safety & isolation standards:** Verified zero mutation of Windows `vscodium-insiders` protocol handler, zero disturbance of running owner VSCodium windows, zero live network/remote probes, and HTTPS/`NoRedirect` enforcement.

## Testability Gaps (for project-autonomy)

| Surface | Root Obstacle | Smallest Prep Needed |
|---|---|---|
| `vscode/` browser/workbench Electron unit suites | `vscode/.build/electron` is not populated on disk | Run `npm run electron` inside `vscode/` (or configure `VSCODE_TEST_ELECTRON_PATH`) |
| `vscode/` real Electron main-process tests (`ipc.electron.test.ts`, `multiplexerOverlay.test.ts`) | No checked-in Electron main-process Mocha runner (`process.type === 'browser'`); `scripts/test.bat` executes in renderer | Add a small `test/unit/electron-main/index.js` entrypoint invoked via Electron main process |
| `dev/custom-server-support/proof.cjs` | No standalone headless runner script (`proof.py` was not committed) | Add an isolated-profile headless runner or rely on `dev/custom-server-support/test_extension.cjs` for CI/local automation |
| Packaged desktop verification of `c19feb0` fixes | `VSCode-win32-x64/` is a pre-`c19feb0` build; repackaging takes a full min-packing run | Run `vscode-win32-x64-min-packing` when ready to package and test `c19feb0` in the desktop executable |

## Human Review & Artifacts

- Prior static fork-only audit (updated with `c19feb0` resolutions): `docs/audits/2026-12-13_fork-changes/README.md`
- Persisted automated test suites added/expanded in `c19feb0`:
  - `scripts/test_publish_hub_release.py` (12 tests)
  - `dev/custom-server-support/test_distribute.py` (4 suites)
  - `dev/custom-server-support/test_extension.cjs` (5 tests)
  - `vscode/src/vs/platform/multiplexer/test/electron-main/projectCombinationJournal.test.ts` (+2 tests, captured in `patches/90-project-multiplexer.patch`)
  - `vscode/src/vs/platform/multiplexer/test/electron-main/multiplexerOverlay.test.ts` (+1 test, captured in `patches/90-project-multiplexer.patch`)
- Throwaway scratch harnesses (kept in conversation scratch dir, not committed to repo): `isolated_desktop_smoke.py`, `electron_mock_register.mjs`, `verify_multiplexer_fixes.mjs`, `matrix_publisher.json`, `matrix_server_support.json`.
