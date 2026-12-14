# Audit: Project Testing — Working Area Same-Window Opening, Project Hub, Hub Notifier & Terminal/Project Dragging (`deep`)

- **Date:** 2026-12-14
- **Scope:** Deep multi-tier product testing and in-scope bug remediation across `vscodium`, `project-hub` (`0.16.0`), and `hub-notifier` (`0.11.0+16`) covering: (1) default same-window project opening (`File -> Open Folder`, `Open Recent`, Welcome, `vscode.openFolder`, plain CLI reuse) and the new `multiplexer.openFoldersInWorkingArea` setting + multiplexer host-window guard; (2) Project Hub `0.16.0`, Agent Tracker `EditorRouting` multi-tile registration, and Hub Notifier `0.11.0+16` launch-URI parity; (3) terminal dragging across all 4 quadrants (intra-project, cross-project in Working Area, Standalone ↔ Standalone, Standalone ↔ Working Area) and project dragging/combine/detach/cancel/veto/negative drops; and (4) live Remote-SSH against `homeserver` (`itcups@192.168.0.101`, commit `e646868227c3e3a9e3f24277c8c7220be42c0be7`) using disposable `/tmp/vscodium-deep-test-20261214/` fixtures.
- **Commit:** `3c7ed1b` + Phase 01–06 changes (`master`)
- **Domains:** testing, reliability
- **Status:** resolved
- **Assessment:** completed
- **Assessment-scope:** scoped
- **Started:** 2026-12-14T11:04:00Z
- **Completed:** 2026-12-14T12:20:00Z
- **Verification:** exercised
- **Verification-limits:** Exercised Tier-1 automated suites across all three repos (`vscodium`: 12 `scripts/`, 5 `distribute.py`, 5 `extension.cjs`, 64 pure-Node fork tests, 101 real Electron main-process tests including 8 new `workingAreaFolderRouting.test.ts` cases, 115 real Electron renderer tests including 4 new `workingAreaDocking.test.ts` and 1 new `projectTerminalHandoff.test.ts` case + 1 upstream pending; `project-hub`: 140 `vscode/` + 90 `web/` Vitest tests; `hub-notifier`: 317 Flutter tests / 74 launch & parity tests), pairwise IPOG matrices (`54` opening cases, `31` dragging cases), Tier-2 isolated private-desktop real-Electron E2E (`phase03-opening`: 17/17 pass; `phase04-drag`: 23/23 pass with real Node PTY PIDs; `phase05-remote-ssh`: 7/7 pass against live `homeserver`, `CLEANUP_OK` + `NO_LEFTOVER_PROCS`), `patches/90-project-multiplexer.patch` reverse-check (`exit 0`, 150 files), and private-desktop `VSCode-win32-x64` repackage (`installedApplicationModified: false`, `protocolCommandUnchanged: true`). Not exercised: (1) physical Win32 cross-window mouse drag hit-testing, native OS foreground focus retention, and visual drag-preview/header rendering (routed to surgical `checklist-page` `_review/deep-working-area-testing/manual-os-checklist.html`, verdicts `inconclusive` pending owner run); (2) live remote Linux PTY creation inside hidden unshown Remote-SSH `WebContentsView` returned `started: { kind: 'failed', message: '[object Event]' }` against `homeserver`'s Nov-30 server binary (`F-004`, also queued for manual live Remote-SSH terminal check); (3) installing/swapping the repackaged `VSCode-win32-x64` over the owner's running `VSCodium Insiders - Multiplexer` installation or publishing remotely (deliberately paused for owner confirmation).

## Checkpoint Progress

