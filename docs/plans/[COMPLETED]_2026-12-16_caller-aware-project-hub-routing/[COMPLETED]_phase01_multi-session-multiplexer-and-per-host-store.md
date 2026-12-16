# Phase 01: Multi-session MultiplexerMainService & Per-Host Layout Store

## Goal

Remove the single-session bottleneck in `MultiplexerMainService` and `MultiplexerLayoutStore` so multiple independent Working Area host windows can coexist, execute commands independently, and persist/restore their layouts independently across restarts.

## Codebase Anchors

- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerLayoutStore.ts`
  - `MultiplexerLayoutStore` (`key = 'multiplexer.layout.v1'`, `read()`, `write()`, `clear()`)
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts`
  - `MultiplexerMainService` (`session`, `opening`, `canCreateSurface`, `createSurface`, `openFromCLI`, `restoreWindows`, `execute`, `projectCommand`, `assertProjectNotAttached`, `openShell`, `publishState`, `snapshot`, `broadcast`)
- `vscode/src/vs/platform/windows/electron-main/windowsMainService.ts`
  - `multiplexers = new Map<number, MultiplexerWindow>()` (already multi-host)
  - `shouldRestoreMultiplexer(windowId)` (already matches per `window.backupPath`)
- `vscode/src/vs/platform/windows/electron-main/windowsStateHandler.ts`
  - `multiplexer: this.windowsMainService.getMultiplexerWindow(window.id) ? true : undefined` (already per-window)

## Ordered Implementation Steps

