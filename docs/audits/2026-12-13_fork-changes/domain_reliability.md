# Reliability & Concurrency Findings

### F-002 — `CrossRuntimeFileTransfer` permanently deadlocks tile/window close when pickers exceed 60 s or `release()` fails
- **Domain:** reliability
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved (`c19feb0`)
- **Location:** `vscode/src/vs/platform/multiplexer/electron-main/crossRuntimeFileTransfer.ts:130-152,177-202,205,210-222,247`; `vscode/src/vs/workbench/electron-browser/multiplexer/crossRuntimeFileClient.ts:43-53,63-69`; `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts:632-649` (`patches/90-project-multiplexer.patch:2397-2419,2444-2514,11768-11794`)
- **Promoted-to:** *(none)*
- **Evidence:** `RuntimeEndpoint.call()` applies a hard 60,000 ms timeout (`:146`) to every RPC, including user-paced interactive dialogs (`pickSource`, `pickDestination`, `confirm`, `refresh` at `:180,186,192,197`). In `CrossRuntimeFileClient`, `release` sets `current.closed = true` but chains onto `current.queue` behind the open modal dialog (`crossRuntimeFileClient.ts:44`), so `release()` stalls behind the picker and also times out at 60 s. Furthermore, if a tile closes or crashes mid-transfer (`call()` does not listen to `destroyed`/`render-process-gone`), `this.contents.isDestroyed()` immediately rejects `release()` with `CancellationError` (`:132`). Any rejected `release()` adds the tile ID to `this.unsafeTiles` (`:222`), which is never cleared anywhere in the class. `cancelAndJoin()` (`:247`) throws whenever `unsafeTiles` is non-empty, causing `MultiplexerMainService`'s unload guard (`multiplexerMainService.ts:645-648`) to veto tile close, host close, and app quit.
- **Impact:** Spending >60 s in a file picker/confirmation dialog, cancelling while a dialog is open, or hitting a tile crash/close mid-transfer permanently poisons `unsafeTiles`, blocking future transfers (`:205`) and permanently preventing closing the host window or quitting VSCodium until force-killed.
- **Recommendation:** Exempt interactive prompts (`pickSource`, `pickDestination`, `confirm`, `refresh`) from the 60 s I/O timeout and execute them outside the file-handle `current.queue`; handle `release` out-of-band when no file handle is open; treat destroyed/crashed `WebContents` in `release()` as already released and clear `unsafeTiles.delete(tileId)` on tile close/reload; subscribe to `destroyed`/`render-process-gone` in `RuntimeEndpoint.call()`.

### F-003 — `LifecycleMainService.closeForTransfer` permanently locks window close/quit on `prepareUnload()` throw or renderer failure
- **Domain:** reliability
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved (`c19feb0`)
- **Location:** `vscode/src/vs/platform/lifecycle/electron-main/lifecycleMainService.ts:532-646` (`patches/90-project-multiplexer.patch:938-1052`)
- **Promoted-to:** *(none)*
- **Evidence:** Line 576 inserts `this.transferCloseByWindow.set(window.id, operationId)`, and `unload()` (`:645`) unconditionally vetoes all close/quit attempts while `transferCloseByWindow.has(window.id)` is true. Three failure paths leak this lock:
  1. If `window.prepareUnload()` throws (`:626-635`), `catch (error) { record.fail(String(error)); }` never calls `window.cancelUnload()`, `release()`, or `scope.dispose()`.
  2. If the renderer replies `'failed'` (or `'vetoed'` after `willEntered`), `TransferCloseRecord.acceptRenderer` transitions to `state = 'failed'`, matching neither branch in `reply()` (`:606-620`), so `release()`, `window.cancelUnload()`, and `scope.dispose()` never run.
  3. On `onDidDestroy` (`:582`), `release()` runs without `scope.dispose()`, leaking channel listeners. On retry (`:536`), if `verifyDestination()` rejects after the renderer already replied `'willEntered'`, `.catch()` (`:558-563`) calls `record.acceptRenderer('vetoed')` and disposes `scope`, dropping `'willCompleted'` so `window.close()` is never invoked after shutdown already ran.
