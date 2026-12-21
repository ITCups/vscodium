# Phase 01 — Hosted Surfaces: Project Hub & Atlas Tiles

## Goal

Make both the **Project Hub starting page** (`WebviewPanel`) and **Atlas** (`BrowserEditorInput`) render cleanly, interactively, and reload-persistently as dedicated Working Area tiles (`HostedSurface`), with properly themed, non-overlapping surface chrome.

## Codebase Anchors

- `vscode/src/vs/workbench/browser/parts/editor/auxiliaryEditorPart.ts` — `AuxiliaryEditorPart.create()` (`editorPartContainer` creation ~L196-L203, `computeEditorPartHeightOffset` ~L133-L145, `onWillLayout` ~L286-L295).
- `vscode/src/vs/workbench/services/auxiliaryWindow/browser/auxiliaryWindowService.ts` — `createContainer()`, `applyCSS()`, `applyHTML()`, `workingAreaSurfaceId` propagation (~L416-L520).
- `vscode/src/vs/workbench/electron-browser/multiplexer/workingAreaSurfaces.ts` — `mountWorkingAreaSurfaceHeader()` (~L146-L253), `classifyPromotedEditorContent()` (~L118-L132), `sanitizePersistedBrowserUrl()` (~L67-L85), `WorkingAreaSurfaces.mount()` (~L552-L640), `openBrowserTile()` (~L445-L490).
- `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.css` — `.native-multiplexer` & `.multiplexer-tile-header` styles (~L1-L40).
- `vscode/src/vs/platform/multiplexer/electron-main/hostedSurface.ts` — `HostedSurface` `WebContentsView` creation & visibility.
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerWindow.ts` — `setViewVisible()` child-view wake (~L698-L716), `layout()` surface stacking (~L1081-L1087).
- `vscode/src/vs/workbench/contrib/webview/browser/overlayWebview.ts` & `vscode/src/vs/workbench/contrib/webviewPanel/browser/webviewEditor.ts` — auxiliary-window `claim()` and overlay anchor layout.
- `vscode/src/vs/workbench/contrib/browserView/electron-browser/browserEditor.ts` & `vscode/src/vs/platform/browserView/electron-main/browserView.ts` — Integrated Browser bounds, reparenting, and child `WebContentsView` visibility wake.
- `vscode/src/vs/platform/multiplexer/common/multiplexer.ts` — `TileContent` discriminated union.
- Existing tests: `vscode/src/vs/workbench/electron-browser/multiplexer/test/workingAreaSurfaces.test.ts`, `vscode/src/vs/platform/multiplexer/test/electron-main/multiplexerOverlay.test.ts`.
- Related project (if inspecting Project Hub extension's launch/Atlas commands): resolve via `phub path project-hub` (never hardcode an absolute path).

## Ordered Implementation Steps

1. **Fix `HostedSurface` editor vertical offset & surface header theming:**
   - In `auxiliaryEditorPart.ts`, when `options?.workingAreaSurfaceId` is present, offset `editorPartContainer` vertically by `TILE_HEADER_HEIGHT` (`editorPartContainer.style.top = `${TILE_HEADER_HEIGHT}px`` or a dedicated `marginTop` / spacer consistent with `auxiliaryWindow.container`'s flex/block layout) so the editor group and Integrated Browser navbar start cleanly at `y = 32px` below the fixed surface header rather than underneath it.
   - Verify why `.native-multiplexer .multiplexer-tile-header` rendered with unstyled black text and transparent background inside auxiliary `HostedSurface` documents (check whether `mountWorkingAreaSurfaceHeader` should mount inside `auxiliaryWindow.container`—where `.monaco-workbench` theme CSS custom properties live—instead of `auxiliaryWindow.window.document.body`, and verify `cloneGlobalStylesheets` copies `multiplexer.css` into auxiliary windows).
   - Ensure `mountWorkingAreaSurfaceHeader` uses the exact same theme variables, border, and hover contrast as primary tile headers, and supports High Contrast themes.

2. **Diagnose and fix Project Hub (`WebviewPanel`) inside `HostedSurface` (live move + restart):**
   - Trace the live promotion path (`promoteInput` / `promoteResource` -> `WorkingAreaSurfaces.mount()`) for a `WebviewInput` (specifically Project Hub's starting page) inside an auxiliary `HostedSurface`:
     - Verify `OverlayWebview.claim(this, this.window, ...)` mounts the webview overlay container inside the `HostedSurface` window's `.monaco-workbench` root, computes non-zero anchor coordinates below the 32px surface header, and isn't blocked by auxiliary window CSP (`script-src 'none'` in `auxiliaryWindowService.ts:443`) or z-index layering.
     - Verify Electron's `WebContentsView` webview iframe / `<webview>` visibility and repainting when `HostedSurface.view` transitions `hidden -> visible` (similar to `setViewVisible` waking child views).
   - Fix **reload/restart persistence** for extension WebviewPanels (starting with Project Hub):
     - Currently `classifyPromotedEditorContent()` collapses any `WebviewInput` into `{ kind: 'editors', title }`, so on restart `mount()` opens an empty `ProjectAreaEditorInput` (completely blank!).
     - Extend `TileContent` (additive, backwards-compatible) or `{ kind: 'editors' }` with optional `viewType` / `reopenCommand` metadata (e.g., mapping `projectHub` webview panels or registered reopenable panel descriptors), OR hook into VS Code's `IWebviewWorkbenchService` / `WebviewPanelSerializer` so that when a persisted Project Hub tile mounts on restart, it invokes the panel's serializer / reopen command (`projectHub.open` or equivalent discovered via `phub path project-hub`) directly into `part.activeGroup` instead of opening an empty `ProjectAreaEditorInput`.

3. **Diagnose and fix Atlas (`BrowserEditorInput`) inside `HostedSurface` (fresh open + restart):**
   - Inspect live DevTools/console/network state (or reproduce via `BrowserEditor`) for `https://track.itcups-forge.ru/atlas?embedded=1` inside a `HostedSurface` tile to pinpoint why the bottom HUD (`← Tracker | + New session | Camera | View | More`) renders while the 3D canvas stays dark/empty:
     - **Hypothesis A (Auth/bootstrap on reload):** `sanitizePersistedBrowserUrl()` rewrites `/atlas/bootstrap#ticket` into `<trackerOrigin>/atlas?embedded=1`. If the embedded BrowserView session lacks an active auth cookie after restart (or needs a fresh bootstrap ticket from `project-hub`), Atlas renders its shell HUD without authenticated node data / scene. If confirmed, trigger the `projectHub` Atlas bootstrap command (when available) on restored Atlas browser tiles instead of loading bare `?embedded=1` unauthenticated.
     - **Hypothesis B (WebGL / initial 0×0 bounds or compositor wake):** If Atlas's Three.js / WebGL canvas initializes while the `HostedSurface` `WebContentsView` or child `BrowserView` has `0×0` bounds or `visibilityState === 'hidden'`, ensure `BrowserEditor` defers or re-fires resize (`auxiliary.layout()` + `BrowserView.layout()`) *after* `HostedSurface` becomes visible with non-zero bounds, and verify WebGL context creation succeeds in `BrowserView`.
   - Ensure Atlas browser navbar (`<- -> C URL`) sits cleanly below the 32px surface header (`Atlas | Return to Project | Layout | Close`) with zero overlap.

