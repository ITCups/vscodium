# Phase 03 — Working Area Drag Preview, Per-Branch Sashes, Layout Menu & Unified Docking

## Context & Goal

Wire the Phase 01–02 shared split-tree engine and browser primitives into the Working Area desktop renderer: replace the text-input `Layout` prompt with a compact action menu, enable full-body drag-and-drop with cross-view truthful ghost previews (local edges + outer rims + swap center), upgrade sashes to per-branch dividers with double-click equalize, and unify `workingAreaDocking.ts` and `projectCombination.contribution.ts` onto the exact same drop-zone engine.

## Scope & Non-Goals

- **In scope:**
  - `multiplexer.contribution.ts`: remove text-input `placeTile()`, add compact Layout action menu, wire tile header drag + cross-view preview receiver (`vscode:multiplexerDragPreview`), update sash installation.
  - `workingAreaDocking.ts`: unify tile drags (`WORKING_AREA_TILE_MIME`), surface drags (terminals, files, views), and standalone project-handle drags (`PROJECT_HANDLE_MIME`) into one shared capture-phase drag controller calling `resolveDropTarget()` + `simulateDrop()` + IPC preview broadcast.
  - `workingAreaSashes.ts`: render per-branch sashes from `computeSashes()` clipped to each tile, throttled live resize (~40ms), double-click equalize, keyboard resize.
  - `projectCombination.contribution.ts`: forward resolved `dropTarget` from drag-drop into `prepareProject`/`commitProject`.
  - `multiplexer.css` & browser tests (`workingAreaDocking.test.ts` + new preview/sash tests).
- **Out of scope:**
  - Project Area nested `Terminal` tab multi-pane UI (Phase 04).

## Key Decisions

- **Full-tile drop surface (not just 32px headers):** Capture-phase `dragover` / `drop` listeners on each tile's `document` accept `WORKING_AREA_TILE_MIME`, `PROJECT_HANDLE_MIME`, and dockable surface MIMEs anywhere over the tile body and header, converting `(clientX, clientY)` to host content coordinates.
- **Coordinate mapping across active vs compact tiles:**
  - Active tile's `WebContentsView` spans the full host window (`presentation.active === true`), so `hostX = event.clientX * zoom`, `hostY = event.clientY * zoom`.
  - Inactive tile or hosted surface's `WebContentsView` is positioned at `ownTileRect` (`presentation.active === false`), so `hostX = ownTileRect.x + event.clientX * zoom`, `hostY = ownTileRect.y + event.clientY * zoom`.
  - Use `computePaneBounds(layout.tree, contentBounds)` directly for `ownTileRect` and for clipping incoming `previewRect` back into each tile's local CSS coordinates!
- **Compact Layout menu:** Clicking **Layout** on a tile header opens a QuickPick with:
  - `Equalize Row / Column` (equalizes the tile's parent branch)
  - `Equalize All Tiles`
  - `Swap Tile With…` (picks another tile -> `swapTiles`)
  - `Move Tile Next To…` (picks target tile + direction Left/Right/Up/Down or Outer Edge -> `dropTile`)
- **Cross-surface boundary reservation (for Phase 04):** If a drag event inside the current tile's DOM was already handled (`event.defaultPrevented`) by an inner layout host (specifically Project Area's `TerminalUtilityEditor` in Phase 04), `workingAreaDocking.ts` must yield and clear any Working Area preview rather than competing with it.

## Codebase Anchors

- `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.contribution.ts` — `MultiplexerContribution`: `render()` (lines 320–362), `header()` (lines 364–398), `placeTile()` (lines 405–412), `ownBounds()` (lines 300–307).
- `vscode/src/vs/workbench/electron-browser/multiplexer/workingAreaDocking.ts` — `installWorkingAreaDocking()`, `WORKING_AREA_TILE_MIME`, `OWNER_MIME`, `RESOURCE_MIME`, `VIEW_MIME`.
- `vscode/src/vs/workbench/electron-browser/multiplexer/workingAreaSashes.ts` — `installWorkingAreaSashes()`.
- `vscode/src/vs/workbench/electron-browser/multiplexer/projectCombination.contribution.ts` — `PROJECT_HANDLE_MIME`, `transferProject()` (lines 44, 52–58, 150–163).
- `vscode/src/vs/workbench/electron-browser/multiplexer/workingAreaSurfaces.ts` — `promoteTerminal()`, `promoteResource()`, `create()`, `vscode:workingAreaDockSurface` listener (lines 99–113, 195–257).
- `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.css` — tile chrome, sash, and preview styles.
- `vscode/src/vs/workbench/electron-browser/multiplexer/test/workingAreaDocking.test.ts` — existing docking test harness.