- **Impact:** A `prepareUnload()` error or renderer shutdown error permanently prevents closing that window or quitting VSCodium and leaks IPC listeners; a retry race leaves a shut-down renderer open indefinitely.
- **Recommendation:** Call `window.cancelUnload(); release(); scope.dispose();` when `prepareUnload()` throws or `record.snapshot.state === 'failed'` before `willEntered`; dispose `scope` in `onDidDestroy` on terminal state; in `request()`'s `.catch()`, skip `acceptRenderer('vetoed')`/`scope.dispose()` if `record.snapshot.willEntered` is already true.

### F-004 — Single truncated `.pending` or corrupt file in `ProjectCombinationJournal` bricks crash recovery for all operations
- **Domain:** reliability
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved (`c19feb0`)
- **Location:** `vscode/src/vs/platform/multiplexer/electron-main/projectCombinationJournal.ts:21-47`; `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts:428-430,553` (`patches/90-project-multiplexer.patch:3825-3851,3048-3050,3173`)
- **Promoted-to:** *(none)*
- **Evidence:** `persist()` writes `<opId>.<uuid>.pending` before renaming to `.json`, and interrupted `.pending` files are never deleted. Unlike `CrossRuntimeFileJournal.read()` (`crossRuntimeFileJournal.ts:43-50`), which sorts filenames and isolates per-file parse errors into `{ path, error }` records, `ProjectCombinationJournal.read()` (`:41-45`) runs unguarded `JSON.parse()` inside the loop without sorting or deduplicating. When both `.pending` and `.json` coexist, `read()` returns duplicate records in filesystem order, and `recoverProject` (`multiplexerMainService.ts:553`) uses `.find(...)` non-deterministically.
- **Impact:** A single crash mid-write leaves a truncated `.pending` file that permanently throws `SyntaxError` in `projectRecoveries` and `recoverProject`, blocking recovery of all valid unsaved-editor backups until manual disk cleanup; coexisting `.pending`/`.json` files can pick stale checkpoints.
- **Recommendation:** Extract a shared atomic-journal helper with per-file `try/catch` error isolation (mirroring `CrossRuntimeFileJournal`), deterministic filename sorting, and `.json` precedence over `.pending` per `operationId`.

### F-005 — Pre-capture/capture failure in `commitProject` always fails cleanup `'cancel'` and writes un-clearable `recoveryRequired` backup
- **Domain:** reliability
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved (`c19feb0`)
- **Location:** `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts:465-479,530-542,582`; `vscode/src/vs/workbench/electron-browser/multiplexer/projectCombination.contribution.ts:305-313,456-460`
- **Promoted-to:** *(none)*
- **Evidence:** On any error before `operation.backup.state` is populated (including pre-capture validation checks at `:469-476` or `capture` rejecting on an unsupported terminal/custom editor at `:478`), `catch` enters `if (!operation.backup.state)` (`:531`) and calls `await this.combinations.request(prepared.source, 'cancel')` (`:535`). In `ProjectCombinationContribution.handle` (`:305-312`), the `'cancel'` branch unconditionally returns `this.currentState()`, which throws `new Error('Project snapshot is unavailable')` whenever `this.state` is `undefined` (`:457`). Thus cleanup `'cancel'` always rejects, skipping `this.projectOperations.delete(command.operationId)` and persisting `operation.backup` with `phase: 'recoveryRequired'` and `state: ''`. Invoking `recoverProject` calls `request(source, 'cancel')` (`:582`), throwing the same error again.
- **Impact:** Every rejected `commitProject` (including normal aborts like unsupported terminal/editor or duplicate open window) leaks an entry in `this.projectOperations` and writes a permanent, un-clearable `recoveryRequired` record that pollutes `projectRecoveries` forever.
- **Recommendation:** In `ProjectCombinationContribution.handle` for `phase === 'cancel'`, return `''` when `!this.state` instead of throwing in `currentState()`; avoid inserting into `this.projectOperations` or sending `'cancel'` for pre-capture validation errors (`:469-476`) before `capture` runs.