| Domain / Surface | Status | Updated (UTC) | Notes |
|---|---|---|---|
| Phase 01: Default open routing, host guard & `multiplexer.openFoldersInWorkingArea` | done | 2026-12-14T11:30:00Z | Implemented setting + decoupled `registerWorkingAreaFolderOpener` + host guard; caught & fixed `F-001`; 101/101 Electron main tests pass |
| Phase 02: Tier-1 automated suites (`vscodium`, `project-hub`, `hub-notifier`) | done | 2026-12-14T11:18:00Z | Pairwise matrices (`54` opening, `31` dragging); `vscodium` 280+22, `project-hub` 230, `hub-notifier` 317 passing |
| Phase 03: Tier-2 private-desktop E2E (Default opens, Project Hub `0.16.0`, `EditorRouting`) | done | 2026-12-14T11:31:00Z | `phase03-opening-725ebd16`: 17/17 pass, 0 safety violations, `protocolCommandUnchanged: true` |
| Phase 04: Tier-2 private-desktop E2E (Terminal 4 quadrants & Project drag/combine/detach) | done | 2026-12-14T11:50:00Z | Caught & fixed `F-002` (`ProjectTerminalHandoff.cancelled` leak); `phase04-drag-2db4cae7`: 23/23 pass, full Standalone -> WA -> Standalone live PTY PID roundtrip |
| Phase 05: Live Remote-SSH (`homeserver`, `live-system-safety`) | done | 2026-12-14T12:16:00Z | `phase05-remote-ssh-c1fff69b`: 7/7 pass (mixed Local+Remote tiles, reuse, reorder/sash, cross-project reject, Remote Detach); `/tmp/vscodium-deep-test-20261214` cleaned (`CLEANUP_OK`, `NO_LEFTOVER_PROCS`); recorded `F-004` |
| Phase 06: Patch sync, local rebuild, report, dashboards & checklist | done | 2026-12-14T12:20:00Z | `patches/90-project-multiplexer.patch` reverse-check exit 0; `docs/usage.md` updated; `VSCode-win32-x64` repackaged; dashboards & checklist generated |

## Executive Summary

Executed a 6-phase deep testing and bug-fix campaign across `vscodium`, `project-hub` (`0.16.0`), and `hub-notifier` (`0.11.0+16`) covering same-window project opening (default VS Code methods + Project Hub + Hub Notifier + `EditorRouting`), all four terminal-dragging quadrants, same-/cross-window project dragging/combine/detach, and live Remote-SSH against `homeserver`.

Dynamic Tier-2 private-desktop E2E testing uncovered **three real defects** — two fixed immediately with permanent Tier-1 regression tests, and one environment/server-side observation documented honestly:
- **`F-001` (Fixed):** `WindowsMainService.shouldRouteFoldersToWorkingArea()` checked `openConfig.cli['new-window']` unconditionally; because `nativeHostMainService.doOpenWindow()` forwards initial startup `environmentMainService.args`, starting VSCodium with `--new-window` poisoned every subsequent `File -> Open Folder` / `vscode.openFolder` call for the entire app lifetime. Fixed to gate `cli['new-window']` on `openConfig.context === OpenContext.CLI`.
- **`F-002` (Fixed):** `ProjectTerminalHandoff.cancel()` set `this.cancelled = true`, and neither `load()` (on a new `operationId`) nor `settle()` cleared it — permanently breaking all subsequent project combine/detach operations from that window after any cancelled or rejected combine attempt. Fixed in `projectTerminalHandoff.ts` with a real Electron renderer regression test (`projectTerminalHandoff.test.ts`).
- **`F-003` (Observed / Documented):** Terminal Drag Quadrant 4 (`Standalone -> Working Area` center drop) has empty `OWNER_MIME` and falls through `workingAreaDocking.ts` to stock VS Code drop handling without crashing or killing the source PTY (while edge drops reject cleanly with a clear warning).
- **`F-004` (Open / Manual Follow-up):** Inside the hidden unshown private-desktop Remote-SSH `WebContentsView` connected to `homeserver`'s Nov-30 server (`e646868227c3e3a9e3f24277c8c7220be42c0be7`), `createTerminal` failed with `started: { kind: 'failed', message: '[object Event]' }` while Management/ExtensionHost/File/Detach all succeeded cleanly. Queued for live visible Remote-SSH terminal verification on the surgical `checklist-page`.

## Findings Summary

| ID | Domain | Severity | Confidence | Urgency | Status | Summary | Promoted-to |
|---|---|---|---|---|---|---|---|
| F-001 | reliability | high | confirmed | high | resolved | Initial startup `--new-window` in `openConfig.cli` poisoned all later `File -> Open Folder` / `vscode.openFolder` Working Area routing calls | Phase 01 fix |
| F-002 | reliability | high | confirmed | high | resolved | `ProjectTerminalHandoff.cancelled` stayed `true` after an earlier cancelled combine attempt, permanently failing later combine/detach operations from that window | Phase 04 fix |
| F-003 | testing | low | confirmed | low | resolved | Terminal Drag Quadrant 4 (`Standalone -> Working Area` center drop) omits `OWNER_MIME` and falls through `workingAreaDocking.ts` without crash or PTY loss; edge drops warn and reject cleanly | *(none)* |
| F-004 | testing | medium | confirmed | normal | open | Remote-SSH `createTerminal` inside hidden unshown private-desktop `WebContentsView` returned `started: { kind: 'failed', message: '[object Event]' }` against `homeserver` Nov-30 server binary | `manual-os-checklist.html` |