## Files Touched

- Modify `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.contribution.ts`
- Modify `vscode/src/vs/workbench/electron-browser/multiplexer/workingAreaDocking.ts`
- Modify `vscode/src/vs/workbench/electron-browser/multiplexer/workingAreaSashes.ts`
- Modify `vscode/src/vs/workbench/electron-browser/multiplexer/workingAreaSurfaces.ts`
- Modify `vscode/src/vs/workbench/electron-browser/multiplexer/projectCombination.contribution.ts`
- Modify `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.css`
- Modify `vscode/src/vs/workbench/electron-browser/multiplexer/test/workingAreaDocking.test.ts`

## Ordered Implementation Steps

1. **Create unified Working Area drop controller in `workingAreaDocking.ts`:**
   - Accept all three drag categories:
     1. Tile rearrange (`WORKING_AREA_TILE_MIME`): policy `centerBehavior: 'swap'`, `allowCenterOnExternal: false`; `sourcePaneId = draggedTileId`.
     2. Dockable surfaces (`TerminalDataTransfers.Terminals`, `RESOURCE_MIME`, `VIEW_MIME`, `CodeDataTransfers.EDITORS`, `DataTransfers.RESOURCES`): policy `centerBehavior: 'swap'`, `allowCenterOnExternal: false` (dropping onto a project tile's center still preserves existing same-project nesting via `nestResource()` and cross-project rejection warning!).
     3. Standalone project window handle (`PROJECT_HANDLE_MIME`): policy `allowCenterOnExternal: false` (always splits a pane edge or outer rim to add the incoming project).
   - Map `(event.clientX, event.clientY)` into host-window coordinates using `snapshot.contentBounds`, `ownTileBounds`, `presentation.active`, and `getZoomFactor(window)`.
   - Call `resolveDropTarget()` + `simulateDrop()` from `splitTreeLayout.ts`.
   - Send throttled/deduplicated `vscode:multiplexerDragPreview` IPC messages to `electron-main` (and send `null` on `drop`, `dragend`, `Escape`, or when leaving valid drop areas).
   - On `drop`:
     - For `WORKING_AREA_TILE_MIME`: send `{ type: 'dropTile', tileId, target }` (or `swapTiles`).
     - For dockable surfaces: send `{ type: 'dockSurface', ownerTileId, dropTarget: target, resource | viewId }` (and thread `dropTarget` through `workingAreaSurfaces.ts` → `addSurface`).
     - For `PROJECT_HANDLE_MIME`: pass `dropTarget: target` into `transferProject()` / `prepareProject` / `commitProject`.
   - Preserve nested same-project file drop (`nestResource`) and cross-project center-drop warning when a surface drag lands in the center zone.
2. **Mount cross-view `SplitTreePreviewOverlay` in `multiplexer.contribution.ts`:**
   - Subscribe to `ipcRenderer.on('vscode:multiplexerDragPreview', ...)`.
   - Convert incoming host-coordinate `previewRect` to this view's local CSS coordinate system (subtracting own view origin when `!active`, dividing by `zoom`), pass `clipRect = ownViewCssRect` to `SplitTreePreviewOverlay.update()`, and toggle `.split-tree-source-dragging` dimming class on own tile chrome when `preview?.sourceTileId === snapshot.tileId`.
   - Ensure hosted surfaces (`HostedSurface`) also receive `vscode:multiplexerDragPreview` and render their clipped preview slice!
3. **Replace text-input `placeTile()` with compact Layout action menu:**
   - Remove the `Row, column, minimum row span, minimum column span` QuickInput prompt completely.
   - Wire the header **Layout** button to a QuickPick offering: Equalize Row/Column, Equalize All, Swap With…, Move Next To… (reuses `dropTile`, `swapTiles`, `equalizeBranch`).
   - Also allow dragging the header's title button (not just empty header strip) without breaking click-to-activate, and keep `this.dragging` deferring DOM rebuilds only during active drag.
4. **Upgrade `workingAreaSashes.ts` to per-branch sashes:**
   - Compute sashes via `computeSashes(layout.tree, contentBounds)`.
   - For the current tile (`tile.id`), find every sash segment whose edge coincides with that tile's right or bottom edge (clamped to the tile's own height/width in CSS px — note: on an asymmetric split like Row 1 `[A | B]` over Row 2 `[C | D | E]`, Tile A renders the vertical sash for Row 1's branch AND its portion of the full-width horizontal sash for the root branch; Tile C renders its vertical sash for Row 2's branch!).
   - Wire each sash using `installSplitTreeSash()` from `platform/multiplexer/browser/splitTreeSashes.ts`:
     - Throttled ~40ms `resizeSash` commands (`deltaWeight = deltaPx / (sash.branchExtent / zoom)`).
     - Double-click sends `{ type: 'equalizeBranch', branchId: sash.branchId }`.
     - Arrow keys send small step (`0.02`) `resizeSash` commands.