### F-006 — QuickInput and custom modal Dialogs opened from a `HostedSurface` are immediately hidden by `MultiplexerWindow`
- **Domain:** reliability
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved (`c19feb0`)
- **Location:** `vscode/src/vs/workbench/electron-browser/multiplexer/tileWorkbenchLayout.ts:38-53`; `vscode/src/vs/platform/multiplexer/electron-main/multiplexerWindow.ts:75-84,188,265,281-291`; `vscode/src/vs/workbench/browser/layout.ts:210-214`; `vscode/src/vs/workbench/electron-browser/multiplexer/workingAreaSurfaces.ts:324-334,413-416`
- **Promoted-to:** *(none)*
- **Evidence:** `QuickInputController` and `BrowserDialogHandler` mount into `layoutService.activeContainer`, which resolves to the `HostedSurface`'s document container when focus is inside a `HostedSurface` (`layout.ts:210-214`). Simultaneously, the owner tile's `TileWorkbenchLayout` (`:48-51`) reacts to `dialogs.onWillShowDialog` and `quickInputService.onShow` by sending `vscode:multiplexerOverlay(true)` from the owner tile's `WebContents`. `MultiplexerWindow.layout()` (`:282-290`) then hides every `HostedSurface` (`surface.view.setVisible(false)`) while expanding the owner tile.
- **Impact:** Triggering QuickInput or a custom dialog from a `HostedSurface`—including its own "Layout" button (`workingAreaSurfaces.ts:329`) or "Return to Project" confirmation (`:414`)—renders the prompt inside an invisible, unclickable `WebContentsView` while `overlayOwners.size > 0` blocks tile activation and `Ctrl+Alt` navigation.
- **Recommendation:** Track whether `activeContainer` belongs to `mainWindow` or a specific `workingAreaSurfaceId` when emitting `vscode:multiplexerOverlay` so `MultiplexerWindow` keeps/expands the actual owning surface, or route dialogs/QuickInput for hosted surfaces into `mainWindow` while focusing `overlayOwner.getWebContents()`.

### F-012 — Combining into Working Area (`detach: false`) omits `projectTransferPending`, failing restore after source terminals detach
- **Domain:** reliability
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** normal
- **Status:** resolved (`c19feb0`)
- **Location:** `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts:480-494,499-504`; `vscode/src/vs/platform/windows/electron-main/windowsMainService.ts:1582-1597`; `vscode/src/vs/workbench/electron-browser/multiplexer/projectCombination.contribution.ts:380`; `vscode/src/vs/workbench/contrib/terminal/browser/terminalService.ts:291`; `vscode/src/vs/workbench/contrib/terminal/browser/terminalView.ts:145`
- **Promoted-to:** *(none)*
- **Evidence:** For `detach === true`, `multiplexerMainService.ts:482` passes `projectTransferPending: true` to `windowsService.open(...)`, suppressing automatic terminal reconnection (`terminalService.ts:291`) and default terminal auto-creation (`terminalView.ts:145`). For `detach === false` (combining into the Working Area), `multiplexerMainService.ts:489` calls `this.add(...)` -> `windowsMainService.openEmbeddedWindow(...)` (`:1582-1597`), which never sets `projectTransferPending: true` on `TileWindowConfiguration`. When `restore` runs (`projectCombination.contribution.ts:380`), it throws `'Destination already has terminals; refusing replacement'` if `this.terminals.instances.length > 0`—after source terminals have already been leased and detached (`:499-503`).
- **Impact:** Combining a project into the Working Area when the destination tile auto-creates or reconnects a terminal fails mid-handoff after detaching live source terminals, forcing `recoveryRequired`.
- **Recommendation:** Thread `projectTransferPending?: boolean` through `add()`/`start()`/`openEmbeddedWindow()` into `TileWindowConfiguration` for `commitProject`.

