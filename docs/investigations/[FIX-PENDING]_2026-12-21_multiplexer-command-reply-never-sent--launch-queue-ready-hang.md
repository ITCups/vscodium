# Investigation: `vscode:multiplexerCommand` fails with `reply was never sent` when opening a project

- **Started:** 2026-12-21 · **Last updated:** 2026-12-21
- **Status:** fix-pending
- **Symptom:** Clicking a project (e.g. `AI-Agents -> Workstation`) in Project Hub inside VSCodium Insiders (`1.143.17966`) shows:
  `Can't open AI-Agents: Error invoking remote method 'vscode:multiplexerCommand': reply was never sent`
  The launchpad window remains open and no new tile/window is created.
- **Affected targets:** Local Windows VSCodium Insiders - Multiplexer `1.143.17966` (`git_commit: e646868227c3e3a9e3f24277c8c7220be42c0be7`)
- **Invasiveness agreed:** reversible source/patch fix, rebuild, and Project Hub desktop release publish
- **Changes made on live systems:** Published `vscodium-1.143.17970-win32-x64.zip` (`sha256:7f9d390b7ba386799d3b1aa58d9d7150b4aacc541622cd23c4ad2d4f9ef98912`, VS Code commit `e646868227c3e3a9e3f24277c8c7220be42c0be7`, repo HEAD `136dabdbc7c3`) to Project Hub Release Store (prior `1.143.17969` retained; undo: install `1.143.17969` or revert `136dabd`, rebuild `VSCode-win32-x64`, and publish next patch).

## TL;DR

`MultiplexerMainService.launch()` serializes all launches onto a single `this.launchQueue` promise chain and awaits upstream `CodeWindow.ready()` at four call sites without racing `onDidClose`/`onDidDestroy` or a timeout. Upstream `CodeWindow.ready()` never settles if a window closes before `setReady()`. When `window2` closed 243 ms after startup (`13:10:33`), `launchQueue` became permanently stuck on a pending promise whose upstream resolver was subsequently garbage-collected; every later `launch()` chained onto that dead promise, causing V8 GC to collect Electron's `ReplyChannel` (`reply_channel.cc` `EnsureReplySent`) and reject `vscode:multiplexerCommand` with `reply was never sent` until VSCodium is restarted.

## Pipeline / data flow

```text
Project Hub webview click
  → extension: vscode.commands.executeCommand('workbench.action.workingArea.open', request)
  → workbench: sendMultiplexerCommand({ type: 'launch', request })
  → ipcRenderer.invoke('vscode:multiplexerCommand', ...)
  → main: validatedIpcMain.handle('vscode:multiplexerCommand', ...) → MultiplexerMainService.execute(window.id, command)
  → MultiplexerMainService.launch(parsed, windowId)
  → this.launchQueue.then(async () => { ... await window.ready() / await host.ready() ... })
```

## Findings

### 1. Electron emits `reply was never sent` when `ReplyChannel` is GC'd before settling
Binary string inspection of `VSCodium - Insiders.exe` confirmed `reply was never sent` comes from `electron/shell/common/gin_helper/reply_channel.cc` (`EnsureReplySent`). In Electron, `ipcMain.handle` attaches `replyChannel.sendReply` to the handler's returned Promise; if that Promise loses all references to its resolver without settling, V8 GC destroys `ReplyChannel` and sends `Error invoking remote method '<channel>': reply was never sent`.

### 2. `window2` closed 243 ms into load, before `setReady()` fired
Logs in `C:\Users\IT_Cups\AppData\Roaming\VSCodium - Insiders\logs\20261221T123538`:
- `window2\renderer.log`: only 2 lines (`13:10:33.682`, `13:10:33.903`), never started extension host or reported ready.
- `mcpGateway.log`: `2026-12-21 13:10:33.925 [info] [McpGateway][Channel] Client disconnected: window:2, cleaning up gateways`.
- `main.log`: `13:10:33.956–.970 [error] Blocked vscode-file request` for `window2`'s in-flight SVG assets.
- At `13:12:36`, `window3` opened (empty Launchpad window showing Project Hub). Clicking `AI-Agents -> Workstation` at `13:13` created no `window1000000005` tile and failed with `reply was never sent`, proving `window3`'s launch callback never even ran.