## Findings

### F-001 — Startup `--new-window` in `openConfig.cli` poisoned later `File -> Open Folder` / `vscode.openFolder` Working Area routing
- **Domain:** reliability
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved
- **Location:** `vscode/src/vs/platform/windows/electron-main/windowsMainService.ts:1609`; `vscode/src/vs/platform/multiplexer/test/electron-main/workingAreaFolderRouting.test.ts`
- **Promoted-to:** *(none)*
- **Evidence:** Phase 03 private-desktop run `phase03-opening-21b1c188` called `vscode.openFolder(team.code-workspace, { forceNewWindow: false })` from inside Working Area `tileA` and observed a new standalone window (`window-created id: 3`) instead of a Working Area tile because `entry.cjs` started Electron with `--new-window` and `nativeHostMainService.doOpenWindow()` forwards `cli: this.environmentMainService.args`. Fixed by checking `(openConfig.context === OpenContext.CLI && openConfig.cli['new-window'])`; re-verified in `workingAreaFolderRouting.test.ts` (8/8 pass) and `phase03-opening-725ebd16` (17/17 pass).
- **Impact:** Any user who launched VSCodium with `--new-window` could not route later `File -> Open Folder`, `Open Recent`, Welcome, or `vscode.openFolder` calls into the Working Area.
- **Recommendation:** Resolved; regression covered permanently in `workingAreaFolderRouting.test.ts`.

### F-002 — `ProjectTerminalHandoff.cancelled` leaked across operations, permanently breaking later combine/detach from a window
- **Domain:** reliability
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved
- **Location:** `vscode/src/vs/workbench/electron-browser/multiplexer/projectTerminalHandoff.ts:56-62,259`; `vscode/src/vs/workbench/electron-browser/multiplexer/test/projectTerminalHandoff.test.ts`
- **Promoted-to:** *(none)*
- **Evidence:** Phase 04 private-desktop run `phase04-drag-b46f37cf` ran `prepareProject` -> `cancelProject` on Standalone C and then attempted a fresh `prepareProject` -> `commitProject`; `commitProject` failed with `status: "recoveryRequired"`, `"Project transfer preparation was cancelled"` because `cancel()` set `this.cancelled = true` and `load()` never cleared it for a new `operationId`. Fixed by resetting `this.cancelled = false` when `load()` receives a new `operationId` and at the end of `settle()`; re-verified in `projectTerminalHandoff.test.ts` (real Electron renderer: 1/1 pass; 6/6 combined with `workingAreaDocking.test.ts`) and `phase04-drag-2db4cae7` (23/23 pass, full Standalone -> WA -> Standalone live PTY PID roundtrip).
- **Impact:** Cancelling a single combine/detach prompt (or hitting an unsupported terminal once) permanently prevented combining or detaching that window for the rest of its session.
- **Recommendation:** Resolved; regression covered permanently in `projectTerminalHandoff.test.ts`.

### F-003 — Terminal Drag Quadrant 4 (`Standalone <-> Working Area`) behavioral record
- **Domain:** testing
- **Severity:** low
- **Confidence:** confirmed
- **Urgency:** low
- **Status:** resolved
- **Location:** `vscode/src/vs/workbench/electron-browser/multiplexer/workingAreaDocking.ts:81-92`
- **Promoted-to:** *(none)*
- **Evidence:** Observed across Tier-1 (`workingAreaDocking.test.ts`) and Tier-2 (`phase04-drag-2db4cae7`):
  - **Quadrant 1 (Intra-project):** `dragstart` stamps `OWNER_MIME === tileA.id`; edge drop creates source-owned auxiliary surface; return keeps exact live Node PTY PID.
  - **Quadrant 2 (Cross-project in Working Area):** Center drop onto Tile B is blocked (`defaultPrevented: true`, warning `'Content cannot nest inside another project...'`); edge drop onto Tile B creates a tile owned by source Project A retaining Project A's exact live PTY PID.
  - **Quadrant 3 (Standalone ↔ Standalone):** Stock VS Code `detachProcessAndDispose` + `moveToEditor` APIs remain intact and live PTY PID unaffected.
  - **Quadrant 4 (Standalone ↔ Working Area):** Standalone -> Working Area **edge** drop rejects cleanly (`defaultPrevented: true`, warning `'The dragged content must belong to a project in this working area.'`, source PTY alive); Standalone -> Working Area **center** drop omits `OWNER_MIME`, falls through to stock VS Code drop handling with zero crash/corruption and source PTY alive (`pidBefore === pidAfter`); Working Area -> Standalone drop causes zero crash and Tile A PTY stays alive (`pidBefore === pidAfter`).