### F-016 — Hosted surface defects: closed `WebContentsView` leak, partial `mount()` leak, broken `activate` focus & overlay focus steal, bad transfer picker & duplicate header buttons
- **Domain:** reliability
- **Severity:** medium
- **Confidence:** confirmed
- **Urgency:** normal
- **Status:** resolved (`c19feb0` fixed `removeChildView`, `mount()` cleanup, `focusTile()` overlay/surface focus, and `!tile.ownerTileId` picker filter; 7dd1702 removed duplicate `'Close Tile'` header button in `WorkingAreaSurfaces.header()`, verified absent in repackaged `workbench.desktop.main.js`)
- **Location:** `vscode/src/vs/platform/multiplexer/electron-main/multiplexerWindow.ts:112-116,257-259,264-269,281-291`; `vscode/src/vs/platform/multiplexer/electron-main/hostedSurface.ts:33-42`; `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts:351-354`; `vscode/src/vs/workbench/electron-browser/multiplexer/workingAreaSurfaces.ts:85-90,259-306,323,335,405-425`; `vscode/src/vs/workbench/electron-browser/multiplexer/crossRuntimeFileActions.ts:121`
- **Promoted-to:** *(none)*
- **Evidence:**
  1. `createHostedSurface` (`multiplexerWindow.ts:112-116`) deletes from `this.surfaces` and calls `surface.dispose()` (which does not call `removeChildView`) *before* `removeTile()` -> `setLayout()`, leaking dead `WebContentsView` children on `host.win.contentView`.
  2. `WorkingAreaSurfaces.mount()` (`:263-305`) registers `this.entries` before moving editors/terminals or mounting views; if mounting throws, `part` stays open/hidden and `this.entries` remains populated, causing `close()` (`:407-425`) to prompt "Return this content to its project?" for an unmounted surface.
  3. `MultiplexerMainService` `case 'activate'` (`:351-354`) calls `session.shell.getTile(command.tileId)?.focus()` unconditionally—which returns `undefined` for `HostedSurface`s (never focusing them) and still focuses hidden tiles when `overlayOwners.size > 0` (`shell.activate()` returned early at `:265`). `MultiplexerWindow.layout()` also does not focus `overlayOwner` on overlay entry or restore focus on exit.
  4. `crossRuntimeFileActions.ts:121` filters `snapshot.layout.tiles` without `!tile.ownerTileId`, presenting hosted surfaces as transfer destinations (which then fail at `multiplexerMainService.ts:294-295`).
  5. `WorkingAreaSurfaces.header()` binds both `'Return to Project'` (`:323`) and `'Close Tile'` (`:335`) to identical `() => this.close(tile.id)`.
- **Impact:** Leaked `WebContentsView`s on surface close/failure, trapped or broken keyboard focus on surfaces and overlays, failing transfer destination choices, and confusing duplicate buttons.
- **Recommendation:** Detach `surface.view` via `removeChildView` in `closeSurface`/`HostedSurface.dispose()`; clean up `entries`/`lifetime`/`part.close()` in `mount()` `try/catch`; add `MultiplexerWindow.focusTile(tileId)` guarding `overlayOwners.size`, resolving both `surfaces` and `tiles`, and managing overlay entry/exit focus; filter `&& !tile.ownerTileId` in `crossRuntimeFileActions.ts:121`; deduplicate or differentiate Return vs Close actions.

