# HostedSurface Project Hub & Atlas tiles not interactable

- **Status:** Fix Pending Confirmation (`[FIX-PENDING]`)
- **Started:** 2026-12-22
- **Fixed / Published:** 2026-12-22 (`v1.143.17975`, commit `dbeea48`, vscode commit `e646868227c3e3a9e3f24277c8c7220be42c0be7`)
- **Target:** VSCodium Insiders (`1.143.17974` → `1.143.17975`, Windows desktop Working Area)

## Symptom

After the Phase 01 fixes (`af1e27c`, `e83bbf8`, `497e874`, published as `1.143.17974`):
1. Project Hub starting page (`kind: 'editors'`, `reopenCommand: 'projectHub.showStartPage'`) and Atlas (`kind: 'browser'`, `url: 'https://track.itcups-forge.ru/atlas?embedded=1'`, `title: 'Atlas'`) hosted as standalone Working Area `HostedSurface` tiles remained broken: **their inside was not interactable**.
2. **Key contrasting observation from the user:** When Project Hub starting page was opened *inside the Atlas panel (as a tab)* in the Working Area, it loaded correctly and was working/interactable.

## Bounded Strategy Reset

Three prior fix attempts (`af1e27c`, `e83bbf8`, `497e874`) targeted `BrowserView` visibility wake, `ResizeObserver`, `editorPartContainer.style.marginTop`, `moveEditor`, and `reopenCommand` without directly inspecting live Electron `WebContentsView` trees, `WebviewInput` lifecycle events, and DOM `elementsFromPoint` hit-testing inside `HostedSurface` tiles.

### Attempt / Evidence Ledger

| Approach / Assumption | Experiment + Source Identity | Predicted Distinction | Result + Receipt | Evidence Class + Learning | Unmet Acceptance | Next / Stop + Checkpoint |
|---|---|---|---|---|---|---|
| Prior: visibility wake + marginTop + reopenCommand (`af1e27c`, `e83bbf8`, `497e874`) | User live test on `1.143.17974` (`e6468682`) | Both standalone tiles render & respond to clicks | Standalone Project Hub & Atlas tiles remained non-interactable inside; opening Project Hub as a 2nd tab inside Atlas tile worked | Consumer-visible failure; standalone HostedSurface differs materially from opening directly inside an existing `HostedSurface` | Standalone Project Hub & Atlas tiles interactable on fresh open & restart | Build discriminating live Electron probe on private Win32 desktop inspecting view trees, `WebviewInput.dispose`, and `elementsFromPoint` |
| Diagnostic live Electron probe (`probe-a7bfc6a4`, pre-fix `1.143.17974`) | Private Win32 desktop (`CreateDesktopW`, `show: false`) against `vscode/out` pre-fix (`_review/hosted-surface-interact-probe/runs/probe-a7bfc6a4/result.json`) | Isolate exact failure mechanism for both standalone Project Hub and Atlas tiles | Captured exact stack trace of `WebviewInput.dispose()` during synchronous `onWillOpenEditor` -> `ProjectAreaEditorInput.closePanel` -> `canDispose`; observed `BrowserView` nested at depth 2 inside `HostedSurface.view` (`WebContentsView` inside `WebContentsView`) | Live-runtime causal proof for both failures AND why opening Project Hub as a tab inside Atlas worked (`shouldRouteToProjectArea() === false`) | Fixes not yet applied | Implement all 3 targeted fixes, add regression unit tests, and re-run probe |
| Fix & verification (`dbeea48`, `v1.143.17975`) | Private Win32 desktop probe (`probe-31ae2181/result.json`) + unit tests + `completion_validator` (`PASS`) | Atlas `BrowserView` flattened directly on `hostWin.contentView` immediately above `HostedSurface`; promoted & restart-reopened Project Hub mount live `iframe.webview.ready` with `IFRAME` center hit | 5/5 live probe assertions passed (`atlasSurfaceIdx: 2`, `atlasBvIdx: 3`, `depth: 1`, `children: []`, lockstep bounds shift; `hub-promoted` & `hub-reopened` `iframeReady: true`, `y: 32`, `topHitAtCenter.tag === 'IFRAME'`); 20 main + 27 renderer + 19 scripts unit tests passed; `VSCode-win32-x64` rebuilt & published as `1.143.17975` | Verified in headless Electron runtime + unit tests + packed desktop bundle | Physical OS mouse-click confirmation on user's live visible Windows desktop | Await owner confirmation after Project Hub auto-update (`v1.143.17975`) to close as `[RESOLVED]_` |