### 3. Upstream `CodeWindow.ready()` never settles on close/destroy, poisoning `launchQueue`
- `vscode/src/vs/platform/windows/electron-main/windowImpl.ts:897-907`: `CodeWindow.ready()` pushes `resolve` to `this.whenReadyCallbacks` and only drains it in `setReady()`. `onDidClose`, `onDidDestroy`, and `dispose()` never settle `whenReadyCallbacks`. (Contrast with `TileWorkbenchView.ready()` in `tileWorkbenchView.ts:142-148`, which races `Event.any(onDidSignalReady, onDidClose, onDidDestroy)` and throws `CancellationError`.)
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts` does bare unguarded `await window.ready()` / `await host.ready()` at:
  - line 394 (`request.destination === 'newWindow'`)
  - line 439 (`existingMatch.kind === 'standalone'` with `resourceUri`/`agent`)
  - line 478 (`openNewStandalone && needsContentDelivery`)
  - line 1074 (`openShell()` — also wedges `openingByHost` / `openingNew`)
  (Line 914 in `projectCommand` detach uses `raceTimeout(destination.ready(), 60000)`, which bounds the wait but still stalls 60 s instead of failing fast on close.)
- `multiplexerMainService.ts:370,525`: `const operation = this.launchQueue.then(...); this.launchQueue = operation.catch(() => undefined);`
  Once `window2` is removed from `windowsMainService.windows` and GC'd, `launchQueue` holds a permanently unresolvable Promise whose upstream resolver is gone. Every later `launch()` chains onto it and overwrites `this.launchQueue` (dropping the last strong reference to the previous dead Promise), making the new `operation` and Electron's `ReplyChannel` immediately GC-eligible.

### 4. V8 GC reproduction confirmed
Running `node --expose-gc` with the exact `launchQueue` pattern and an unsettled `whenReadyCallbacks` promise confirmed `FinalizationRegistry` finalized `ReplyChannel_for_window3` on the second `launch()` call.

## Root cause

`MultiplexerMainService` awaits upstream `CodeWindow.ready()` without racing `onDidClose`/`onDidDestroy` or a timeout inside the shared `this.launchQueue` (and `openShell()`). If a newly opened or adopted `CodeWindow` closes before signaling `vscode:ready`, `ready()` never settles, `window` is GC'd, `this.launchQueue` is permanently poisoned with a dead Promise, and every subsequent `vscode:multiplexerCommand` `launch` request has its Electron `ReplyChannel` garbage-collected (`reply was never sent`) until VSCodium restarts.

## Fix

- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts` (synced into `patches/90-project-multiplexer.patch`):
  - Added `waitForWindowReady(window, label, timeoutMs = this.windowReadyTimeoutMs ?? 60000)` which immediately rejects if `window.win === null` (disposed `BaseWindow`), `window.win?.isDestroyed()`, or `webContents` is destroyed/crashed, immediately resolves if `window.isReady`, and otherwise races `window.ready()` against `onDidClose`, `onDidDestroy`, `onDidSignalReady`, and a bounded timeout (`60000 ms`) while cleaning up timers/listeners on settlement.
  - Replaced all five `CodeWindow.ready()` awaits in `launch()` (`newWindow`, `existingMatch.kind === 'standalone'`, `openNewStandalone`/`deliver()`), `projectCommand()` (`detach`), and `openShell()` with `this.waitForWindowReady(...)`.
  - Added a defensive `if (!this.hubBridge) { return { connected: false, tiles: {} }; }` guard in `buildTerminalAttentionSnapshot()` so unit tests using `Object.create(MultiplexerMainService.prototype)` stay green.
- Added 8 regression tests in `vscode/src/vs/platform/multiplexer/test/electron-main/multiplexerLaunchQueue.test.ts` (synced into `patches/90-project-multiplexer.patch`) covering `onDidClose` before ready (`newWindow`, adopted `openShell` host, newly opened `openEmptyWindow` host clearing `openingNew`, existing standalone content delivery), `onDidDestroy` before ready, pre-disposed `CodeWindow` (`win === null`, disposed emitters for both unready and previously-ready windows), timeout on a hung window, and the normal `setReady()` happy path.
- Verification:
  - Red-first run before fix: 5/5 hang scenarios timed out; 1/1 happy path passed.
  - Post-fix Electron-main suite across 8 multiplexer test files (`multiplexerLaunchQueue`, `projectWindowTransfer`, `workingAreaFolderRouting`, `tileRetry`, `runtimeUnload`, `multiplexerOverlay`, `hubNotifierBridgeClient`, `projectRestoreScheduler`): 79 passing (`776ms`).
  - `tsc --noEmit -p vscode/src/tsconfig.json`: exit 0 (0 errors).
  - `python -m unittest discover -s scripts -v`: 19 passing (Windows & Linux insider patch-layering checks + publisher tests).
  - `npm run gulp vscode-win32-x64-min-packing`: exit 0 (`2.67 min`); verified `waitForWindowReady` (6 occurrences) and `win===null` guard in `VSCode-win32-x64/resources/app/out/mainImpl.js`.

## Rollout

| Target | Affected | Fix deployed | Verified | Date |
|---|---|---|---|---|
| `vscode/` source + `patches/90-project-multiplexer.patch` | yes | yes | yes (unit + tsc + patch-layering tests) | 2026-12-21 |
| Local `VSCode-win32-x64` / Project Hub desktop release | yes | yes (`v1.143.17970`) | Pending live desktop verification | 2026-12-21 |

## Immediate workaround

Restart VSCodium Insiders to reset the poisoned in-memory `launchQueue`.

## How to reproduce / check

1. Trigger a `workingArea.open` (`destination: 'newWindow'` or empty-host `openShell`) and close the new window immediately (within ~200 ms, before `vscode:ready`).
2. Trigger another `workingArea.open` from any window (e.g., clicking a project in Project Hub).
3. **Broken:** the second launch fails with `Error invoking remote method 'vscode:multiplexerCommand': reply was never sent` (and every subsequent launch fails identically until restart).
4. **Fixed:** the first launch rejects with a clean window-closed error and the second launch succeeds normally.

## Open questions / follow-ups

- Verify in the auto-updated live desktop app (`v1.143.17970`), then promote this doc to `[RESOLVED]_`.