### F-017 — Unbounded memory retention of closed windows, unsaved editor buffers (`projectOperations`, `transferCloses`), pending launches, and disposed `DisposableStore`s
- **Domain:** reliability
- **Severity:** medium
- **Confidence:** confirmed
- **Urgency:** normal
- **Status:** open *(partial: evicted settled entries from `projectOperations` on both close and rollback, cleared `pendingResourceLaunches` on tile removal and in `try/finally`, dropped `window`/`request` refs on `TransferCloseRecord.whenSettled`, and removed ephemeral `scope` from `this._store` in `LifecycleMainService`; `preparedProjects` close cleanup and remaining dynamic `this._register(new DisposableStore())` sites in `multiplexerWindow.ts`, `windowsMainService.ts`, `projectCombination.contribution.ts`, and `workingAreaSurfaces.ts` remain open)*
- **Location:** `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts:84,86,88,466,522-526,607-610,629,754`; `vscode/src/vs/platform/lifecycle/electron-main/lifecycleMainService.ts:258,541,565`; `vscode/src/vs/platform/multiplexer/electron-main/multiplexerWindow.ts:243`; `vscode/src/vs/platform/windows/electron-main/windowsMainService.ts:1545`; `vscode/src/vs/workbench/electron-browser/multiplexer/projectCombination.contribution.ts:353`; `vscode/src/vs/workbench/electron-browser/multiplexer/workingAreaSurfaces.ts:165-169,272`
- **Promoted-to:** *(none)*
- **Evidence:** `MultiplexerMainService.projectOperations` never evicts entries after `phase = 'closed'` or `'rolledBack'`, pinning closed `ICodeWindow` instances and full serialized `backup.state` unsaved text in RAM. `LifecycleMainService.transferCloses` never evicts settled entries and retains `window`, `contents`, and `verifyDestination` closures. `preparedProjects` and `pendingResourceLaunches` lack cleanup on window/tile close or `stat()` error (`multiplexer.contribution.ts:201` lacks `finally`). Dynamic per-item `DisposableStore`s registered via `this._register(new DisposableStore())` on app-lifetime singletons remain attached to parent `_store` after disposal.
- **Impact:** Progressive main- and renderer-process memory growth over long desktop sessions with repeated tile opens, retries, surface toggles, and project handoffs.
- **Recommendation:** Evict settled entries from `projectOperations` and retain at most compact status metadata in `transferCloses`; clear `preparedProjects`/`pendingResourceLaunches` on close and in `finally`; use `DisposableMap` or explicit `_store.delete()` for dynamic per-item stores.

### F-018 — Cross-runtime transfer 5x–7x sequential I/O amplification, `openRead`/`close` leak, unbounded SSH `HostQueue` starvation, and sync SSH config I/O
- **Domain:** reliability
- **Severity:** medium
- **Confidence:** confirmed
- **Urgency:** normal
- **Status:** open *(partial: 7dd1702 moved `openRead` inside `try` with `CancellationToken.None` close in `finally` in `crossRuntimeFileTransfer.ts` and added 120 s `raceTimeout` classifying startup/readiness hangs as `ProjectRestoreError('transient', ...)` in `multiplexerMainService.ts`; 5x–7x transfer I/O amplification refactor and async SSH config reading remain open)*
- **Location:** `vscode/src/vs/platform/multiplexer/electron-main/crossRuntimeFileTransfer.ts:43-62,96-118`; `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts:733-736`; `vscode/src/vs/platform/multiplexer/electron-main/projectRestoreScheduler.ts:134-145,172`; `vscode/src/vs/platform/multiplexer/electron-main/sshRestoreHostIdentity.ts:71,89`
- **Promoted-to:** *(none)*
- **Evidence:** `runCrossRuntimeTransfer` calls `transferTree()` 4 times for Copy (`:96,98,99,110`) and 7 times for Move (`:112,118`), streaming sequentially in 64 KiB IPC chunks with 1 chunk in flight (~700 MiB / ~11,200 sequential RPCs for a 100 MiB Move). In `transferTree()` (`:43-62`), an `openWrite` failure before `try` leaks `openRead`, and `finally` passes the cancelled `token` to `close`, skipping destination close on cancellation. In `MultiplexerMainService.start()` (`:733-735`), `tile.whenStarted`/`tile.ready()` are awaited with no timeout while `ProjectRestoreScheduler` queues all tiles for the same SSH host behind `host.tail` (`:134,144`). `SshRestoreHostIdentity.read()` (`:71,89`) runs synchronous `realpathSync`/`readFileSync`/`globSync` (up to 16 Include levels × 1 MiB) on the Electron main thread.
- **Impact:** Large SSH file transfers suffer severe latency amplification and timeout risk; a single hung remote tile permanently starves all other tiles queued on the same SSH host; sync SSH config reads can stall main-process IPC on slow/network home dirs.
- **Recommendation:** Move `openRead` inside `try` and pass `CancellationToken.None` to `close` in `finally`; compute digests inside the owning runtime where feasible; add a bounded startup timeout around `tile.whenStarted`/`tile.ready()` classifying timeouts as `transient` so `HostQueue` cannot starve; move SSH config reading to async or per-restore cache.