## Findings (Root Causes)

1. **Bug 1 — Standalone Project Hub (`WebviewInput`) disposed synchronously during promote & restart reopen:**
   - Both live `promoteEditor` and restart `tryReopenEditorsSurface` -> `adoptMatchingEditor` call `part.activeGroup.openEditor(webviewInput)` while `webviewInput` lives inside a `ProjectAreaEditorInput` in Group 0.
   - `EditorGroupView.doOpenEditor` fires `_onWillOpenEditor` *before* `this.model.openEditor(editor)` registers the editor in the destination group.
   - `WebviewPanelContribution.onEditorOpening` (`webviewPanel.contribution.ts:53-78`) sees `previousGroup.contains(editor)` (via `ProjectAreaEditorInput`) and calls `previousGroup.closeEditor(editor)`.
   - Unlike standard VS Code `doCloseEditorWithConfirmationHandling` (which `await`s close confirmation, letting Group 1 claim `editor` first), `EditorGroupView.closeEditor` synchronously invokes `area.closePanel(child)` for clean inputs, firing `area.onDidChangeState` synchronously -> `observeProjectArea` calls `this.canDispose(child)` -> returns `true` (Group 1 has not yet called `model.openEditor`) -> **immediately disposes `WebviewInput` + `OverlayWebview`**.
   - Group 1 then opens the already-disposed `WebviewInput`; `WebviewEditor.claimWebview` exits early on `input.isDisposed()`, leaving an empty, non-interactable tile.
   - **Why opening Project Hub inside Atlas worked:** Atlas's `HostedSurface` has `shouldRouteToProjectArea() === false`, so `projectHub.showStartPage` (`ViewColumn.Active`) created `WebviewInput` directly in Atlas's `part.activeGroup` without ever entering `ProjectAreaEditorInput`.

2. **Bug 2 — Atlas (`BrowserEditorInput`) hidden on live promote from `ProjectAreaEditorInput`:**
   - When promoting a `BrowserEditorInput` from `ProjectAreaEditorInput` to a `HostedSurface`, the new `BrowserEditor`/`WebContentsViewHost` claimed the shared `IBrowserViewModel` and showed it, then `area.releaseMovedChild()` updated `ProjectAreaEditor` tabs and cleared the old `BrowserEditor` -> `WebContentsViewHost._detachModel()` unconditionally called `model.setVisible(false)`, hiding the live `BrowserView` behind the frozen `.browser-placeholder-screenshot` JPEG.

3. **Bug 3 — Atlas (`BrowserView._view`) nested inside `HostedSurface.view` (`WebContentsView` inside `WebContentsView`):**
   - `BrowserView` previously attached `this._view` via `surface.view.addChildView(this._view)` (and `tile.view.addChildView(this._view)`).
   - On Windows / Electron 43.7.7 (Chromium Views/Aura), nesting a `WebContentsView` inside another `WebContentsView` breaks native `aura::Window` z-order / hit-testing when `MultiplexerWindow.syncViewOrder` calls `native.contentView.addChildView(surface.view)`, stacking `surface.view` above `BrowserView._view`. Because `WebContentsViewHost` periodically paints a JPEG screenshot into `.browser-placeholder-screenshot` inside `surface.view`, Atlas appeared rendered while every pointer click hit the non-interactive placeholder `<div>`.

## Fix Applied (`dbeea48`)

1. **`vscodium:vscode/src/vs/workbench/browser/parts/editor/editorGroupView.ts:68,739-743,1302-1378`** (synced in `patches/90-project-multiplexer.patch`):
   - Added module-level `openingEditors` refcount `Map<EditorInput, number>` wrapped in `try/finally` across `_onWillOpenEditor` through `this.model.openEditor(editor)` in `doOpenEditor()`, and returned `false` in `canDispose(editor)` whenever `openingEditors.has(editor)`.
2. **`vscodium:vscode/src/vs/workbench/contrib/browserView/electron-browser/webContentsViewHost.ts:20,117-143,185-202`** (synced in `patches/90-project-multiplexer.patch`):
   - Added module-level `activeModelHosts` `WeakMap<IBrowserViewModel, WebContentsViewHost>` ownership guard so a superseded host tearing down (or executing its deferred rAF hide) never calls `model.setVisible(false)` on a shared `IBrowserViewModel` already claimed by a newer host.
