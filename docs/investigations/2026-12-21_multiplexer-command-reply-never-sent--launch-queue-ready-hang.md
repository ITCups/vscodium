# Investigation: `vscode:multiplexerCommand` fails with `reply was never sent` when opening a project

- **Started:** 2026-12-21 · **Last updated:** 2026-12-21
- **Status:** open
- **Symptom:** Clicking a project (e.g. `AI-Agents -> Workstation`) in Project Hub inside VSCodium Insiders (`1.143.17966`) shows:
  `Can't open AI-Agents: Error invoking remote method 'vscode:multiplexerCommand': reply was never sent`
  The launchpad window remains open and no new tile/window is created.
- **Affected targets:** Local Windows VSCodium Insiders - Multiplexer `1.143.17966` (`git_commit: e646868227c3e3a9e3f24277c8c7220be42c0be7`)
- **Invasiveness agreed:** read-only investigation so far
- **Changes made on live systems:** none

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

## Proposed fix (not yet applied)

- Add a `waitForWindowReady(window: ICodeWindow, timeoutMs = 60000): Promise<void>` helper in `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts` that:
  1. Resolves immediately if `window.isReady`.
  2. Throws immediately if `window.win?.isDestroyed()` or `window.getWebContents()?.isDestroyed()`.
  3. Races `window.ready()`, `window.onDidClose`, `window.onDidDestroy`, and a bounded timeout (`timeoutMs`), disposing listeners/timers in `finally` and rejecting clearly if the window closes, crashes, or times out.
- Use `this.waitForWindowReady(...)` at lines 394, 439, 478, 914, and 1074 of `multiplexerMainService.ts`.
- Add unit tests in `vscode/src/vs/platform/multiplexer/test/electron-main/` verifying:
  1. Closing/destroying a window before `ready()` settles rejects that launch cleanly without poisoning `launchQueue` or `openingByHost`/`openingNew`, and a subsequent `launch()` succeeds.
  2. A window that never becomes ready times out cleanly instead of wedging `launchQueue`.
- Sync `patches/90-project-multiplexer.patch`, rebuild `VSCode-win32-x64`, and publish via `scripts/publish_hub_release.py`.

## Immediate workaround

Restart VSCodium Insiders to reset the poisoned in-memory `launchQueue`.

## How to reproduce / check

1. Trigger a `workingArea.open` (`destination: 'newWindow'` or empty-host `openShell`) and close the new window immediately (within ~200 ms, before `vscode:ready`).
2. Trigger another `workingArea.open` from any window (e.g., clicking a project in Project Hub).
3. **Broken:** the second launch fails with `Error invoking remote method 'vscode:multiplexerCommand': reply was never sent` (and every subsequent launch fails identically until restart).
4. **Fixed:** the first launch rejects with a clean window-closed error and the second launch succeeds normally.

## Open questions / follow-ups

- Coordinate editing `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts` and `patches/90-project-multiplexer.patch` with peer session `c942f618-ed13-4427-aab6-797ba5d7f97e` (finishing `terminal-attention` Phase 04/05 in the shared ignored `vscode/` checkout).
