# Phase 03 — Project Transfer Rollback, Remote Fallback & Accessor Fixes

## Goal

1. Eliminate the permanent close-veto lockup (`Closing was cancelled by <project>. All tiles remain open.`) whenever a project transfer fails or is cancelled.
2. Detect missing `$beginTerminalTransfer` on older/stock Remote-SSH servers cleanly and offer an explicit user-confirmed fallback (**Move & Recreate Terminals** preserving layout/CWDs, or **Cancel**) alongside an actionable remote-server update hint.
3. Fix all four `accessor.get(...)` after `await` crashes across the multiplexer actions (including `+ Project` and **Recover Project Handoff and Unsaved Editors**).
4. Verify `homeserver` / Project Hub `server_linux_x64` commit parity so updated remote hosts perform lossless live terminal transfers.

## Codebase Anchors

- `vscode/src/vs/workbench/electron-browser/multiplexer/projectTerminalHandoff.ts` — `ProjectTerminalHandoff` (`acquire()` ~L106-L115, `prepare()` ~L82-L104, `cancel()` ~L221-L240, `settle()` ~L257-L278).
- `vscode/src/vs/workbench/electron-browser/multiplexer/projectCombination.contribution.ts` — `transferProject()` (~L56-L62), `onBeforeShutdown` veto (~L111), `recoverProjectTerminals` (`accessor.get` bug ~L114-L125), `handle()` (`cancel` / `prepareTerminals` / `restore` ~L335-L490).
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts` — `prepareProject`, `commitProject`, `cancelProject`, `recoverProject`, and close-veto messaging (~L808).
- `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.contribution.ts` — `accessor.get` after `await` bugs in:
  - `promoteView` (~L181-L188)
  - `addProjects` / `+ Project` (~L297-L311)
  - `launchContent` (~L450-L485)
- `vscode/src/vs/server/node/remoteTerminalChannel.ts` (~L124) and `vscode/src/vs/workbench/contrib/terminal/common/remote/terminal.ts` (~L65) — `$beginTerminalTransfer`.
- Existing tests: `vscode/src/vs/workbench/electron-browser/multiplexer/test/projectTerminalHandoff.test.ts`, `vscode/src/vs/workbench/electron-browser/multiplexer/test/multiplexerContribution.test.ts`.

## Ordered Implementation Steps

1. **Fix `ProjectTerminalHandoff` & `ProjectCombinationContribution` rollback so close is never stuck:**
   - Add a typed error helper (e.g., `isUnsupportedTerminalTransferError(error)`) matching `IPC Command $beginTerminalTransfer not found` (and equivalent remote-channel missing-method errors).
   - In `ProjectTerminalHandoff.acquire()`:
     - Do **not** blindly retry `beginTerminalTransfer` when `isUnsupportedTerminalTransferError(error)` is true; rethrow immediately as a clear, classified error without leaving `entry.beginRequested = true` misleadingly implying an unacknowledged remote lease may exist.
   - In `ProjectTerminalHandoff.prepare()`:
     - If `acquire()` fails on an entry that never acquired a lease (`!entry.state.transfer`)—and no other participant in this operation holds an active lease—immediately restore each touched instance's `disableStdin = false`, `isTransactionalAttach = false`, `isProjectTransferSource = false`, delete `terminalTransfer`, and clear `this.participants` before rethrowing.
   - In `ProjectTerminalHandoff.cancel()`:
     - Never call `acquire()` on entries whose `beginTerminalTransfer` already failed with `UnsupportedTerminalTransfer` (a missing RPC cannot have created a server-side lease).
     - After cancelling/fencing all entries that *did* hold leases (or when zero entries hold leases), restore local terminal flags/stdin and **clear `this.participants`** (plus `this.cancelled = false`) so `this.handoff.pending` returns to `false`!
   - In `ProjectCombinationContribution.handle()` (`request.phase === 'cancel'` and failure paths in `prepareTerminals`):
     - Ensure `this.inProgress = false`, `this.sourceSeal = undefined`, `this.context = undefined` when `this.handoff.pending` is `false`, so `lifecycle.onBeforeShutdown` (`veto.projectCombination`) immediately stops vetoing tile/window close.
   - In `MultiplexerMainService` (`commitProject` / `cancelProject`):
     - Verify that if `prepareTerminals` fails on the source, main process always invokes clean source cancellation/settlement and removes any half-created destination tile/window so the user is never left with duplicate open projects or a locked source tile.

2. **Add explicit user-confirmed fallback for remote servers lacking `$beginTerminalTransfer`:**
   - When `commitProject` (or `prepareProject`) hits `UnsupportedTerminalTransfer` on a remote SSH tile with open terminals:
     - First ensure source rollback completed cleanly (tile is unlocked, interactive, and closable).
     - Return a structured transfer result (e.g., `{ unsupportedRemoteTerminalTransfer: true, remoteAuthority, terminalCount }`) to `transferProject()` instead of an opaque failure toast.
     - Prompt the user via `dialogs.confirm`:
       - Message: *"Remote server does not support live terminal transfer"*
       - Detail: *"The remote server on `<host>` does not implement live terminal handoff (update the remote VSCodium server for lossless terminal moves). Move this project anyway by recreating fresh terminals in the destination? Currently running terminal processes in the source tile will close; your editor tabs, unsaved buffers, and terminal split layout/CWDs will be preserved."*
       - Primary button: **`Move & Recreate Terminals`** (Cancel keeps source untouched and unlocked).
     - If confirmed, run `commitProject` with `recreateTerminalsOnUnsupportedRemote: true`:
       - Capture each terminal's `cwd` (via `instance.getCwdForSplit()` / `getInitialCwd()`), title/icon, `ProjectAreaEditor` split tree, and optional `agentSessionBinding`, skip `$beginTerminalTransfer` lease calls, recreate fresh terminals in those CWDs inside the destination's `ProjectAreaEditor` split tree (and standalone terminal surfaces), verify destination editors/dirty buffers, and close the source tile cleanly (terminating the old source shells).
   - Keep strict lossless lease transfer as the default whenever `$beginTerminalTransfer` is supported (all local projects and updated remote servers).

3. **Fix all four `accessor.get(...)` after `await` bugs:**
   - `multiplexer.contribution.ts`:
     - `addProjects` (`workbench.action.workingArea.addProjects`, ~L297): hoist `IWorkspacesService`, `IQuickInputService`, and `IFileDialogService` before the first `await`.
     - `promoteView` (`workbench.action.workingArea.promoteView`, ~L181): hoist `IViewDescriptorService`, `IQuickInputService`, and `IWorkingAreaSurfaces` before the first `await`.
     - `launchContent` (~L450): hoist `IFileService`, `ITerminalService`, `ITerminalConfigurationService`, and `IWorkspaceContextService` before any `await`.
   - `projectCombination.contribution.ts`:
     - `recoverProjectTerminals` (`workbench.action.workingArea.recoverProjectTerminals`, ~L114): hoist `IQuickInputService` and `INotificationService` before the first `await`.

4. **Check `homeserver` / Project Hub remote server parity (read-only check first):**
   - Run `phub release info vscodium --json` and compare `server_linux_x64` `git_commit` against local `VSCode-win32-x64/resources/app/product.json` `commit`. Record in Phase 06 whether a fresh Linux server build/publish is needed to restore lossless `$beginTerminalTransfer` on `homeserver`.

## Caveats & Edge Cases

- **Partial lease failure (e.g., 2 terminals where #1 succeeded and #2 failed):** On an actual remote server with `$beginTerminalTransfer`, if terminal #1 acquired a lease and terminal #2 failed transiently, `cancel()` MUST still cancel terminal #1's real server lease before clearing `participants`. Only skip `acquire()` in `cancel()` when the failure was `UnsupportedTerminalTransfer` or when `beginRequested` was never sent.
- **Dirty buffers during fallback move:** The fallback mode ("Move & Recreate Terminals") must **still** preserve every editor-fidelity invariant: copy and verify all dirty buffers, selections, diff editors, and `ProjectAreaEditor` tabs before closing the source, and still honor source-seal / dirty-close veto if the user edits a file mid-transfer.
- **Source tile closing cleanly after transfer:** Verify `lifecycle.registerTransferClose(operationId, ...)` matches `lifecycle.transferCloseOperationId` in the fallback mode too, so the source tile closes cleanly without leaving a duplicate open tile in the old window.

## Potential Gaps & Pitfalls (with Recommendations)

- **Pitfall 1 — Clearing `participants` when a real server-side lease is still active would orphan a PTY:**
  - *Recommendation:* Track per-participant `leaseUncertain: boolean` (`true` only when `beginTerminalTransfer` threw a transport/timeout error rather than `UnsupportedTerminalTransfer`). Only clear `this.participants` when every participant has either no lease (and `!leaseUncertain`) or reached `rolledBack`/`committed`/`failed`.
- **Pitfall 2 — `IPC Command $beginTerminalTransfer not found` error text wrapped with prefixes:**
  - *Recommendation:* Match `/\$beginTerminalTransfer.*not found|IPC Command \$beginTerminalTransfer not found/i` on both `error.message` and `String(error)` (since IPC rejection strings are serialized across channels).
- **Pitfall 3 — Other `accessor.get` calls in `workingAreaSurfaces.ts` or `crossRuntimeFileActions.ts`:**
  - *Recommendation:* Audit every remaining `accessor.get` under `vscode/src/vs/workbench/electron-browser/multiplexer/` during implementation (especially `workingAreaSurfaces.ts:652` where `accessor.get(IQuickInputService)` runs inside `invokeFunction`).

## Planned Regression Tests & Verification

- **Unit tests** in `vscode/src/vs/workbench/electron-browser/multiplexer/test/projectTerminalHandoff.test.ts`:
  - `prepare()` throws `Error: IPC Command $beginTerminalTransfer not found`: verify it does NOT retry `beginTerminalTransfer`, restores `disableStdin = false`, clears `participants` (`handoff.pending === false`), and allows subsequent shutdown without veto.
  - `cancel()` after `UnsupportedTerminalTransfer`: succeeds without calling `acquire()` again and leaves `handoff.pending === false`.
  - Partial failure with an active lease on terminal #1: `cancel()` still calls `cancelTerminalTransfer` on #1 before clearing.
  - Fallback recreation path: preserves terminal CWD + `ProjectAreaEditor` split layout in destination without calling `$beginTerminalTransfer`.
- **Unit tests** in `multiplexerContribution.test.ts` / `projectCombination.contribution.test.ts`:
  - Verify `addProjects`, `promoteView`, `launchContent`, and `recoverProjectTerminals` resolve all services synchronously on invocation (mocking an `accessor` that throws `"Illegal state: service accessor is only valid during the invocation of its target method"` after any microtask!).
- **Proportionate smoke check:** Reproduce moving a project across two Working Area windows (both local lossless transfer and simulated missing `$beginTerminalTransfer` fallback + Cancel), confirming the source tile closes cleanly on move and remains immediately closable on Cancel.