5. **Update `projectCombination.contribution.ts`:**
   - Remove the separate bare `dragover`/`drop` handler that bypassed preview, delegating `PROJECT_HANDLE_MIME` hit-testing & preview to the unified `workingAreaDocking.ts` flow (keeping the `transferProject()` confirmation dialog & recovery flow intact).
6. **Update `multiplexer.css` & browser tests (`workingAreaDocking.test.ts`):**
   - Import `splitTree.css`, style dimmed source tile, update `workingAreaDocking.test.ts` for pane edges, outer rims, swap center, cross-project center guard, and preview broadcast payloads.

## Caveats & Edge Cases

- **HTML5 `dataTransfer.getData()` restriction during `dragover`:** Browsers intentionally hide `getData()` values during `dragover` (only `dataTransfer.types` is readable!). Therefore, during `dragover`, `workingAreaDocking.ts` cannot read `getData(WORKING_AREA_TILE_MIME)` to know `sourceTileId` across separate `WebContentsView`s!
  - *Required solution:* On `dragstart` in the source tile, immediately notify `electron-main` (`vscode:multiplexerDragStart` with `{ sessionId, sourceTileId, kind }`) so `electron-main` knows the active `sourceTileId` and shares it (or resolves no-op self-drops cleanly across all sibling tiles!). Clear it on `dragend`/`drop`/blur.
- **Sash hover hit area vs tile header buttons:** A vertical sash at the right edge of a tile overlaps the last 4px of the tile's header (`Close` button). Give `.multiplexer-header-controls` `padding-right: 6px` so the sash never steals clicks from `Close`.
- **Hosted surfaces (`HostedSurface`) preview participation:** Detached file/terminal/view tiles are separate `WebContentsView`s (`HostedSurface`, not `TileWorkbenchView`). Ensure their renderer also mounts the lightweight `SplitTreePreviewOverlay` + docking listeners so dragging over a detached terminal/file tile shows the preview and accepts drops identically to a project tile.
- **Drag crossing between sibling `WebContentsView`s (`dragleave` flicker):** When moving the pointer from Tile A into Tile B, Tile A fires `dragleave` *after* or *before* Tile B fires `dragover`. Tag every preview update with the reporting `tileId` (or monotonic timestamp/sessionId) and only clear preview on `dragleave` if the leaving tile is still the *current* preview reporter (and use a short ~60ms debounce before clearing on `dragleave`, cancelled immediately if another tile reports `dragover`).
- **DPI / Zoom scaling:** Electron `contentBounds` are in DIP pixels while `event.clientX/Y` are in zoomed CSS pixels; always convert with `getZoomFactor(window)` consistently in both directions (matching existing `multiplexer.contribution.ts` line 306 and `workingAreaSashes.ts` line 38).

## Potential Gaps & Pitfalls (with Recommendations)

- **Gap: Dragging a tile header while clicking a button inside it.** Putting `draggable="true"` on the header wrapper can interfere with clicking `Add` / `+ Project` / `Layout` / `Close` buttons on Windows if the mouse moves 1px during click.
  - *Recommendation:* Keep `draggable="true"` on the tile title grab handle (the first flex-1 button/bar area) and non-button header space, with `cursor: grab`, while keeping action buttons (`Add`, `+ Project`, `Layout`, `Transfer`, `Close`) `draggable="false"`.
- **Gap: Preview pill clipped on a narrow slice.** If a full-width outer-rim preview spans `[A | B]` and the exact midpoint lands right on the seam between Tile A and Tile B, the pill might clip at the seam.
  - *Recommendation:* When the preview spans multiple tiles, pick the tile containing the largest horizontal overlap (or anchor the pill comfortably inside the tile containing `(centerX, centerY)`, clamped within that tile's width with 12px padding).

## Verification Checks

- Run `workingAreaDocking.test.ts` covering:
  - All 4 local pane edges + 4 outer rims + center swap for `WORKING_AREA_TILE_MIME`.
  - Self-drop no-op suppression (no preview, no command).
  - Surface dock drops (terminal/file/view) onto local edges and outer rims, plus same-project center nest and cross-project center warning.
  - Standalone `PROJECT_HANDLE_MIME` drop preview and `dropTarget` forwarding.
  - Per-branch sash generation and resize/equalize commands on an asymmetric layout (2 cols on top, 3 cols on bottom).
- Verify TypeScript compilation for `workbench/electron-browser/multiplexer/`.
