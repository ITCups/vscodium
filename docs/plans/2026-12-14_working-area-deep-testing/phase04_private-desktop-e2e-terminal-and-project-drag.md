# Phase 04: Tier-2 Private-Desktop E2E — Terminal Dragging (4 Quadrants) & Project Dragging / Combine / Detach

## Context & Goal

Deeply exercise **all** terminal-dragging and project-dragging flows (both within the same window and between different windows) in the isolated private-desktop real-Electron harness (`_review/deep-working-area-testing/`) using real PTY processes (`node.exe` + task-owned `terminal.cjs`), real dirty Unicode buffers, real diff/side-by-side editors, and real DOM `DragEvent` + IPC handoff transactions.

Per the `grill-me` contract:
- **Terminal dragging:** Test all 4 quadrants, record exact observed behavior across all 4, and fix any crashes, leaked/orphaned PTYs, or lost-PID bugs without unilaterally altering ownership policy unless broken.
- **Project dragging:** Deeply verify all supported paths (same-window header reorder, sashes, placement controls; cross-window status-bar `Project` handle combine, command combine & detach, recovery) and confirm unsupported drops fail closed without data loss or corruption.

## Scope & Non-Goals

- **In scope:**
  - **Terminal Drag Quadrant 1 — Intra-project (same Working Area tile):** drag terminal tab into own project editor center (nest), drag onto Working Area edge (48px zone: left/right/up/down -> source-owned tile), reorder nested terminal tabs, `Move Terminal to Working Area`, `New Terminal Tile in Working Area`, `Return to Project` / surface close — asserting exact live PTY PID and marker buffer survival across every move.
  - **Terminal Drag Quadrant 2 — Cross-project (same Working Area window):** drag terminal tab from Project A onto Project B's **edge** (must create source-owned tile retaining Project A's runtime/PID) vs. onto Project B's **editor center** (must reject with warning notification, zero cross-runtime hijack, original PID intact).
  - **Terminal Drag Quadrant 3 — Standalone Window A ↔ Standalone Window B:** exercise stock VS Code cross-window terminal detach/attach (`requestDetachInstance` / `acceptDetachInstanceReply` via shared ptyHost) to verify `90-project-multiplexer.patch` did not regress native cross-window terminal dragging (PID, output buffer, zero orphaned PTY).
  - **Terminal Drag Quadrant 4 — Standalone Window ↔ Working Area (both directions, edge & center drops):**
    - Standalone terminal → Working Area edge & Working Area tile center;
    - Working Area terminal → Standalone window editor area & terminal panel.
    - Record exact observed behavior (clean rejection vs. transfer) and fix any crash, uncaught exception, orphaned PTY, or lost-PID bug.
  - **Project Drag Same Window:** drag tile headers (`WORKING_AREA_TILE_MIME`) in all 4 directions to rearrange tiles, drag sashes (`workingAreaSashes.ts`), invoke placement controls, reload/restore layout — asserting zero runtime restart (live PTY PIDs and dirty buffers unchanged before and after reorder).
  - **Project Drag Between Windows (Combine & Detach):**
    - Standalone status-bar **Project** handle (`PROJECT_HANDLE_MIME`) dropped onto Working Area host window, plus Command Palette `Combine Project Window into Working Area`;
    - Working Area `Detach Project into Separate Window`;
    - State integrity matrix: clean project, dirty Unicode editors, multi-group splits, text-diff & side-by-side editors (dirty on both sides), live native PTY terminals (verify exact PID preserved, `terminalCount === original`, `isProjectTransferPending === false`, zero substitute default shell spawned), auxiliary surfaces;
    - Failure & recovery matrix: confirmation Cancel (source untouched), native dirty-editor close veto (rollback cleanly, original PIDs intact, no duplicate tile), duplicate live project already open (abort unchanged), unsupported custom terminal/editor (abort before destination created), cross-process `processId` mismatch (reject cleanly), concurrent combine/detach guard, interrupted transfer recovery via `Recover Project Handoff and Unsaved Editors`.
  - **Negative project drops:** drop `PROJECT_HANDLE_MIME` onto a standalone non-Working-Area window (`'Drop the project onto a working area'`), drag a Working Area tile header onto a standalone window / outside host bounds — confirm fail-closed with zero corruption.