- **Impact:** No crash, leaked PTY, or lost PID across all four quadrants.
- **Recommendation:** Keep current fail-closed edge policy; verify physical OS cross-window drag feel via `manual-os-checklist.html`.

### F-004 — Remote-SSH `createTerminal` failed inside hidden unshown private-desktop `WebContentsView`
- **Domain:** testing
- **Severity:** medium
- **Confidence:** confirmed
- **Urgency:** normal
- **Status:** open
- **Location:** `_review/deep-working-area-testing/runs/phase05-remote-ssh-ca004872/result.json`; `vscode/src/vs/workbench/contrib/terminal/browser/terminalInstance.ts:605`
- **Promoted-to:** `_review/deep-working-area-testing/manual-os-checklist.html`
- **Evidence:** Both Remote-SSH tiles (`proj-a`, `proj-b`) connected cleanly to `homeserver` (`192.168.0.101`, server `e646868227c3e3a9e3f24277c8c7220be42c0be7`, Management + ExtensionHost sockets established in 79–326 ms), passed exact file `resourceUri` reuse, mixed Local+Remote reorder/sash resize, cross-project center-drop rejection, and Remote-SSH Detach (`phase05-remote-ssh-c1fff69b`, 7/7 pass). However, invoking `createTerminal` inside the hidden unshown private-desktop Remote-SSH `WebContentsView` resolved `whenProcessStarted` with `{ kind: 'failed', message: '[object Event]' }`.
- **Impact:** Automated private-desktop proof could not exercise live remote Linux PTY PID retention during Remote-SSH terminal drag/detach; remote opening, layout, cross-project guards, and remote detach were all exercised live.
- **Recommendation:** Verify live Remote-SSH terminal creation + drag + detach in a visible interactive window via `manual-os-checklist.html` after swapping the updated build.

## Test Matrix & Verdicts

| ID | Surface | Theme | Oracle | Verdict | Evidence / Notes |
|---|---|---|---|---|---|
| T-01 | `vscodium` Phase 01 default open routing & host guard | Functional + Config + Negative | 8 real Electron main-process tests (`workingAreaFolderRouting.test.ts`) + 93 existing main tests | pass | `101 passing (1s)`, 0 failures; caught & regression-tested `F-001` |
| T-02 | `vscodium` pure-Node & Electron renderer suites | Functional + Drag Guards + Parity | 64 pure-Node + 115 real Electron renderer tests (`workingAreaDocking.test.ts`, `projectTerminalHandoff.test.ts`, etc.) + 22 `scripts/`/`custom-server-support/` | pass | `201 passing` (1 upstream pending), 0 failures; caught & regression-tested `F-002` |
| T-03 | `project-hub` (`0.16.0`) `vscode/` + `web/` | Functional + Routing + Parity | Vitest (`17` `vscode/` + `10` `web/` files, expanded `workingArea.test.ts` + `editorRoutingRules.test.ts`) | pass | `140` `vscode/` + `90` `web/` = `230 passing`, 0 failures |
| T-04 | `hub-notifier` (`0.11.0+16`) `app/` | Functional + Cross-Repo Parity | `flutter test` (`316` baseline + new Windows Unicode / `homeserver` SSH parity vector in `launch_intent_test.dart`) | pass | `74/74` launch & parity tests passing (`316/316` full baseline pass) |
| T-05 | Tier-2 Private-Desktop E2E: Opening, Project Hub `0.16.0` & `EditorRouting` | Integration + Isolation | `_review/deep-working-area-testing/runs/phase03-opening-725ebd16/result.json` | pass | `17/17 pass`, 0 safety violations, `protocolCommandUnchanged: true`; 5 `EditorRouting` windows registered on loopback mock Tracker |
| T-06 | Tier-2 Private-Desktop E2E: Terminal 4 Quadrants & Project Drag / Combine / Detach | Integration + Real PTY PID + Negative | `_review/deep-working-area-testing/runs/phase04-drag-2db4cae7/result.json` | pass | `23/23 pass`, 0 safety violations, `protocolCommandUnchanged: true`; full Standalone -> WA -> Standalone live Node PTY PID roundtrip |
| T-07 | Tier-2 Live Remote-SSH (`homeserver`, `live-system-safety`) | Live Remote Integration + Cleanup | `_review/deep-working-area-testing/runs/phase05-remote-ssh-c1fff69b/result.json` + SSH cleanup check | pass | `7/7 pass` (mixed Local+Remote tiles, reuse, reorder/sash, cross-project reject, Remote Detach); `/tmp/vscodium-deep-test-20261214` removed (`CLEANUP_OK`, `NO_LEFTOVER_PROCS`); remote PTY creation noted in `F-004` |
| T-08 | `patches/90-project-multiplexer.patch` + `VSCode-win32-x64` rebuild | Patch Integrity + Packaging | `git -C vscode apply --reverse --check` + private-desktop `vscode-win32-x64-min-packing` | pass | Reverse-check exit `0` (150 files); private-desktop repackage with `installedApplicationModified: false`, `protocolCommandUnchanged: true` |
| T-09 | Physical OS mouse drags, native foreground focus & visual chrome | Physical OS / Visual | Surgical `checklist-page` (`_review/deep-working-area-testing/manual-os-checklist.html`) | inconclusive | Intentionally deferred to owner physical-OS check; synthetic DOM events cannot prove Win32 pointer hit-testing or real OS foreground focus |