## Caveats & Edge Cases

- **Auxiliary DOM `createElement` guard:** `auxiliaryWindowService.ts:418` throws if code calls `auxiliary.window.document.createElement(...)`. Always construct DOM elements via `mainWindow.document.createElement(...)` (matching `mountWorkingAreaSurfaceHeader`).
- **CSP in auxiliary windows:** `auxiliaryWindowService.ts:443` rewrites `script-src` to `'none'` on auxiliary documents. Do not relax CSP broadly; keep webview iframes isolated on their standard VS Code webview origin.
- **Backwards compatibility of saved layouts:** Older saved `multiplexer-layout.json` files may already contain `{ kind: 'editors', title: 'Project Hub' }` or `{ kind: 'browser', url: 'https://.../atlas?embedded=1', title: 'Atlas' }`. Restoration must handle both old and new persisted shapes gracefully without crashing or leaving blank tiles.
- **Uninstalled extension fallback:** If a persisted Project Hub tile reloads when the `project-hub` extension is disabled/missing, show a clear, actionable status message inside the tile rather than a blank gray rectangle.

## Potential Gaps & Pitfalls (with Recommendations)

- **Pitfall 1 — Fixing `editorPartContainer` offset breaks normal (non-Working-Area) auxiliary windows:**
  - *Recommendation:* Gate the 32px top offset strictly on `Boolean(options?.workingAreaSurfaceId)` (and verify `computeEditorPartHeightOffset()` + `editorPart.layout()` subtract `TILE_HEADER_HEIGHT` exactly once so the bottom of the editor isn't clipped by 32px).
- **Pitfall 2 — Fixing Atlas only on fresh open while restart still shows a blank canvas (or vice versa):**
  - *Recommendation:* Explicitly test both (a) opening Atlas fresh via Project Hub inside a Working Area and (b) restarting VSCodium with an existing Atlas tile persisted in layout storage.
- **Pitfall 3 — Project Hub panel promoted from inside a ProjectArea vs. opened directly:**
  - *Recommendation:* Test promoting Project Hub via drag-to-Working-Area edge, via `Open Active Editor as Working Tile`, and via restart restoration; ensure `Return to Project` returns it cleanly back into the project's upper-level panel tabs without duplicating it.

## Planned Regression Tests & Verification

- **Unit tests** in `vscode/src/vs/workbench/electron-browser/multiplexer/test/workingAreaSurfaces.test.ts`:
  - Verify `mountWorkingAreaSurfaceHeader` mounts into the themed workbench container (inheriting CSS vars) and does not call `childDocument.createElement`.
  - Verify `AuxiliaryEditorPart` with `workingAreaSurfaceId` applies exact `TILE_HEADER_HEIGHT` top offset and height subtraction without affecting regular auxiliary windows.
  - Verify `classifyPromotedEditorContent` preserves reopen metadata for Project Hub / `WebviewInput` tiles and handles legacy `{ kind: 'editors', title: 'Project Hub' }` on restore.
  - Verify Atlas reload restoration invokes bootstrap/re-init path when available and falls back cleanly when offline/unconfigured.
- **Proportionate smoke check:** Launch built desktop binary in Working Area mode, open both Project Hub and Atlas as Working Area tiles, verify non-overlapping themed headers + rendered content + survival across full VSCodium restart.
