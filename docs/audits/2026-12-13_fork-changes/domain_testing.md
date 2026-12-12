# Testing & Coverage Findings

### F-007 — Electron-main unit tests (`ipc.electron.test.ts`, `multiplexerOverlay.test.ts`) are silently skipped or unloadable in standard runners
- **Domain:** testing
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved (7dd1702: populated `vscode/.build/electron`, added real Electron main-process Mocha runner `vscode/test/unit/electron-main/index.js` in `patches/90-project-multiplexer.patch`, and executed 8 real Electron main-process suites — 93 passing including `ipc.electron.test.ts` and `multiplexerOverlay.test.ts` — plus 10 real Electron renderer suites — 111 passing)
- **Location:** `vscode/src/vs/base/parts/ipc/test/electron-main/ipc.electron.test.ts:12-14`; `vscode/src/vs/platform/multiplexer/test/electron-main/multiplexerOverlay.test.ts:8,49,62`; `vscode/test/unit/electron/renderer.html:89`; `vscode/test/unit/node/index.js:64`
- **Promoted-to:** *(none)*
- **Evidence:** `ipc.electron.test.ts:13` gates its suite on `process.type === 'browser' ? suite : suite.skip`, so it is unconditionally skipped under `scripts/test.bat` (which runs in an Electron renderer where `process.type === 'renderer'`). `multiplexerOverlay.test.ts:8` imports `{ ipcMain } from 'electron'` without a guard; `renderer.html:89` maps `'electron'` to renderer `require('electron')` (lacking `ipcMain`), and `test/unit/node/index.js:64` excludes `**/electron-main/**/*.test.js` (and Node cannot import `'electron'`). No checked-in Electron main-process Mocha runner exists in `vscode/test/unit/` or `vscode/scripts/`.
- **Impact:** Regressions in IPC `WebContents` destruction/reconnect cleanup (`ipc.ts`, `ipc.electron.ts`) and `MultiplexerWindow` native overlay stacking/release (`multiplexerWindow.ts`) never execute in standard unit test runs.
- **Recommendation:** Add a minimal Electron main-process Mocha runner (executing in `process.type === 'browser'`) for `electron-main` suites requiring real `electron.ipcMain`/`WebContentsView`, or inject an `ipcMain` emitter dependency into `MultiplexerWindow` so `multiplexerOverlay.test.ts` runs in standard runners while documenting the main-process runner for `ipc.electron.test.ts`.

### F-008 — Zero automated tests for `dev/custom-server-support/distribute.py` (201 LOC)
- **Domain:** testing
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved (`c19feb0`)
- **Location:** `dev/custom-server-support/distribute.py:42-185`
- **Promoted-to:** *(none)*
- **Evidence:** No automated test file exists anywhere in the repository for `distribute.py`, leaving untested: `verify_archives()` SHA-256 and tarball `product.json` commit parity (`:42-54`), `build()` XML escaping and deterministic VSIX zip packaging (`:57-88`), `install()` portable `data/` guard, Open Remote SSH `0.6.2` check, JSONC refusal, `serverInstallPath` conflict guard, `settings-backup.json` atomic seed, `ELECTRON_RUN_AS_NODE` env sanitization, and TOCTOU settings-change guard (`:91-129`), plus `hub_client()`/`publish()` HTTPS enforcement, `NoRedirect` credential-leak guard, `len(versions) >= 3` destructive-retention refusal, overwrite refusal, and round-trip download SHA-256 verification (`:132-185`).
- **Impact:** Regressions in `distribute.py` can corrupt a portable editor's `settings.json`, leak Bearer auth on redirects, overwrite/prune Hub releases, or emit broken VSIX archives with no automated failure signal.
- **Recommendation:** Add `dev/custom-server-support/test_distribute.py` (stdlib `unittest` + local `http.server` / mocked `subprocess.run` / temp tarballs and portable-editor fixtures) covering every guard branch.

### F-009 — Core multiplexer orchestrators and multi-phase state machines (~4,400+ LOC) have zero automated tests
- **Domain:** testing
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** open *(partial: 7dd1702 added `multiplexerCli.test.ts` and ran real Electron renderer/main suites catching and fixing a `TerminalProcessManager` rollback bug; direct orchestrator tests for `MultiplexerMainService`, `ProjectTerminalHandoff`, and `WorkingAreaSurfaces` remain open)*
- **Location:** `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts:104-758`; `vscode/src/vs/workbench/electron-browser/multiplexer/projectTerminalHandoff.ts:1-261`; `vscode/src/vs/workbench/electron-browser/multiplexer/projectCombination.contribution.ts:1-462`; `vscode/src/vs/platform/lifecycle/electron-main/lifecycleMainService.ts:532-641,722-756`; `vscode/src/vs/platform/multiplexer/electron-main/crossRuntimeFileTransfer.ts:128-256`; `vscode/src/vs/workbench/electron-browser/multiplexer/crossRuntimeFileClient.ts:1-169`; `vscode/src/vs/platform/multiplexer/electron-main/multiplexerWindow.ts:110-250`; `vscode/src/vs/platform/multiplexer/electron-main/tileWorkbenchView.ts:1-234`; `vscode/src/vs/workbench/electron-browser/multiplexer/workingAreaSurfaces.ts:1-430`
- **Promoted-to:** *(none)*
- **Evidence:** Fork tests in `patches/90-project-multiplexer.patch` cover pure helpers/models (`multiplexerLayout`, `multiplexerLayoutReflow`, `workingAreaLaunch`, `tileBackupRecovery`, `runtimeUnload`, `projectRestoreScheduler`, `sshRestoreHostIdentity`, `tileRetry`, `crossRuntimeFileJournal`, `projectCombinationJournal`, `runCrossRuntimeTransfer`, `verifyProjectEditorPart`, `ProjectAreaEditorInput`/`Serializer`, `BasePty`), while the stateful orchestrators wiring them together—and containing every single high-severity runtime/security bug found in this audit (`F-001` through `F-006`, `F-012`)—have zero automated unit or integration tests.
- **Impact:** High-consequence bugs (IPC bypasses, `unsafeTiles` deadlocks, `transferCloseByWindow` lock leaks, `commitProject` cancel throws, hidden `HostedSurface` dialogs, missing `projectTransferPending`) pass every existing automated test undetected.
- **Recommendation:** Add focused tests (starting with the upcoming `project-testing` session) for `MultiplexerMainService` (`launch`, `commitProject`, `recoverProject`, IPC validation), `CrossRuntimeFileTransfer`/`Client`, `LifecycleMainService.closeForTransfer`, `ProjectTerminalHandoff`, `MultiplexerLayoutStore`, `multiplexerCli`, and `WorkingAreaSurfaces`.