### F-019 — `distribute.py` & `extension.cjs` install/activation hazards: premature backup seed, missing timeout, fixed `.tmp`, seed error aborts command registration, upgrade rollback corruption
- **Domain:** reliability
- **Severity:** medium
- **Confidence:** confirmed
- **Urgency:** normal
- **Status:** resolved (`c19feb0`)
- **Location:** `dev/custom-server-support/distribute.py:35-39,78-88,102,114-127,148,168-181`; `dev/custom-server-support/extension.cjs:20,25-29,34-61,63-74,76-100`
- **Promoted-to:** *(none)*
- **Evidence:**
  1. `distribute.py:114-117` writes `settings-backup.json` (recording `applied: desired`) *before* invoking Electron CLI (`:122`, with no `timeout`) and *before* mutating `settings.json` (`:127`). If install fails or `:123` aborts on concurrent settings edit, the invalid seed remains on disk and is imported on next launch (`extension.cjs:78-82`) while retries skip rewriting it (`if not backup.exists()`).
  2. `distribute.py` uses fixed `.tmp` paths (`:37,78`) without cleanup on error, hardcodes `"VSCodium - Insiders.exe"` (`:121`) before an `os.name == "nt"` check, computes `Content-Length` from module global `OUTPUT` (`:148`), recomputes VSIX SHA-256 3 times in `publish()`, and duplicates the `'0.6.2'` Open Remote SSH pin (`distribute.py:102` vs `extension.cjs:20`).
  3. `extension.cjs:activate()` (`:77-86`) parses and unlinks `settings-backup.json` *before* registering commands (`:98`), so any corrupt JSON (`SyntaxError`, `error.code === undefined`) or file lock aborts activation and leaves both commands unregistered.
  4. `extension.cjs:configure()` (`:51-60`) overwrites `globalState` `applied: desired` before `config.update` runs; on mid-loop failure during an upgrade, `catch` calls `restore(context)` which can mask the original error or clear `backupKey` (`:73`), destroying the original restore point. Neither `configure` nor `restore` serializes concurrent invocations.
- **Impact:** Failed installs corrupt the SSH restore point; a corrupt/locked seed disables the extension (including restore); failed upgrade rollbacks can lose original SSH settings; concurrent runs can interleave settings writes or corrupt `.tmp` files.
- **Recommendation:** Write `settings-backup.json` only after CLI install succeeds and clean up on failure; use `tempfile.NamedTemporaryFile` with error cleanup, add subprocess timeout, compute `Content-Length` from payload, and single-source `'0.6.2'` in `package.json`; in `extension.cjs`, register commands unconditionally first, isolate seed-file errors, serialize `configure`/`restore`, and revert only keys written in the failing attempt without discarding `currentBackup`.
