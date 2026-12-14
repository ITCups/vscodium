# Deep Testing & Bug-Fix Plan: Working Area Project Opening, Project Hub, Hub Notifier, and Terminal/Project Dragging

- **Urgency:** normal
- **Detail:** detailed

## Summary

Deeply verify — and fix confirmed defects in-scope across `vscodium`, `project-hub` (`0.16.0`), and `hub-notifier` (`0.11.0+16`) — all same-window project opening flows and same-/cross-window terminal and project dragging flows, including both local workspaces and live Remote-SSH workspaces against `homeserver` (`itcupsserver`).

This plan also closes a confirmed product/routing gap surfaced during discovery: adding a configurable enum setting (`multiplexer.openFoldersInWorkingArea`) so standard VS Code folder/workspace opens (`File -> Open Folder`, `Open Recent`, Welcome, `vscode.openFolder`, plain CLI reuse) route cleanly into the Working Area when appropriate while fixing the `windowsMainService.ts` host-window guard (`this.multiplexers.has(window.id)`).

## Key Decisions (from `grill-me`)

1. **Test + fix in-scope + re-test:** Fix confirmed defects across `vscodium`, `project-hub`, and `hub-notifier` as testing uncovers them, and re-run verification until green.
2. **Hybrid 3-tier verification architecture:**
   - **Tier 1:** Fast unit and real Electron main/renderer suites across all three repos (`vscodium`, `project-hub`, `hub-notifier`).
   - **Tier 2:** Expanded isolated private-desktop real-Electron + Project Hub `0.16.0` + local mock Hub/Tracker API + Hub Notifier launch-URI E2E harness under `_review/` (headless, unswitched private Windows desktop, protocol-handler fenced, Job-object cleanup).
   - **Tier 3:** Short surgical `checklist-page` solely for checks hidden automation physically cannot prove (physical Win32 cross-window mouse drag hit-testing, native OS foreground focus retention, visual chrome/drag-preview polish).
3. **Default same-window opening + new setting:**
   - Add `multiplexer.openFoldersInWorkingArea` enum setting with values `'whenInWorkingArea'` (default), `'off'`, and `'always'`.
   - Explicit `New Window` / `forceNewWindow` / `forceNewWindowForWorkspace` **always** opens a standalone window regardless of setting value.
   - Guard both embedded tiles (`embeddedWindows`) and multiplexer host windows (`multiplexers`) so a standard open never hijacks or overwrites a Working Area host window.
4. **Project Hub (`0.16.0`) + Tracker `EditorRouting` + Hub Notifier (`0.11.0+16`):**
   - Exercise Start Page, Sidebar, Quick Switcher, click modifiers (normal, Ctrl `focus:'preserve'`, Shift repeat, Alt `newWindow`), `newInstance`, exact file/directory `resourceUri` + outside-workspace disclosure, `omp`/`agy` agent launch (`default` vs `project` terminal + approval), external `vscodium-insiders://working-area/open` links, Remote-SSH checkout/alias routing, and offline/non-Working-Area fallback.
   - Exercise Agent Tracker `EditorRouting` (window registration, claim/route/focus/receipt, Working Area compatibility) against an isolated local mock Tracker server.
   - Exercise Hub Notifier explicit launch choices, v1 desktop/phone relay capabilities, and end-to-end launch handoff into VSCodium Working Area.
5. **Terminal dragging (all 4 quadrants):**
   - Test (1) intra-project, (2) cross-project within same Working Area, (3) Standalone ↔ Standalone, and (4) Standalone ↔ Working Area.
   - Report actual current behavior across all four quadrants first; fix crashes, leaks, orphaned PTYs, or lost-PID bugs without unilaterally changing ownership policy unless broken.
6. **Project dragging (same window & between windows):**
   - Deeply test all current paths (tile header reorder, sashes, placement controls; standalone status-bar `Project` handle combine, Command Palette combine & detach; dirty Unicode files, split groups, diff/side-by-side editors, live local & Remote-SSH native terminal PIDs, cancel, native dirty-close veto/rollback, duplicate/unsupported/cross-process rejection, recovery) and confirm unsupported drops fail closed without corruption.
7. **Live Remote-SSH (`live-system-safety`):**
   - Exercise real Remote-SSH against `itcupsserver` (`homeserver`, documented in `project-hub` at `docs/targets/host_home-server.md`) using dedicated disposable `/tmp/vscodium-deep-test-<uuid>/` folders created and cleaned up by the run.
8. **Persistence, rebuilds & deliverables:**
   - Persist clean reusable automated tests in each repo (`patches/90-project-multiplexer.patch` in `vscodium`, `vscode/src/*.test.ts` in `project-hub`, `app/test/*_test.dart` in `hub-notifier`); keep private-desktop E2E harness under `_review/`.
   - Persist `docs/audits/YYYY-MM-DD_project-testing*.md` (validated with `validate_test_report.py`), build a `look-page` dashboard under `_review/`, and deliver a surgical `checklist-page`.
   - Rebuild affected local artifacts (`VSCode-win32-x64` + companion VSIX, `project-hub` VSIX if changed, `hub-notifier` Windows build if changed) and prepare swap readiness for `VSCodium Insiders - Multiplexer`, **pausing before closing/swapping running desktop apps or publishing remotely**.