1. **Per-host `MultiplexerLayoutStore` (`multiplexerLayoutStore.ts`):**
   - Add `private static readonly multiKey = 'multiplexer.layouts.v2';` storing `Record<string, MultiplexerLayout>` keyed by host `backupPath` (normalized string key; if `backupPath` is missing, fall back to `'default'`).
   - Add `readForHost(hostKey: string | undefined): StoredMultiplexerLayout`:
     - Look up `hostKey` in `multiplexer.layouts.v2`.
     - If missing and legacy `multiplexer.layout.v1` exists (and has not yet been migrated), revive and return the legacy layout and remove `multiplexer.layout.v1` once written under `v2` (or mark migrated so a second Working Area host doesn't accidentally inherit the legacy layout!).
   - Add `writeForHost(hostKey: string | undefined, layout: MultiplexerLayout): void` and `clearForHost(hostKey: string | undefined): void` that update only that `hostKey` in `multiplexer.layouts.v2` (removing the key on `clearForHost`).
   - Keep `read()` / `write()` / `clear()` forwarding to `'default'` for backwards compatibility with any existing callers/tests.

2. **Multi-session state in `MultiplexerMainService` (`multiplexerMainService.ts`):**
   - Replace `private session: ShellSession | undefined` with `private readonly sessions = new Map<number, ShellSession>()` keyed by `host.id`.
   - Replace `private opening: Promise<ShellSession> | undefined` with:
     - `private readonly openingByHost = new Map<number, Promise<ShellSession>>()` (prevents duplicate `openShell(existingHost)` races on the same host)
     - `private openingNew: Promise<ShellSession> | undefined` (prevents duplicate concurrent new-host opens when no host is specified)
   - Track `private lastFocusedHostId: number | undefined`:
     - Update on `openShell` creation, on `host.win?.on('focus', ...)` (registered in `session.scope`), and on `activate` / `launch` focus.
     - Clear or fall back to another open session's `host.id` when a host closes.
   - Add helper methods:
     - `private getSessionForWindow(windowId: number | undefined): ShellSession | undefined` — checks `this.sessions.get(windowId)`, then scans `sessions.values()` for a tile with `tile.id === windowId` (or `caller?.win?.id`).
     - `private getSessionForWebContents(owner: WebContents): { session: ShellSession; runtime: TileWorkbenchView } | undefined` — used by `canCreateSurface`, `createSurface`, and IPC `transfer`/`cancelTransfer`/`recoveries` sender validation.
     - `private getMostRecentSession(): ShellSession | undefined` — returns `lastFocusedHostId` session if alive, else the first non-unloading session in `this.sessions.values()`.

3. **Update all `MultiplexerMainService` methods to be session-scoped:**
   - `canCreateSurface` & `createSurface`: resolve `{ session, runtime }` via `getSessionForWebContents(owner)` instead of `this.session`.
   - `restoreWindows(windows)`: loop over **all** windows where `this.windowsService.shouldRestoreMultiplexer(window.id)` is true (instead of `windows.find(...)`), opening and restoring each host's layout from `this.store.readForHost(host.backupPath)`!
   - `openFromCLI(args)`: if `targets.length === 0`, open/focus the most recent session (or create one and restore); if `targets.length > 0`, open into the most recent session (or create one). Return `[session.shell.host]`.
   - `execute(windowId, command)`:
     - `open`: if `windowId` belongs to an existing session, use it; if `windowId` is an empty standalone window, adopt it via `openShell(caller)`; else use `getMostRecentSession() ?? openShell()`.
     - `completeResourceLaunch`: resolve owning session via `getSessionForWindow(windowId)` (or tileId lookup across sessions).
     - Host/tile commands (`profiles`, `tileBackups`, `recoverTileBackup`, `transfer`, `cancelTransfer`, `recoveries`, `add`, `dockSurface`, `addSurface`, `activate`, `place`, `sash`, `restoreTrackWeights`, `close`, `retry`, `snapshot`): resolve `session = this.getSessionForWindow(windowId)`. If `!session`, return `{ schemaVersion: 1, enabled: false, runtimes: [] }` for `snapshot` and throw `'This window does not own a multiplexer'` for mutating commands.
   - `projectCommand(windowId, command)`:
     - `projectWindows`: collect `runtimeTiles` across **all** sessions and exclude **all** session hosts (`!this.sessions.has(window.id)`).
     - `prepareProject`: check if `source` is a tile in **any** session; when combining (`!detach`), target the caller's session if caller is in a Working Area, else `getMostRecentSession() ?? openShell(undefined, true)`.
     - `assertProjectNotAttached(descriptor)`: check across **all** sessions (or target session — check all sessions so we don't duplicate an attached tile during combine).
   - `openShell(existingHost?, preserveFocus?)`:
     - If `existingHost` is provided and `this.sessions.has(existingHost.id)`, return it immediately.
     - Register `host.onDidClose` to delete `host.id` from `this.sessions`, update `lastFocusedHostId`, dispose operations and `scope`.
     - Register `shell.onDidChangeLayout` to persist via `this.store.writeForHost(host.backupPath, layout)` / `clearForHost(host.backupPath)`.
   - `publishState` & `broadcast`: check `this.sessions.get(session.shell.host.id) === session` instead of `this.session === session`.

## Caveats & Edge Cases

- **Legacy `multiplexer.layout.v1` migration:** If a user upgrades from single-session to multi-session with 1 Working Area, `readForHost(host.backupPath)` migrates `v1` once and removes `v1` (or writes `v2` and removes `v1`) so a second empty window created later does NOT re-import the old `v1` layout.
- **`backupPath` availability:** `CodeWindow.backupPath` is set during window load; wait for `await host.ready()` before reading `host.backupPath` in `openShell` / `restoreWindows`.
- **`host.win` focus listener cleanup:** Electron `BrowserWindow` `.on('focus', handler)` must be removed via `toDisposable(() => host.win?.removeListener('focus', onFocus))` inside `session.scope` to avoid leaks on close.

## Potential Gaps & Pitfalls

- **Pitfall:** `windowsService.getWindowById(windowId)` returns a `TileWorkbenchView` for embedded tile IDs (`>= 1_000_000_000`), whose `.win` is the host `BrowserWindow` (`caller.win.id === host.id`).
  - **Recommendation:** In `getSessionForWindow(windowId)`, check `this.sessions.get(windowId)` first, then check `caller?.win?.id` against `this.sessions`, and fall back to scanning `session.shell.runtimeTiles`.
- **Pitfall:** `tileBackups` command filters `this.windowsService.getTileBackups()` against `layout.tiles`. With multiple sessions, a tile attached to Session A must not show up as an unattached backup in Session B.
  - **Recommendation:** Filter out tile IDs present in *any* active session's `layoutState?.tiles`.

## Verification

- TypeScript compile of `vscode` (`npm run compile` or targeted `tsc` check) passes with zero errors in `multiplexerLayoutStore.ts` and `multiplexerMainService.ts`.
- Existing unit tests in `vscode/src/vs/platform/multiplexer/test/` pass.
