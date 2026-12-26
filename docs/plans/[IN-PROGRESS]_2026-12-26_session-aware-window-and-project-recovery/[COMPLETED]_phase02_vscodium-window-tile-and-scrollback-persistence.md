# Phase 02 — VSCodium Window, Closed-Tile & Per-Project Snapshot Persistence

- **Target Repository:** `vscodium` (this checkout; `phub path vscodium`)
- **Detail:** exhaustive
- **Prerequisites:** None (can be developed in parallel with Phase 01; Phase 03 wires `asess recover` on top of Phase 01 + Phase 02's snapshot schema).

---

## Goal and Scope

Make closing and reopening VSCodium windows, Working Area project tiles, and project folders completely lossless across editors, dirty/untitled buffers, cursor/scroll view-state, and terminal split layouts + scrollback:

1. **Auto-restore last window on app relaunch:** Launching VSCodium after closing the last Working Area or standalone project window (`X`) restores that window intact instead of dropping into an empty `Project Hub | Atlas` Starter host.
2. **Per-Project Workspace Snapshot Store (`ProjectSnapshotsStore`) + Closed-Tile History (`ClosedTilesStore` & `Reopen Closed Tile`):**
   - Closing any window (`X`) or individual Working Area project tile (`×`) persists a per-project `ClosedProjectState` v2 snapshot keyed by `(profileId, remoteAuthority, canonicalWorkspaceUri)`.
   - Reopening that project folder later (via `+ Project`, Project Hub, Hub Notifier, Agent Tracker, or `phub open`) restores its saved files, dirty/untitled buffers, editor view-state, and terminal split panes + scrollback.
   - Closing an individual project tile (`×`) also pushes onto `ClosedTilesStore` so `Working Area: Reopen Closed Tile` (menu, Command Palette, and `Ctrl+Shift+T` fallback when the active project has no closed editor tab) restores the tile in its prior split position.
3. **Silent hot-exit backup on both window close (`X`) and tile close (`×`):** Flush dirty text models and untitled buffers to retained workspace/tile backups silently without blocking `Save / Don't Save / Cancel` prompts, and rehydrate them dirty on reopen.
4. **Resilient file restoration, editor view-state & bounded terminal scrollback:**
   - Never abort restoring a window or project when one or more saved files were deleted/renamed on disk; skip missing files and show one non-blocking warning notification.
   - Restore untitled editors, side-by-side/diff editors, per-editor cursor/scroll `viewState`, and bounded terminal scrollback (`<= 64 KiB` / last `500` lines per terminal).
   - Preserve workspace-scoped storage keys (or migrate bindings across `allocateClosedWindowDestination`) so restored tiles never orphan persisted terminal state.

---

## Codebase Anchors (`phub path vscodium`)

Note: Edit inside `vscode/src/...` (the patched VS Code source tree) and regenerate/update the corresponding numbered patch under `patches/` (`95-working-area-startup-history.patch` or a new `100-session-aware-window-project-recovery.patch` following repo patch conventions).

- `vscode/src/vs/platform/multiplexer/electron-main/workingAreaStartup.ts`:
  - `shouldSeedWorkingArea(request, restoring, hasFiles, remote)` — currently seeds Starter pages when `windowsStateHandler` has `0` restored windows after a manual last-window close on Windows/Linux if `window.restoreWindows` did not retain the last closed Working Area.
- `vscode/src/vs/platform/windows/electron-main/windowsStateHandler.ts` & `windowsMainService.ts`:
  - `onBeforeCloseWindow` / `lastActiveWindow` retention on Windows/Linux when the final window closes via `X` (`quitRequested === false` at `onBeforeCloseWindow` time before `window-all-closed` quits the app!).
- `vscode/src/vs/platform/multiplexer/common/closedTerminalState.ts`:
  - `ClosedShell`, `ClosedInput`, `ClosedProjectState` (`version: 1` -> extend to `version: 1 | 2`), `parseClosedProjectState(...)` strict allow-list validator (`512 KiB` -> raise to `2 MiB` per project with `64 KiB` per-terminal scrollback cap).
- `vscode/src/vs/platform/multiplexer/common/closedWindows.ts` & `electron-main/closedWindowsStore.ts` & `electron-main/closedWindowsController.ts`:
  - `ClosedWindowRecord`, `allocateClosedWindowDestination(record)`, `ClosedWindowsStore` (`multiplexer.closedWindows.v1`), `ClosedWindowsController` (`capture`, `restore`).
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts` & `tileWorkbenchView.ts`:
  - Tile close command (`case 'close':`), `cleanupEmbeddedWindow`, `BackupMainService.registerTileBackup`, and tile add/open flow (`case 'add':` / `case 'open':` / `case 'launch':`).
- `vscode/src/vs/workbench/electron-browser/multiplexer/closedProjectCapture.ts`, `closedProjectRestore.ts`, & `closedWindow.contribution.ts`:
  - `captureClosedProject(...)`, `ClosedProjectRestore.restore(...)`, `openFile(...)`, and `vscode:closedWindowRequest` IPC handlers.

---

## Explicit Contracts & Schema Sketches

### 1. `ClosedProjectState` v2 Schema (`closedTerminalState.ts`)
Maintain 100% backwards compatibility with `version: 1` snapshots stored on disk while adding `version: 2` fields:

```ts
export interface PersistedShellAgentBinding {
	readonly sessionId: string;          // canonical UUID
	readonly agent: 'agy' | 'omp';
	readonly writable: boolean;
	readonly brokerId?: string;          // /^[a-zA-Z0-9_-]{6,64}$/
	readonly origin?: 'bg' | 'fg';
	readonly activeAtClose: boolean;     // false when state=exit or manual Ctrl-\ d detach occurred before close
	readonly exited?: boolean;           // true when state=exit (preserves sticky Ended badge without auto-resume)
}

export interface ClosedShell {
	readonly id: string;
	readonly title?: string;
	readonly cwd?: string;
	readonly remoteAuthority?: string;
	readonly reconnect?: { readonly processId: number; readonly terminalId: string };
	readonly scrollback?: string;        // v2: sanitized VT/text replay <= 64 KiB (max 500 lines)
	readonly agentBinding?: PersistedShellAgentBinding; // v2: consumed by Phase 03
}

export interface ClosedEditorViewState {
	readonly cursorLine?: number;
	readonly cursorColumn?: number;
	readonly scrollTop?: number;
}

export type ClosedInput =
	| { readonly kind: 'file'; readonly uri: string; readonly viewState?: ClosedEditorViewState }
	| { readonly kind: 'untitled'; readonly backupId: string; readonly associatedUri?: string; readonly languageId?: string; readonly viewState?: ClosedEditorViewState }
	| { readonly kind: 'diff'; readonly originalUri: string; readonly modifiedUri: string; readonly viewState?: ClosedEditorViewState }
	| { readonly kind: 'terminal'; readonly id: string }
	| {
		readonly kind: 'area';
		readonly files: readonly (string | { readonly kind: 'file' | 'untitled' | 'diff'; readonly uri?: string; readonly backupId?: string; readonly originalUri?: string; readonly modifiedUri?: string; readonly languageId?: string; readonly viewState?: ClosedEditorViewState })[];
		readonly activeFile: number;
		readonly terminals: readonly string[];
		readonly terminalLayout?: ClosedAreaLayout;
		readonly utility: 'files' | 'terminal' | 'output' | 'ports' | 'problems';
		readonly standaloneUtility?: 'output' | 'ports' | 'problems';
	};
```

### 2. Per-Project Snapshot & Closed-Tile Stores
- **`ProjectSnapshotsStore` (`multiplexer.projectSnapshots.v1` in `IStateService`):**
  - Key: `${profileId}::${remoteAuthority ?? 'local'}::${extUriBiasedIgnorePathCase.getComparisonKey(workspaceUri)}`.
  - Cap: LRU `64` projects per profile (`<= 32 MiB` total state guard; evict oldest unused snapshots first).
  - Written whenever: (a) a tile closes via `×`, (b) a Working Area or Standalone window closes via `X`, or (c) periodic debounced renderer state sync updates an open project (`ClosedWindowRenderers`).
  - Consumed whenever: a project folder/workspace is opened into a Working Area tile or standalone window (when not already open elsewhere) and `closedWindowRestore` is not already driving an explicit window-history restore.
- **`ClosedTilesStore` (`multiplexer.closedTiles.v1` in `IStateService`):**
  - Stores last `20` individually closed Working Area tiles per profile (`{ entryId, closedAt, hostHintId, descriptor, dropHint, state: ClosedProjectState, retainedBackupPath? }`).
  - Consumed by `Working Area: Reopen Closed Tile` and surfaced to Project Hub Start Page (Phase 05) and Hub Notifier (Phase 06).

---

## Ordered Implementation Steps

1. **Fix Last-Window Close Auto-Restore on App Relaunch:**
   - Trace `WindowsStateHandler` (`src/vs/platform/windows/electron-main/windowsStateHandler.ts`): on Windows/Linux, clicking `X` on the last remaining window fires `onBeforeCloseWindow` *before* `app.on('window-all-closed')` sets `quitRequested`. Ensure the final closed window (both Working Area empty-host-with-backup and Standalone workspace window) is retained as `lastActiveWindow` (with its `MultiplexerLayoutStore` host layout intact!) and reconciled via `finishClosedWindowStartup` so launching VSCodium restores that exact Working Area / window instead of seeding an empty Starter host.
   - Keep `New Window` (`Ctrl+Shift+N` / menu / `--new-window`) seeding the `Project Hub | Atlas` Starter Working Area as before.
2. **Silent Hot-Exit Backup on Tile Close (`×`) and Non-Last Window Close (`X`):**
   - In `WorkingCopyBackupTracker` / workbench `BeforeShutdownEvent` handling for multiplexer tiles and closing windows: treat manual tile closure (`×`) and manual window closure (`X`) with `HotExitConfiguration.ON_EXIT_AND_WINDOW_CLOSE` semantics when `multiplexer.hotExitOnClose` (new setting, default `true`) is enabled:
     - Ensure all dirty file working copies and untitled working copies flush to the workspace/tile backup store (`IBackupFileService.backup(...)`) *before* renderer unload completes, without showing the modal `Save / Don't Save / Cancel` veto dialog.
     - Associate the backup folder path / workspace backup ID with both `ProjectSnapshotsStore` and `ClosedWindowsStore` / `ClosedTilesStore` (retaining `BackupMainService.registerTileBackup` so `Recover Retained Tile Backup` continues listing any unopened dirty tile backups!).
     - When reopening that window, closed tile, or project folder, bind the restored tile/window to the retained backup folder (or copy/adopt backed-up working copies into the destination tile's `workspace.id` backup directory before `IWorkingCopyBackupService` restores) so dirty edits and untitled tabs reappear automatically with their unsaved markers intact!
3. **Upgrade `closedTerminalState.ts`, `closedProjectCapture.ts`, and `closedProjectRestore.ts` to v2:**
   - **Scrollback capture & replay:** Extract the last `<= 500` lines (`<= 64 KiB` UTF-8) from `ITerminalInstance.xterm` buffer (or `CwdDetection` / serializer text lines), strip unsafe OSC/DCS/APC device-control escape sequences (preserving basic SGR colors and newlines only!), and write them into the revived xterm display (`instance.xterm?.raw.writeln(...)` or initial `initialText` banner) *before* shell prompt / `asess recover` starts so visual context is immediately visible.
   - **Editor view-state & untitled/diff capture:** Capture `ICodeEditor.saveViewState()` cursor line/column & `scrollTop`, untitled backup IDs, and `DiffEditorInput` original/modified file URIs.
   - **Resilient `openFile`:** In `ClosedProjectRestore.openFile`: wrap `this.files.stat(resource)` so `FileOperationResult.FILE_NOT_FOUND` (or `FILE_NOT_DIRECTORY` / deleted path) logs and records the skipped URI instead of throwing; after restoring all surviving tabs, if `skippedFiles.length > 0`, show one `this.notifications.warn(...)` toast naming up to 3 skipped basenames (`+N more`). Keep transport/SSH offline failures (`!remoteEnv`) as hard retryable errors so an offline SSH host never silently wipes all remote file tabs!
   - **Preserve tile identity on single-instance restore:** In `allocateClosedWindowDestination` (`closedWindows.ts`), preserve original `tile.id` when no live `embeddedWindows` currently uses `tile.id` (minting a fresh UUID *only* on actual collision with an already-open tile!), and copy `vscodium.terminalAttention.bindings.v1` when remapping is required.
4. **Implement `ProjectSnapshotsStore`, `ClosedTilesStore`, and `Working Area: Reopen Closed Tile`:**
   - Capture project state immediately before tile removal (`case 'close':` in `MultiplexerMainService`) and window close (`ClosedWindowsController.capture`).
   - Hook `ProjectSnapshotsStore` into `MultiplexerMainService` project tile startup (when adding/opening a project folder not currently open) and standalone folder open: send `vscode:projectSnapshotRestore` to `ClosedWindowContribution` to rehydrate files, view-state, terminal splits, scrollback, and (in Phase 03) agent bindings.
   - Register `workbench.action.workingArea.reopenClosedTile` in Working Area menus and bind `Ctrl+Shift+T` (`Cmd+Shift+T` on macOS) with a `when` clause (`inWorkingArea && !canReopenClosedEditor`) so pressing `Ctrl+Shift+T` reopens closed editor tabs first and reopens the last closed Working Area tile once editor tab history in that tile is empty!

---

## Caveats, Pitfalls & Per-Case Escalation Branches

- **Pitfall 1 — Offline Remote-SSH host vs genuinely deleted remote file:**
  - *Problem:* If `ssh-remote+itcupsserver` drops mid-restore, `files.stat(uri)` throws an error. Treating *every* `stat` error as a deleted file would wipe all open tabs of a remote project when Wi-Fi/SSH hiccups!
  - *Decision branch:* Check `toFileOperationResult(error) === FileOperationResult.FILE_NOT_FOUND` **after** verifying `await this.remote.getRawEnvironment()` succeeded. Any non-`FILE_NOT_FOUND` error (timeout, `ECONNREFUSED`, permission/offline error) **must still fail closed and keep the snapshot intact for `Retry`**.
- **Pitfall 2 — Dirty backup collision when the same folder is forced open in two separate instances (`Open another instance`):**
  - *Decision branch:* Only bind/consume the retained dirty workspace backup for the **first** (primary) instance of `(profileId, remoteAuthority, workspaceUri)`. Secondary duplicate instances (`newInstance`) must start with a distinct transient backup path and never steal or overwrite the primary instance's unsaved backup.
- **Pitfall 3 — Scrollback escape-sequence injection:**
  - *Guardrail:* Never replay raw arbitrary terminal output containing `OSC` (`\x1b]`), `DCS` (`\x1bP`), `CSI ... t` window ops, or bracketed-paste triggers. Sanitize scrollback strictly to printable UTF-8, `\r`, `\n`, `\t`, and SGR color codes (`\x1b\[[0-9;]*m`).
- **Escalation branch:** If bypassing the dirty-close modal on `TileWorkbenchView` unload conflicts with an unavailable/crashed renderer (`!contents || contents.isCrashed()`), **preserve the existing native safety rule** (`docs/usage.md`: *"An unavailable/crashed renderer requires explicit native approval; it is never treated as clean"*): never auto-close a crashed renderer silently if its last dirty checkpoint was not confirmed flushed!

### Explicit Anti-Patterns ("Do Not…")
- **Do NOT** delete a `ClosedWindowRecord`, `ClosedTileRecord`, or `ProjectSnapshot` *before* the destination renderer returns `{ ok: true }` from `restore(...)` — failed or interrupted restores must leave the snapshot intact for retry.
- **Do NOT** exceed `2 MiB` per serialized `ClosedProjectState` or block the Electron main thread with synchronous disk writes (`IStateService` batches atomic writes asynchronously).

---

## Automated Regression Tests & Verification Cues

1. **Unit & Electron-main / browser tests (`vscodium/vscode`):**
   - `src/vs/platform/multiplexer/test/common/closedTerminalState.test.ts`:
     - v1 -> v2 backwards-compatibility roundtrip; v2 `agentBinding`, sanitized `scrollback` (rejecting raw `\x1b]6337` or control chars inside `scrollback`!), `untitled`, `diff`, and `viewState` validation; `> 2 MiB` payload rejection.
   - `src/vs/platform/multiplexer/test/electron-main/closedWindows.test.ts`:
     - Last-window close on Windows/Linux preserves Working Area for next cold startup; `ProjectSnapshotsStore` LRU eviction & profile isolation; `ClosedTilesStore` push/pop & failed-restore retention; `allocateClosedWindowDestination` keeps non-colliding `tile.id`.
   - `src/vs/workbench/electron-browser/multiplexer/test/closedProjectState.test.ts`:
     - Missing-file resilience: 3 saved files where file #2 returns `FILE_NOT_FOUND` -> restores files #1 & #3, restores terminals, emits 1 warning toast, does **not** throw.
     - Transport error on file #2 -> throws retryable error without consuming snapshot.
     - Scrollback + cursor/scroll `viewState` + dirty/untitled backup restoration.
2. **Verification commands:**
   - Run focused Mocha unit tests via `./vscode/scripts/test.bat --grep "Closed project|Recently closed|Working Area|Multiplexer"` (with hidden/headless Electron test flags).
   - **Failure cue:** If `ensureNoDisposablesAreLeakedInTestSuite()` fails in `closedProjectState.test.ts`, check `DisposableStore` cleanup on skipped `openFile` branches and `ProjectAreaEditorInput` error rollback.
