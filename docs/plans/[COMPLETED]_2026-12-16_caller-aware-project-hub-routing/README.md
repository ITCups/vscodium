# Caller-Aware Project Hub Routing & Multi-Working-Area Support

- **Urgency:** high
- **Detail:** detailed

## Summary

Fix Project Hub click routing so clicking a project in the Project Hub extension opens in the caller's window instead of jumping to a background Working Area window, while supporting multiple independent Working Area windows per VSCodium process.

### Problem (Verified Reproduction)
In `_review/deep-working-area-testing/runs/repro-hub-click-804eb8f9/result.json`:
1. Clicking a project in Project Hub from a standalone workspace window (`proj-b`) when no Working Area exists spawns a new separate Working Area window (`id=3`) instead of opening in the same window.
2. When a Working Area window (`id=3`) exists in the background, clicking a project in Project Hub from a standalone window (`id=2`) routes to background window `id=3`, opens the project there, and steals focus to window `id=3`, leaving window `id=2` untouched.

## Key Decisions (from `grill-me`)

1. **Exact-project deduplication first** (unless `destination === 'newInstance'` or `'newWindow'`): if the target project (same workspace URI, remote authority, and profile) is already open in any standalone window or any Working Area tile, focus that existing window (and activate that tile if inside a Working Area).
2. **Caller-aware routing for new projects (not already open anywhere):**
   - **Working Area window (host or tile):** open as a tile in **that exact Working Area**.
   - **Empty standalone window (`!caller.openedWorkspace`):** adopt **that same empty window** in-place as a new independent Working Area host (`openShell(caller)`) and open the project as its first tile — even when another Working Area already exists in the background.
   - **Workspace-bearing standalone window (`caller.openedWorkspace`):**
     - Plain click (`destination: 'workingArea'`, `focus: 'activate'`): replace/open the project in **that same standalone window** (delivering any `resourceUri`/`agent` after reload).
     - `Ctrl+click` (`focus: 'preserve'`): open in a new background standalone window (`forceNewWindow: true, preserveFocus: true`) so the active workspace is not replaced unexpectedly.
     - `Shift+click` (`destination: 'newInstance'`): open in a new standalone window (`forceNewWindow: true, forceNewWindowForWorkspace: true`).
     - `Alt+click` (`destination: 'newWindow'`): unchanged (new standalone window).
   - **External / windowless open (CLI, protocol URL):** deduplicate first, then route to the most recently focused Working Area (or create a new one if none exists).
3. **Multiple independent Working Areas:** refactor `MultiplexerMainService` from a single `session` to per-host `sessions` (`Map<number, ShellSession>`), with independent per-host layout persistence keyed by host `backupPath` (migrating legacy `multiplexer.layout.v1` on first restore).
4. **Default `multiplexer.openFoldersInWorkingArea`:** change default from `'always'` to `'whenInWorkingArea'` so `File > Open Folder` / `Open Recent` in standalone windows also stay standalone.

## Explicit Non-Goals

- No automatic promotion of workspace-bearing standalone windows into Working Areas on Project Hub click.
- No multi-root folder appending in standalone windows.
- No Project Hub extension (`project_hub`) protocol changes required; `workbench.action.workingArea.open` already passes through IPC with `event.sender` (`windowId`).

## Cross-Phase Caveats & Invariants

- **Patch ownership:** All edits in `vscode/` must be reflected in `patches/90-project-multiplexer.patch` before committing so upstream patch re-application stays clean.
- **Tile identity & backup uniqueness:** `WindowsMainService.openEmbeddedWindow` enforces globally unique `descriptor.id` across all `embeddedWindows` (regardless of host). Multiple Working Areas share `embeddedWindows`, so tile UUIDs remain globally unique and `backupService.registerTileBackup` needs no schema change.
- **Unload safety:** Unload guards (`shell.registerUnloadGuard`) and `isUnloading` checks must remain strictly scoped per `ShellSession` so closing one Working Area never blocks or corrupts another Working Area.
- **No live-window interference:** All Electron E2E verification runs in the isolated private-desktop harness (`_review/deep-working-area-testing/launch.py`).

## Phases

| # | Phase | Status |
|---|---|---|
| 01 | [Multi-session MultiplexerMainService & per-host layout store]([COMPLETED]_phase01_multi-session-multiplexer-and-per-host-store.md) | done |
| 02 | [Caller-aware launch routing & openFoldersInWorkingArea default]([COMPLETED]_phase02_caller-aware-launch-and-folder-routing.md) | done |
| 03 | [Unit tests, Electron E2E verification, patch refresh & release]([COMPLETED]_phase03_tests-patch-rebuild-and-publish.md) | done |