## Explicit Non-Goals

- No writes or test mutations against live `hub.itcups-forge.ru`, the live Agent Tracker database, or real production repos on `homeserver`.
- No net-new drag-to-detach UX for dragging a Working Area tile header out into a standalone window, and no OS Explorer folder drag-into-Working-Area feature work.
- No visible focus-stealing UI automation on the owner's active desktop.
- No automatic closing/restarting/swapping of the owner's running `VSCodium Insiders - Multiplexer` or `Hub Notifier` installations, and no remote release publication without explicit owner approval.

## Multi-Repo Scope (via `phub path <slug>`)

- **Primary repo (`vscodium`):** Current repository — `vscode/` source tree, `patches/90-project-multiplexer.patch`, `patches/91-vscodium-internal-links.patch`, `docs/usage.md`, `docs/audits/`, `VSCode-win32-x64/`, `_review/`.
- **Sibling repo (`project-hub`, locate via `phub path project-hub`):** `vscode/` extension (`0.16.0`), `web/src/host/` shared launch/working-area helpers, `docs/targets/host_home-server.md`.
- **Sibling repo (`hub-notifier`, locate via `phub path hub-notifier`):** `app/` Flutter desktop app (`0.11.0+16`), `app/lib/open/`, `app/lib/data/editor_requests.dart`, `app/test/`.
- **Reference repo (`agent-tracker`, locate via `phub path agent-tracker`):** Read-only schema reference for `/api/editor/windows` and `/api/editor/requests` mock server fidelity (no live tracker mutation).

## Cross-Phase Invariants & Caveats

- **Headless Windows isolation:** Every Electron, Node, Python, and Flutter process must run without flashing visible windows or stealing focus (`windowsHide: true`, `CREATE_NO_WINDOW`, unswitched private desktop via `_review/working-area-integration-smoke/launch.py` / `_review/hub-extension-regression/launch.py`). Never run raw `electron.exe`, installed apps, or protocol URLs directly against the owner's desktop.
- **Protocol handler fencing:** Never allow isolated Electron runs to overwrite the Windows `vscodium-insiders` protocol handler. Assert `protocolCommandUnchanged` on every private-desktop run.
- **Zero touch to running owner windows or shared state:** Every private-desktop run must pass isolated `--user-data-dir`, `--extensions-dir`, and isolated temp workspace directories, and use a local loopback mock Hub/Tracker HTTP server.
- **Patch layering hygiene:** Every edit under `vscode/` must be re-exported cleanly into `patches/90-project-multiplexer.patch` (or `91-vscodium-internal-links.patch` if link-routing related) and verified with both `git -C vscode apply --reverse --check` and forward-apply over upstream `00-*.patch`.
- **Honest verification limits:** Synthetic DOM `DragEvent`s and `guard.cjs`-intercepted focus/dialogs prove IPC, state machines, PTY PID retention, and UI event wiring, **not** physical Win32 cross-window pointer hit-testing or OS foreground focus. Always record that boundary honestly and route physical-OS-only checks to Phase 06's `checklist-page`.
- **Cross-repo commit hygiene:** Inspect `git status` in each touched repo before committing; stage only this task's files; never include untracked scratch artifacts or another session's edits.

## Phases

| # | Phase | Status |
|---|---|---|
| 01 | [Default Open Routing, Host Guard & `multiplexer.openFoldersInWorkingArea` Config]([COMPLETED]_phase01_default-open-routing-and-config.md) | done |
| 02 | [Tier-1 Deep Automated Suites & Bug Fixes (`vscodium`, `project-hub`, `hub-notifier`)]([COMPLETED]_phase02_tier1-automated-suites-all-repos.md) | done |
| 03 | [Tier-2 Private-Desktop E2E: Default Opens, Project Hub `0.16.0`, `EditorRouting` & Hub Notifier]([COMPLETED]_phase03_private-desktop-e2e-opening-and-hub.md) | done |
| 04 | [Tier-2 Private-Desktop E2E: Terminal Dragging (4 Quadrants) & Project Dragging / Combine / Detach]([COMPLETED]_phase04_private-desktop-e2e-terminal-and-project-drag.md) | done |
| 05 | [Live Remote-SSH Deep Verification against `homeserver` (`live-system-safety`)]([COMPLETED]_phase05_live-remote-ssh-homeserver.md) | done |
| 06 | [Patch Sync, Local Rebuilds, Persisted Report, Dashboards & Surgical `checklist-page`]([COMPLETED]_phase06_rebuilds-report-dashboards-and-checklist.md) | done |