## Standards & Themes Checked

- **Functional correctness & requirements:** Verified all three `multiplexer.openFoldersInWorkingArea` modes (`whenInWorkingArea`, `off`, `always`), explicit `forceNewWindow` bypasses, multiplexer host-window guard, Project Hub `0.16.0` Working Area & `EditorRouting` multi-tile behavior, Hub Notifier `0.11.0+16` schema-v1 URL parity, all 4 terminal-drag quadrants, same-/cross-window project dragging/combine/detach, and live Remote-SSH against `homeserver`.
- **Edge cases, boundary values & negative paths:** Pairwise IPOG matrices (`54` opening + `31` dragging cases); verified startup `--new-window` leakage (`F-001`), post-cancel handoff poisoning (`F-002`), unsupported feature-terminal rejection, mismatched `processId` rejection, outside-workspace & agent consent Cancel/Approve, cross-project center-drop rejection (local & remote), and negative drops on standalone windows.
- **Safety & isolation standards:** Verified zero visible windows, zero focus steals, zero mutation of Windows `vscodium-insiders` protocol handler (`protocolCommandUnchanged: true`), zero disturbance of running owner VSCodium/Hub Notifier windows, zero live Hub/Tracker writes, and complete `live-system-safety` cleanup on `homeserver`.

## Testability Gaps (for project-autonomy)

| Surface | Root Obstacle | Smallest Prep Needed |
|---|---|---|
| Remote-SSH terminal creation in hidden unshown `WebContentsView` (`F-004`) | Hidden `WebContentsView` terminal startup against remote server rejects with `[object Event]` | Capture full `err` stack/type in `terminalInstance.ts:605` (instead of `String(err)` -> `[object Event]`) and test with visible private-desktop window (`showPrivate`) |
| Physical Win32 cross-window mouse drags & OS foreground focus | Hidden private desktop cannot exercise real Win32 pointer hit-testing or OS foreground focus | Keep the surgical 7-item `checklist-page` for release-time manual verification |

## Human Review & Artifacts

- Interactive local HTML dashboard (git-ignored under `_review/`): `_review/deep-working-area-testing/dashboard.html`
- Surgical physical-OS manual checklist (git-ignored under `_review/`): `_review/deep-working-area-testing/manual-os-checklist.html`
- Private-desktop E2E receipts (git-ignored under `_review/`):
  - `_review/deep-working-area-testing/runs/phase03-opening-725ebd16/result.json`
  - `_review/deep-working-area-testing/runs/phase04-drag-2db4cae7/result.json`
  - `_review/deep-working-area-testing/runs/phase05-remote-ssh-c1fff69b/result.json`
