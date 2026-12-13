# Phase 01: Default Open Routing, Host Guard & `multiplexer.openFoldersInWorkingArea` Config

## Context & Goal

Right now in `vscode/src/vs/platform/windows/electron-main/windowsMainService.ts`, normal VS Code folder/workspace opens (`File -> Open Folder`, `File -> Open Recent`, Welcome actions, `vscode.openFolder`, plain CLI reuse) explicitly clear `window` when `this.embeddedWindows.has(window.id)` (spawning a new standalone window), and do **not** guard `this.multiplexers.has(window.id)` (risking hijacking/reloading the multiplexer host window itself).

This phase implements the agreed default-open routing contract:
1. Register the enum configuration setting `multiplexer.openFoldersInWorkingArea` with values `'whenInWorkingArea'` (default), `'off'`, and `'always'`.
2. Route standard folder/workspace opens (`File -> Open Folder`, `Open Recent`, Welcome, `vscode.openFolder`, plain CLI reuse without explicit new-window flags) into the Working Area when configured, while **always** honoring explicit `forceNewWindow` / `forceNewWindowForWorkspace` / `New Window`.
3. Guard `this.multiplexers.has(window.id)` alongside `this.embeddedWindows.has(window.id)` so a standard open can never repurpose or corrupt the multiplexer host window or an embedded tile.
4. Cover all routing combinations with fast real Electron main-process unit tests.

## Scope & Non-Goals

- **In scope:** Configuration registration, main-process folder/workspace routing hook between `WindowsMainService` and `MultiplexerMainService`, host-window guard, CLI/IPC open path verification, and real Electron main-process unit tests.
- **Out of scope:** Dragging folders from OS Explorer, modifying `window.openFoldersInNewWindow` semantics when `multiplexer.openFoldersInWorkingArea === 'off'` in standalone windows, or altering explicit `workbench.action.workingArea.open` requests.

## Codebase Anchors