- **Out of scope:** Physical OS pointer hit-testing across visible Win32 windows (covered in Phase 06's `checklist-page`), Remote-SSH combine/detach (Phase 05), and implementing net-new drag-to-detach UX for tile headers.

## Codebase Anchors

- `_review/working-area-integration-smoke/{terminal-drag-scenario.js,combination-main.cjs,combination-roundtrip.cjs,combination-source.js,compare-source-state.js}` — proven templates for DOM terminal drag, PID retention, and combine/detach roundtrip verification.
- `vscode/src/vs/workbench/electron-browser/multiplexer/workingAreaDocking.ts` — `installWorkingAreaDocking`, `WORKING_AREA_TILE_MIME`, `OWNER_MIME`, `RESOURCE_MIME`, `VIEW_MIME`, 48px edge detection, cross-project center rejection.
- `vscode/src/vs/workbench/electron-browser/multiplexer/workingAreaSurfaces.ts` — auxiliary surface creation, terminal promotion, `nestResource`, `close` / return.
- `vscode/src/vs/workbench/electron-browser/multiplexer/workingAreaSashes.ts` — sash dragging & track weight redistribution.
- `vscode/src/vs/workbench/electron-browser/multiplexer/projectCombination.contribution.ts` — `PROJECT_HANDLE_MIME`, status-bar handle, `transferProject`, `capture`/`restore`/`validateDestination`/`cancel` phases.
- `vscode/src/vs/workbench/electron-browser/multiplexer/projectTerminalHandoff.ts` — transactional terminal lease/detach/reattach/rollback.
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts` — `projectCommand` (`prepareProject`, `commitProject`, `cancelProject`, `recoverProject`, `projectRecoveries`), `dockSurface`, `place`, `sash`.
- `vscode/src/vs/workbench/contrib/terminal/browser/{terminalService,terminalEditorService,terminalProcessManager}.ts` — `requestDetachInstance`, `acceptDetachInstanceReply`, `detachFromProcess`, `reattachForTransfer`.

## Caveats & Edge Cases

- **PTY hygiene:** Use the harness's deterministic Node PTY fixture (`node.exe` + `terminal.cjs` echoing its PID + unique marker string, no `cmd.exe`/PowerShell profile startup) so PID checks are exact and never flash console windows. Dispose every fixture terminal in `finally` blocks.
- **Dirty-close veto timing:** During combine/detach rollback testing, confirm that vetoing source close does NOT kill the detached original terminal process (regression guard for `F-004` from `2026-12-13_project-testing.md`) and cleans up or rolls back the destination cleanly without leaving a stuck `isProjectTransferPending` reservation.
- **Stale edit mid-handoff:** Mutating an editor buffer or selection in the source window while handoff is in flight must trigger final verification veto rather than silently losing the newer edit.
- **Repeated combine → detach → combine cycle:** Perform at least a full roundtrip (`Standalone -> Working Area -> Standalone -> Working Area`) with the same live PTY PID and dirty diff/Unicode editors to catch leaked leases, stale journal entries, or uncleared `terminal.transfer.token` state.
- **Quadrant 4 (`Standalone <-> Working Area`) DOM vs. Electron `DataTransfer`:** When simulating cross-window terminal drag between two `WebContents`, populate the exact MIME types VS Code's `dragstart` emits (`Terminals`, `CodeEditors`, and — when originating from a Working Area tile — `OWNER_MIME`) so both `workingAreaDocking.ts` and `terminalEditorService.ts` see realistic payloads.

## Potential Gaps & Pitfalls (with Recommendations)

1. **Pitfall: Quadrant 4 (`Standalone -> Working Area` center drop) bypassing `workingAreaDocking.ts`.**
   - In `workingAreaDocking.ts:81`, cross-project center rejection checks `if (owner && owner !== client.snapshot?.tileId ...)`. A terminal dragged from a **standalone** window has NO `OWNER_MIME` (`owner === ''`), so it skips that check and falls through to stock VS Code editor drop handling, which may invoke `requestDetachInstance` or silently fail/leak!
   - **Recommendation:** Explicitly test this exact drop path in Quadrant 4, observe what happens to both windows' terminal lists and the PTY process, document the exact finding, and fix any crash, orphaned PTY, or silent PID loss (adding a Tier-1 regression test).
2. **Pitfall: Dropping `WORKING_AREA_TILE_MIME` onto a standalone window or empty area.**
   - Verify whether `projectCombination.contribution.ts` or stock editor drop handlers react unexpectedly to `WORKING_AREA_TILE_MIME` outside a Working Area.
   - **Recommendation:** Include explicit negative assertions checking standalone windows remain completely unchanged (same workspace, editors, terminals, zero unhandled rejections).
3. **Pitfall: Non-deterministic drag timing / auxiliary window readiness races.**
   - Auxiliary surface creation (`workingAreaSurfaces.ts`) and detached window startup (`window.ready()`) are asynchronous; asserting immediately after dispatching `drop` causes flakes.
   - **Recommendation:** Wait on concrete observable invariants (e.g., `!s.creating.has(id)`, `window.vscodeWindowId` readiness, `terminal.processId` match, `isProjectTransferPending === false`) with explicit 30s bounded timeouts, never fixed sleeps.

## Ordered Implementation Steps

1. Extend `_review/deep-working-area-testing/` with Phase 04 scenario modules:
   - `scenario-terminal-drag.cjs` (Quadrants 1, 2, 3, and 4 with live Node PTY PID + output buffer oracles);
   - `scenario-project-drag-same-window.cjs` (header drags across all directions, sash resizes, placement controls, layout persistence, zero-restart PID/dirty checks);
   - `scenario-project-combine-detach.cjs` (status-bar `Project` handle drag combine, Command Palette combine & detach, full roundtrip `Standalone -> WA -> Standalone -> WA`, dirty Unicode + split groups + diff/side-by-side + live PTYs);
   - `scenario-project-drag-negative-recovery.cjs` (cancel, native dirty-close veto/rollback, mid-handoff edit veto, duplicate live project, unsupported custom terminal/editor, cross-process `processId`, concurrent handoff rejection, interrupted handoff recovery, non-WA window drop, tile-header external drop).
2. Run all Phase 04 scenarios on the isolated private desktop and capture full structured receipts (`result.json`, `cleanup.json`, safety audit, and exact Quadrant 4 behavior log).
3. Triage and fix every confirmed bug (crashes, leaked/orphaned PTYs, lost PIDs, rollback regressions, journal leaks, uncaught rejections), adding permanent Tier-1 regression tests in `vscodium` for each fix.
4. Recompile `vscode/` and re-run all Phase 04 scenarios until every supported path passes and every unsupported/negative path fails closed cleanly with zero leaked processes.

## Verification Checks

- All Phase 04 private-desktop receipts pass with `0` safety violations, `0` leaked PTYs (`cleanup.json`), and `protocolCommandUnchanged: true`.
- Exact observed behavior of all 4 terminal-drag quadrants is recorded with PID/state evidence for the Phase 06 report.
- Every bug fixed has a matching green Tier-1 regression test in `vscode/test/unit/electron/` or `electron-main/`.