### F-013 — `dev/custom-server-support/proof.cjs` references missing `proof.py`, never calls `activate()`, and skips pre-existing restore check
- **Domain:** testing
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** normal
- **Status:** resolved (`c19feb0`)
- **Location:** `dev/custom-server-support/proof.cjs:12-13,25,42-45`; `dev/custom-server-support/extension.cjs:18-30,51-60,63-74,76-100`
- **Promoted-to:** *(none)*
- **Evidence:** (1) `proof.cjs:13` throws `'Use proof.py; never run against an owner profile'`, but `dev/custom-server-support/proof.py` does not exist in the repo. (2) `proof.cjs` never invokes `support.activate(context)` (`extension.cjs:76-100`), leaving `settings-backup.json` seed import/unlink and command registration untested. (3) `proof.cjs:25` sets `connectionBackend='ssh2'`, calls `configure()`, then at `:42` sets `connectionBackend='ssh2'` again before `restore()`, so `restore()` (`extension.cjs:69`) treats it as a subsequent user edit and skips it—meaning `old.present === true` restoration (`:70`) is never exercised. (4) `validate()` error paths (missing/wrong Open Remote SSH `0.6.2`, desktop version/commit mismatch) and `configure()` upgrade-preservation/partial-write rollback are untested.
- **Impact:** Seeded backup handoff from `distribute.py --install` to `extension.cjs:activate()` and restoring pre-existing settings could silently break while `proof.cjs` passes; `proof.cjs` cannot be run as documented without reconstructing an external harness.
- **Recommendation:** Add a standalone Node unit test for `extension.cjs` (with a minimal in-memory `vscode` mock) covering `activate()`, `validate()`, `configure()` upgrade/rollback, and `restore()` with `old.present === true`, and restore or remove the dead `proof.py` reference in `proof.cjs:13`.

### F-022 — Coverage & assertion gaps in `scripts/test_publish_hub_release.py` and patched VS Code test suites
- **Domain:** testing
- **Severity:** medium
- **Confidence:** confirmed
- **Urgency:** normal
- **Status:** open *(partial: item 1 `scripts/test_publish_hub_release.py` expanded to 12 tests in `c19feb0`; items 2–6 in patched VS Code suites remain open)*
- **Location:** `scripts/test_publish_hub_release.py:165,180-195,224-259`; `vscode/src/vs/platform/terminal/test/node/ptyService.test.ts:103-195`; `vscode/src/vs/platform/multiplexer/test/electron-main/crossRuntimeFileTransfer.test.ts:168-225`; `vscode/src/vs/workbench/electron-browser/multiplexer/test/projectEditorState.test.ts:1-81`; `vscode/src/vs/workbench/services/commands/test/common/commandService.test.ts:23-25`; `vscode/src/vs/platform/windows/test/electron-main/windowsStateHandler.test.ts:108-112`
- **Promoted-to:** *(none)*
- **Evidence:**
  1. `scripts/test_publish_hub_release.py` mocks `check_git_upstream` to `behind=0` and passes explicit `--product-json`/`--server-manifest`/`--dry-run` in both CLI tests, leaving `check_git_upstream` (`behind > 0` abort), `fetch_server_manifest` (404 vs error), `resolve_commit_and_version` 4-tier fallbacks, `discover_assets` ambiguity, empty-file size rejection, missing `sha256` under `--verify-only`, and non-dry-run `build_publish_command`/`subprocess.run` untested.
  2. `ptyService.test.ts:103-191` mutates private fields via `Reflect` and skips `beginTerminalTransfer` validation rejections and `shutdownAll()`/`PtyHostService.restartPtyHost()` transfer-protection refusals.
  3. `crossRuntimeFileTransfer.test.ts` omits `comparisonKey`, symlinks, overlapping-tree rejection (`:87-90`), and invalid `walkNext` entries (`:72`).
  4. `projectEditorState.test.ts` covers only `verifyProjectEditorPart`, skipping `captureProjectEditorPart` and `restoreProjectEditorPart` (dirty refusal and pinned-before-preview ordering).
  5. `commandService.test.ts` adds zero tests for `scopedInstantiationService` command routing (`commandService.ts:138-141`).
  6. `windowsStateHandler.test.ts:109` overwrote the existing `folderUri` test case with `multiplexer: true` instead of adding a new case, and omits `toWindowState()` virtual-tile host collapsing (`:262`).
- **Impact:** Regressions in publisher pre-flight guards, scoped command dispatch, editor restoration, overlapping directory transfers, PTY shutdown protection, or window-state collapsing will go undetected.
- **Recommendation:** Expand `scripts/test_publish_hub_release.py` and the five patched VS Code test suites to cover each missing guard and behavior branch directly.
