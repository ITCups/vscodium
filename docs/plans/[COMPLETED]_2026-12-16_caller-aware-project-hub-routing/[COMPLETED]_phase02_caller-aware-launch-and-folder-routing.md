# Phase 02: Caller-Aware Launch Routing & `openFoldersInWorkingArea` Default

## Goal

Make `MultiplexerMainService.launch()` and `WindowsMainService` folder routing caller-aware so Project Hub clicks (and `File > Open Folder`) respect the window where the user clicked, deduplicate exact already-open projects first, adopt empty windows in-place as independent Working Areas, and keep workspace-bearing standalone windows self-contained.

## Codebase Anchors

- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts`
  - `IMultiplexerMainService.launch(request: unknown, callerWindowId?: number)`
  - `execute(windowId, { type: 'launch', ... })` (currently calls `this.launch(parsed)` without `windowId`)
  - `registerWorkingAreaFolderOpener` callback (currently calls `this.launch(...)` without `request.contextWindowId`)
- `vscode/src/vs/platform/windows/electron-main/windows.ts`
  - `IWorkingAreaFolderOpenRequest` (add `readonly contextWindowId?: number;`)
- `vscode/src/vs/platform/windows/electron-main/windowsMainService.ts`
  - `open()` lines 675–716 (`workingAreaFolderOpener` call site)
  - `shouldRouteFoldersToWorkingArea(openConfig)` lines 1616–1659
- `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.contribution.ts`
  - `'multiplexer.openFoldersInWorkingArea'` configuration default (`'always'` → `'whenInWorkingArea'`)

## Ordered Implementation Steps

1. **Propagate `callerWindowId` / `contextWindowId`:**
   - Add `readonly contextWindowId?: number` to `IWorkingAreaFolderOpenRequest` in `windows.ts`.
   - Pass `contextWindowId: openConfig.contextWindowId` in `windowsMainService.ts` when calling `this.workingAreaFolderOpener!(...)`.
   - Pass `request.contextWindowId` from `registerWorkingAreaFolderOpener` to `this.launch(..., request.contextWindowId)`.
   - Pass `windowId` from `execute(windowId, { type: 'launch', ... })` to `this.launch(parsed, windowId)`.

2. **Exact-project deduplication helper in `MultiplexerMainService`:**
   - Add `private findExistingProjectMatch(workspace: URI, profileId: string): { kind: 'tile'; session: ShellSession; tile: TileDescriptor } | { kind: 'standalone'; window: ICodeWindow } | undefined`:
     - First scan all `this.sessions.values()` for a project tile (`tile.content.kind === 'project'`) with equal workspace URI (`this.launchUriIdentity.isEqual`), equal remote authority, and equal effective `profileId`.
     - Then scan `this.windowsService.getWindows()` for a non-multiplexer-host window whose `openedWorkspace` matches `workspace`, `remoteAuthority`, and effective `profileId`.
   - In `launch(value, callerWindowId)`, for each target when `request.destination === 'workingArea'`:
     - Check `findExistingProjectMatch(workspace, profileId)`.
     - If found as a **tile** in `match.session`:
       - Verify no active `projectOperations` blocks it; clear any stale `pendingResourceLaunches` for `match.tile.id`.
       - If `request.focus === 'activate'`, call `match.session.shell.activate(match.tile.id)` and `match.session.shell.host.focus()`.
       - Deliver `resourceUri` / `agent` if requested; broadcast `match.session`; push `{ workspaceUri, tileId: match.tile.id }`.
     - If found as a **standalone** `match.window`:
       - If `request.focus === 'activate'`, call `match.window.focus()`.
       - If `target.resourceUri || request.agent`, wait for `match.window.ready()` and send `vscode:workingAreaLaunchContent`.
       - Push `{ workspaceUri }`.

3. **Caller-aware routing when project is NOT already open (and for `newInstance`):**
   - Resolve `caller = callerWindowId !== undefined ? this.windowsService.getWindowById(callerWindowId) : undefined`.
   - Resolve `callerSession = this.getSessionForWindow(callerWindowId)`.
   - **Branch A — `request.destination === 'newWindow'`:** unchanged (always opens a new standalone window with `forceNewWindow: true, forceNewWindowForWorkspace: true`).
   - **Branch B — `callerSession` exists (clicked inside a Working Area host or tile):**
     - Open as a tile in `callerSession` (reusing existing tile if `destination === 'workingArea'`, or creating a new tile for `newInstance`). Never jump to another session.
   - **Branch C — `caller` is a workspace-bearing standalone window (`caller && !callerSession && caller.openedWorkspace`):**
     - If `request.destination === 'newInstance'` OR `request.focus === 'preserve'`:
       - Open a **new standalone window** via `this.windowsService.open({ context: OpenContext.API, cli: { _: [] }, urisToOpen: [...], forceNewWindow: true, forceNewWindowForWorkspace: request.destination === 'newInstance', forceProfile: profile.name, preserveFocus: request.focus === 'preserve' })`.
       - Deliver `vscode:workingAreaLaunchContent` if `target.resourceUri || request.agent`.
     - Else (plain click: `destination === 'workingArea'`, `focus === 'activate'`):
       - Replace/open in **that exact standalone window** via `this.windowsService.open({ context: OpenContext.API, contextWindowId: caller.id, cli: { _: [] }, urisToOpen: [...], forceReuseWindow: true, forceProfile: profile.name, preserveFocus: false })`.
       - For `target.resourceUri || request.agent`, wait for `window.ready()` (after reload!) and send `vscode:workingAreaLaunchContent` (do NOT mark `ownsWindow: true` since we reused an existing window).
   - **Branch D — `caller` is an empty standalone window (`caller && !callerSession && !caller.openedWorkspace`):**
     - Adopt `caller` in-place via `openShell(caller, request.focus === 'preserve')` so it becomes an independent Working Area host in that same window, and add the project as its first tile!
   - **Branch E — External / windowless caller (`!caller`):**
     - Use `this.getMostRecentSession()` or create a new Working Area host via `openShell(undefined, request.focus === 'preserve')`.

4. **Update `multiplexer.openFoldersInWorkingArea` default and `shouldRouteFoldersToWorkingArea` guard:**
   - In `multiplexer.contribution.ts`, change default of `'multiplexer.openFoldersInWorkingArea'` from `'always'` to `'whenInWorkingArea'`.
   - In `windowsMainService.ts`:
     - Change fallback default on line 1642 from `'always'` to `'whenInWorkingArea'`.
     - In `shouldRouteFoldersToWorkingArea(openConfig)`, also return `false` when `openConfig.forceReuseWindow` is true AND `openConfig.contextWindowId` is NOT a Working Area window (so explicit same-window standalone reuse is never intercepted even if a user manually sets `multiplexer.openFoldersInWorkingArea` to `'always'`).

## Caveats & Edge Cases

- **Reload timing on standalone in-place replace:** Calling `windowsService.open({ ..., contextWindowId: caller.id, forceReuseWindow: true })` reloads `caller` asynchronously. `caller.ready()` may already be resolved from the *previous* workspace before `load()` resets it!
  - **Recommendation:** Check how `CodeWindow.load()` resets readiness in `windowImpl.ts` before relying on `window.ready()`; if `open()` resolves after `load()` starts, `window.ready()` will await the new load's ready promise, otherwise listen for `onDidSignalReady` when `window.openedWorkspace` changes.
- **Multi-target launch from workspace-bearing standalone window:** If `resolvedTargets.length > 1` from a standalone window, reuse `caller` for the first target and open subsequent targets with `forceNewWindow: true`.
- **Remote authority comparison in `findExistingProjectMatch`:** Compare `window.remoteAuthority ?? undefined` against `workspace.scheme === 'vscode-remote' ? workspace.authority : undefined` (case-insensitive via `isEqualAuthority` or normalized string).
- **`workingAreaFolderOpener` return value:** When `registerWorkingAreaFolderOpener` runs for `contextWindowId`, return the host window of the session that actually received the target (not an arbitrary first session).

## Potential Gaps & Pitfalls

- **Pitfall:** In `windowsMainService.ts`, when `forceReuseWindow: true` is passed for a workspace-bearing standalone window, `windowsMainService.open()` still checks `findWindowOnWorkspaceOrFolder` unless `forceNewWindowForWorkspace` is set — which is actually *desired* for exact-project deduplication, and already handled in `launch()` before calling `windowsService.open()`.
- **Pitfall:** If a standalone window has a dirty file and the user cancels the reload when replacing in-place, `windowsService.open()` returns the window without changing its workspace.
  - **Recommendation:** Verify `actualWorkspace` after reload before sending `vscode:workingAreaLaunchContent` so we never open a file/agent in the wrong workspace if reload was vetoed.

## Verification

- Update `workingAreaFolderRouting.test.ts` to assert default mode is `'whenInWorkingArea'` and standalone `forceReuseWindow` is never intercepted.
- Add unit tests covering `MultiplexerLayoutStore` multi-host persistence + `v1` migration, and `MultiplexerMainService` caller-aware routing & exact-project deduplication.