- `vscode/src/vs/platform/windows/electron-main/windowsMainService.ts` — `open()`, `doOpenFolderOrWorkspace()`, `resolveContextWindow()`, `shouldOpenNewWindow()`, `openInBrowserWindow()` (lines ~575, ~640–710, ~781–830, ~1376–1420, ~1671–1680), `embeddedWindows`, `multiplexers`.
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts` — `launch()`, `openFromCLI()`, `hasActiveSession` / `this.session`, `launchUriIdentity`.
- `vscode/src/vs/platform/multiplexer/electron-main/tileWorkbenchView.ts` — `load()` guard (lines ~153–160) asserting a tile cannot be reloaded into an unrelated workspace.
- `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.contribution.ts` — workbench-side multiplexer registration (good non-conflicting location to register `multiplexer.openFoldersInWorkingArea` on `ConfigurationExtensions.Configuration`).
- `vscode/src/vs/code/electron-main/app.ts` — main-process service wiring where `IMultiplexerMainService` is instantiated alongside `IWindowsMainService`.
- `vscode/src/vs/workbench/browser/workbench.contribution.ts:1061` — reference schema pattern for `window.openFoldersInNewWindow`.
- `vscode/test/unit/electron-main/index.js` — real Electron main-process Mocha runner.

## Caveats & Edge Cases

- **Explicit new-window flags must ALWAYS win:** `openConfig.forceNewWindow`, `openConfig.forceNewWindowForWorkspace`, `openConfig.preferNewWindow` (when triggered by explicit "Open Folder in New Window" / `--new-window`), and `openConfig.forceNewTabbedWindow` must bypass Working Area routing even when `multiplexer.openFoldersInWorkingArea === 'always'`.
- **Single-file opens vs. folder/workspace opens:** Opening a standalone file without a folder (`filesToOpen` only) or opening a file inside an already-open standalone window must not accidentally create an empty Working Area. Only folder/workspace opens (`foldersToOpen`, `workspacesToOpen`) route through Working Area folder opening — and if `filesToOpen` accompanies a folder open, pass the file resource or let the opened tile receive it without dropping the file.
- **Empty Working Area host window vs. active tile:** `openConfig.contextWindowId` may refer either to an embedded `TileWorkbenchView` (`embeddedWindows.has(id)`) or to the multiplexer host `BrowserWindow` (`multiplexers.has(id)`). Both count as "inside an active Working Area" for `'whenInWorkingArea'`.
- **Fallback when `multiplexer.openFoldersInWorkingArea === 'off'`:** If triggered from inside a tile OR from the multiplexer host window, `windowToUse` MUST be cleared (`undefined`) so a clean standalone window opens instead of overwriting the host window or throwing in `TileWorkbenchView.load()`.
- **Multi-folder / `.code-workspace` opens:** `MultiplexerMainService.launch()` already handles `targets` with multiple folder URIs and `.code-workspace` URIs; verify `.code-workspace` files route identically to folder URIs and reuse matching tiles (URI + remote authority + profile).
- **Empty-window / startup restore:** Initial startup restore (`initialStartup === true`) and `isExtensionDevelopmentHost` / `isExtensionTestHost` windows must never be hijacked by `'always'` mode.
- **Unloading Working Area:** If `multiplexer.isUnloading` is true when a standard open arrives, fail safely or fall back to a standalone window rather than wedging shutdown.

## Potential Gaps & Pitfalls (with Recommendations)

1. **Pitfall: Circular DI cycle between `WindowsMainService` and `MultiplexerMainService`.**
   - `MultiplexerMainService` already injects `@IWindowsMainService`. Adding `@IMultiplexerMainService` to `WindowsMainService`'s constructor will fail instantiation with a circular dependency error.
   - **Recommendation:** Register a lightweight delegate/callback on `IWindowsMainService` (e.g. `registerWorkingAreaFolderOpener(opener)` returning an `IDisposable`), registered from `MultiplexerMainService`'s constructor. `WindowsMainService` stays decoupled and easy to unit-test with stub delegates.
2. **Pitfall: Re-entrancy loop when `MultiplexerMainService.launch()` opens standalone windows or host shells.**
   - `MultiplexerMainService.launch()` itself calls `this.windowsService.open(...)` for `destination: 'newWindow'` and `openShell()` for the host window, and `projectCombination` calls `this.windowsService.open(...)` with `projectTransferPending: true`.
   - **Recommendation:** Never intercept calls where `openConfig.forceNewWindow || openConfig.forceNewWindowForWorkspace || openConfig.projectTransferPending || openConfig.initialStartup || openConfig.cli.extensionDevelopmentPath || openConfig.cli.extensionTestsPath`. Only intercept standard folder/workspace opens.
3. **Pitfall: Patch conflict with upstream `workbench.contribution.ts`.**
   - Editing `workbench.contribution.ts` adds merge burden against upstream VS Code updates.
   - **Recommendation:** Register `multiplexer.openFoldersInWorkingArea` inside `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.contribution.ts` under a dedicated Multiplexer configuration node (`IConfigurationRegistry`) so the diff stays cleanly isolated in fork-owned code.
4. **Pitfall: `open()` return value contract (`Promise<ICodeWindow[]>`).**
   - Callers of `windowsMainService.open(...)` expect an `ICodeWindow[]` (typically the host or opened tile window) so CLI wait/focus callers do not think window opening failed.
   - **Recommendation:** Return `[session.shell.host]` (or the activated tile's host window) from the Working Area folder opener delegate when routing succeeds.

## Ordered Implementation Steps

1. Inspect `vscode/src/vs/platform/windows/electron-main/windowsMainService.ts` around `open()`, `resolveContextWindow()`, `doOpenFolderOrWorkspace()`, and `openInBrowserWindow()` plus `vscode/src/vs/platform/windows/electron-main/windows.ts` to confirm exact `IOpenConfiguration` fields and call sites (`File -> Open Folder`, `Open Recent`, Welcome, `vscode.openFolder`, CLI).
2. Register `multiplexer.openFoldersInWorkingArea` (`type: 'string'`, `enum: ['whenInWorkingArea', 'off', 'always']`, `default: 'whenInWorkingArea'`, `scope: ConfigurationScope.APPLICATION`) with clear `enumDescriptions` in `multiplexer.contribution.ts` (and read via `IConfigurationService` in `WindowsMainService`).
3. Add a decoupled opener hook (`registerWorkingAreaFolderOpener`) on `IWindowsMainService` / `WindowsMainService`, wired from `MultiplexerMainService`, and guard `this.multiplexers.has(window.id)` everywhere `this.embeddedWindows.has(window.id)` is guarded in `openInBrowserWindow()` and `resolveContextWindow()`.
4. Implement routing in `WindowsMainService.open()` for standard folder/workspace opens:
   - Check explicit bypasses (`forceNewWindow`, `forceNewWindowForWorkspace`, `forceNewTabbedWindow`, `projectTransferPending`, `initialStartup`, extension dev/test host, explicit `--new-window`).
   - Evaluate `multiplexer.openFoldersInWorkingArea`:
     - `'off'`: never route into Working Area; ensure neither embedded tiles nor multiplexer host windows are repurposed as `windowToUse` (open standalone instead).
     - `'whenInWorkingArea'`: route into Working Area iff caller context (`contextWindowId` or last active window when `forceReuseWindow`/menu-invoked) belongs to an active Working Area (tile or host) and the Working Area is not unloading.
     - `'always'`: route folder/workspace opens into Working Area (launching/reusing the Working Area shell) unless an explicit new-window bypass was requested.
   - Route matched targets via `MultiplexerMainService.launch({ version: 1, requestId, targets, destination: 'workingArea', focus: openConfig.preserveFocus ? 'preserve' : 'activate' })`, forwarding any matching `filesToOpen` cleanly.
5. Add focused real Electron main-process unit tests (e.g., `vscode/src/vs/platform/multiplexer/test/electron-main/workingAreaFolderRouting.test.ts`) testing all 3 enum modes, tile vs. host vs. standalone context windows, explicit `forceNewWindow` / `forceNewWindowForWorkspace` overrides, host-window non-hijack under `'off'`, multi-folder / `.code-workspace` targets, and re-entrancy exclusions (`projectTransferPending`, `initialStartup`, extension host).
6. Compile `vscode/` (`npm run compile-client`) and run the new + existing Electron main-process suites.

## Verification Checks

- `npm run compile-client` in `vscode/` completes with 0 errors.
- Real Electron main-process suite (`vscode/test/unit/electron-main/index.js`) passes all new `workingAreaFolderRouting.test.ts` cases plus all existing 8 main-process suites (0 failures).
- Verify `multiplexer.openFoldersInWorkingArea` appears cleanly in compiled schema with default `'whenInWorkingArea'`.