3. **`vscodium:vscode/src/vs/platform/multiplexer/electron-main/multiplexerWindow.ts:400-465,786-805,971-1225`** & **`vscodium:vscode/src/vs/platform/browserView/electron-main/browserView.ts:35-58,211-218,725-775,805-816,1148-1154`** (synced in `patches/90-project-multiplexer.patch`):
   - Added flat embedded view hosting on `MultiplexerWindow` (`ownsContentView`, `setEmbeddedView`, `removeEmbeddedView`, `placeEmbeddedViews`, `hideUnhandledEmbeddedViews`) placing registered `BrowserView`s directly on `host.win.contentView` immediately above their owning `tile.view` or `surface.view` and strictly below overlays/covers, with host-relative bounds `ownerBounds + localBounds` clamped to `ownerBounds` and Viz visibility wake in `syncViewOrder`.
   - Updated `BrowserView` to route multiplexer-owned `TileWorkbenchView` and `HostedSurface` windows through `resolveMultiplexerHost` (preserving standalone `BrowserWindow`/`AuxiliaryWindow` nesting unchanged) and return `{ x: 0, y: 0 }` from `getHostViewOrigin()` when flattened so context menu coordinates stay exact.
4. **Regression tests added:**
   - `vscodium:vscode/src/vs/platform/multiplexer/test/electron-main/multiplexerOverlay.test.ts`: 2 new tests covering `MultiplexerWindow` flat embedded view z-order/clamping/overlays and `BrowserView` multiplexer routing + zero host origin.
   - `vscodium:vscode/src/vs/workbench/electron-browser/multiplexer/test/workingAreaSurfaces.test.ts`: 2 new tests covering `WebContentsViewHost` ownership handoff and `EditorGroupView.canDispose` opening guard during synchronous `onWillOpenEditor`.

## Verification Receipts

- `npm run transpile-client` & `npm run typecheck-client`: exit 0 (0 TypeScript errors).
- Electron-main unit tests (`multiplexerOverlay.test.js`): **20 passing**.
- Electron-renderer unit tests (`workingAreaSurfaces.test.js`, `workingAreaDocking.test.js`, `projectAreaEditor.test.js`): **27 passing** (10 + 11 + 6).
- Live private-desktop Electron probe (`_review/hosted-surface-interact-probe/runs/probe-31ae2181/result.json`): **5/5 assertions passed** (Atlas flat on `hostWin.contentView` immediately above `HostedSurface`, zero nesting, exact lockstep bounds shift; promoted and restart-reopened Project Hub `iframe.webview.ready` mounted below 32px header with `elementsFromPoint(cx, cy)[0].tag === 'IFRAME'`).
- Patch layering & publisher unit tests (`python -m unittest discover -s scripts -v`): **19/19 passing** (Linux & Windows patch sequences apply cleanly and match custom `vscode/` files byte-for-byte).
- Desktop rebuild: `npm run gulp vscode-win32-x64-min-packing` with `BUILD_SOURCEVERSION=e646868227c3e3a9e3f24277c8c7220be42c0be7` succeeded (3.02 min, exit 0).
- Independent validation: `completion_validator` returned **PASS** (0 blocking defects).

## Rollout

| Target / Channel | Artifact / Version | Commit Parity | Status | Notes |
|---|---|---|---|---|
| `vscodium` git (`master`) | `dbeea48` | `e646868227c3e3a9e3f24277c8c7220be42c0be7` | Committed | Patch synced & verified across Linux/Windows sequences |
| Project Hub (`vscodium`, `win32_x64`) | `vscodium-1.143.17975-win32-x64.zip` (`288.6 MiB`, `sha256:f25730ef1d81a55f40444d2d3b91074867ce404203b60dde793b3fd5ca611f2f`) | `e646868227c3` (matches existing `server_linux_x64` `1.143.17972`) | Published | Ready for VSCodium Project Hub auto-update |
| Live user desktop (`VSCodium Insiders - Multiplexer`) | Pending auto-update to `1.143.17975` | `e646868227c3` | Pending owner confirmation | Rename to `[RESOLVED]_` once owner confirms standalone Project Hub & Atlas clicks work live |
