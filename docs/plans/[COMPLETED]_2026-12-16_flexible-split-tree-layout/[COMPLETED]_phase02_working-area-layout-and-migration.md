# Phase 02 — Working Area Layout v2, IPC & v1 Migration

## Context & Goal

Replace the global track-grid backing of `MultiplexerLayout` with the Phase 01 `SplitTree` engine (`version: 2`), auto-migrate existing persisted `version: 1` track-grid layouts on load without losing tiles, upgrade Electron main IPC commands to tree-native operations, and add main-process drag-preview coordination across sibling `WebContentsView`s.

## Scope & Non-Goals

- **In scope:**
  - `MultiplexerLayout` v2 schema, `reviveLayout()` with deterministic `v1 → v2` migration, and validation.
  - `MultiplexerCommand` updates (`dropTile`, `swapTiles`, `resizeSash`, `equalizeBranch`, `dropTarget` on `dockSurface` / `addSurface` / `commitProject`).
  - `MultiplexerMainService` & `MultiplexerWindow` updates to operate on v2 `SplitTree`, plus main-process drag-preview session broadcast (`vscode:multiplexerDragPreview`).
  - Unit tests for v2 layout operations, v1 migration (including non-guillotine fallback), and layout store persistence.
- **Out of scope:**
  - Renderer drag UI, sashes, Layout menu, and unified docking UI (Phase 03).
  - Project Area `Terminal` tab changes (Phase 04).

## Key Decisions

- **Layout schema `version: 2`:**
  ```ts
  export interface MultiplexerLayout {
      readonly version: 2;
      readonly tree: SplitTree; // maxItemsPerPane: 1, leaf.id === tile.id === leaf.items[0]
      readonly tiles: readonly TileDescriptor[];
      readonly activeTileId: string;
      readonly activeRuntimeId: string;
  }
  ```
- **Deterministic v1 → v2 migration:** Preserve relative areas/positions of v1 layouts via recursive guillotine partitioning over v1 `presentationRowStart/ColumnStart/RowSpan/ColumnSpan` rects; if a rare v1 layout is a non-guillotine pinwheel (no full cut exists), deterministically group tiles by visual row start into a vertical split of horizontal rows so migration never throws or drops tiles.
- **Main-process drag-preview coordination:** Maintain transient drag-preview state per `MultiplexerWindow` (never persisted to `MultiplexerLayoutStore`). Broadcast `{ sessionId, previewRect, actionLabel, sourceTileId } | undefined` to every tile and hosted surface in that window, and auto-clear on drop, `dragend`, layout mutation, overlay activation (`overlayOwners`), tile close, or host window `blur`.

## Codebase Anchors

- `vscode/src/vs/platform/multiplexer/common/multiplexerLayout.ts` — upgrade `MultiplexerLayout` to v2 backed by `splitTreeLayout.ts`; keep exported helpers (`createLayout`, `appendProject`, `removeTile`, `splitActiveTile`, `getTileBounds`, `getVisualOrder`, `navigateTile`, `validateLayout`, `reviveLayout`) plus new tree ops (`dropTile`, `swapTiles`, `resizeTreeSash`, `equalizeTreeBranch`, `equalizeLayout`).
- `vscode/src/vs/platform/multiplexer/common/multiplexerLayoutReflow.ts` — retire/remove once no callers remain (verify with grep across `vscode/src/vs/`).
- `vscode/src/vs/platform/multiplexer/common/multiplexerCommands.ts` — update `MultiplexerCommand` union and add `MultiplexerDragPreview` type.
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerLayoutStore.ts` — verify `readForHost`/`writeForHost` transparently upgrade v1 via `reviveLayout()` and persist v2 cleanly while still quarantining genuinely corrupt state under `multiplexer.layout.rejected`.
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts` — update command allowlist & handlers (`execute()`, lines ~117 & 575–653, `prepareProject`/`commitProject`, and `openFromCLI`/tile startup).
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerWindow.ts` — update `addTile()`, `removeTile()`, `layout()` (calls v2 `getTileBounds()`), `registerNavigation()`, and add `setDragPreview()` + `vscode:multiplexerDragPreview` IPC listener/broadcast + blur/overlay auto-clear.
- Existing tests to update/expand:
  - `vscode/src/vs/platform/multiplexer/test/common/multiplexerLayout.test.ts`
  - `vscode/src/vs/platform/multiplexer/test/common/multiplexerLayoutReflow.test.ts` (replace with v1→v2 migration tests)
  - `vscode/src/vs/platform/multiplexer/test/electron-main/multiplexerLayoutStore.test.ts`
  - `vscode/src/vs/platform/multiplexer/test/electron-main/multiplexerOverlay.test.ts`

## Files Touched

- Modify `vscode/src/vs/platform/multiplexer/common/multiplexerLayout.ts`
- Remove (or replace with migration helper) `vscode/src/vs/platform/multiplexer/common/multiplexerLayoutReflow.ts`
- Modify `vscode/src/vs/platform/multiplexer/common/multiplexerCommands.ts`
- Modify `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts`
- Modify `vscode/src/vs/platform/multiplexer/electron-main/multiplexerWindow.ts`
- Modify `vscode/src/vs/platform/multiplexer/test/common/multiplexerLayout.test.ts`
- Replace/update `vscode/src/vs/platform/multiplexer/test/common/multiplexerLayoutReflow.test.ts`
- Modify `vscode/src/vs/platform/multiplexer/test/electron-main/multiplexerLayoutStore.test.ts`

## Ordered Implementation Steps

1. **Upgrade `multiplexerLayout.ts` to v2 backed by `splitTreeLayout.ts`:**
   - Replace `LayoutTrack` / `LayoutTile` grid-coordinate fields with `MultiplexerLayout` v2 (`version: 2`, `tree: SplitTree`, `tiles: readonly TileDescriptor[]`, `activeTileId`, `activeRuntimeId`).
   - Implement `createLayout`, `appendProject` (delegates to `appendToRoot`), `splitActiveTile` (delegates to `splitPane`), `removeTile` (delegates to `removePane`), `dropTile` (delegates to `applyDrop` with Working Area `centerBehavior: 'swap'`), `swapTiles`, `resizeTreeSash` (passes `minPaneSize = { width: 180, height: 120 }` + host `contentBounds`), `equalizeTreeBranch`, `equalizeLayout`.
   - Implement `getTileBounds(layout, host)`, `getSashes(layout, host)`, `getVisualOrder(layout, host?)`, `navigateTile(layout, tileId, direction, host?)`.
   - Implement strict `validateLayout(layout)`: validates every `TileDescriptor` (same profile/runtime/ownerTileId/content invariants as v1), validates `layout.tree` with `maxItemsPerPane: 1`, and enforces exact 1-to-1 bijection between `layout.tiles` IDs and `layout.tree` leaf IDs (`leaf.id === tile.id === leaf.items[0]`).
2. **Implement deterministic `migrateV1Layout` in `reviveLayout()`:**
   - When `source.version === 1`: validate the v1 track weights & tile rects, revive URIs on all tiles, build each tile's normalized `[x0, x1] × [y0, y1]` rectangle from v1 track cumulative weights and presentation spans.
   - Recursive guillotine partitioner: find full horizontal cut lines `y` (where no tile spans strictly across `y`) or full vertical cut lines `x` (where no tile spans strictly across `x`), split tiles into bands with exact weight ratios `bandSpan / totalSpan`, and recurse.
   - Non-guillotine fallback: if a subset of ≥2 tiles has no full cut (pinwheel), sort by `(y0, x0, id)`, group by distinct `y0` bands into a vertical branch of horizontal branches with proportional weights.
   - Run `normalizeSplitTree` + `validateLayout` on the migrated v2 result.
3. **Update `multiplexerCommands.ts`:**
   - Add `MultiplexerDragPreview`: `{ readonly sessionId: string; readonly sourceTileId?: string; readonly previewRect: LayoutBounds; readonly actionLabel: string }`.
   - Replace `place` / old `sash` / `restoreTrackWeights` with:
     - `{ readonly type: 'dropTile'; readonly tileId: string; readonly target: DropTarget }`
     - `{ readonly type: 'swapTiles'; readonly sourceTileId: string; readonly targetTileId: string }`
     - `{ readonly type: 'resizeSash'; readonly branchId: string; readonly index: number; readonly deltaWeight: number }`
     - `{ readonly type: 'equalizeBranch'; readonly branchId?: string }` (omitting `branchId` equalizes the whole layout)
   - Extend `dockSurface`, `addSurface`, `add`, and `prepareProject` / `commitProject` to accept an optional `dropTarget?: DropTarget` (falling back to existing `direction`/`relativeTo` or append-right when omitted, preserving CLI and Command Palette ergonomics).
4. **Update `multiplexerWindow.ts` & `multiplexerMainService.ts`:**
   - Wire new command types in `MultiplexerMainService` command validation allowlist and `execute()` switch.
   - Pass `session.shell.contentBounds` to `resizeTreeSash` so min-pixel clamping uses the true host content area.
   - Support optional `dropTarget` during `addSurface` / `dockSurface` / `commitProject` (placing a combined standalone project or docked surface directly into the previewed tree slot!).
   - In `MultiplexerWindow`, add `validatedIpcMain.on('vscode:multiplexerDragPreview', ...)`:
     - Validate sender belongs to this `MultiplexerWindow` (tile or hosted surface) and validate payload schema (`null` to clear, or valid finite `previewRect` + short `actionLabel` + `sessionId`).
     - Deduplicate unchanged broadcasts and send `vscode:multiplexerDragPreview` to every tile and hosted surface in this window.
     - Auto-clear preview whenever `setLayout()` runs, `overlayOwners` becomes non-empty, a tile closes, or `host.win` emits `'blur'`.
5. **Update and expand unit tests** (`multiplexerLayout.test.ts`, v1→v2 migration suite, `multiplexerLayoutStore.test.ts`).

## Caveats & Edge Cases

- **Sender validation on `vscode:multiplexerDragPreview`:** Just like `vscode:multiplexerChrome` and `vscode:multiplexerOverlay`, verify `this.fromSender(event.sender)` belongs to this `MultiplexerWindow` so a renderer from another Working Area window cannot inject or clear previews in the wrong window.
- **Standalone window dragging `PROJECT_HANDLE_MIME` into Working Area:** During a cross-window drag from a standalone window into a Working Area window, `dragover` fires in the *destination* Working Area tile's renderer, so `this.fromSender(event.sender)` IS a valid tile of the destination `MultiplexerWindow`!
- **`removeTile` with owned hosted surfaces:** `MultiplexerWindow.removeTile()` removes all owned surfaces (`tile.ownerTileId === tileId`) before removing the owning project tile — keep this exact loop order so `validateLayout()` never sees an orphaned surface after intermediate removals.
- **`navigateTile` without host bounds:** `navigateTile` in `MultiplexerWindow.registerNavigation` should pass `this.currentContentBounds ?? { x: 0, y: 0, width: 1000, height: 1000 }` so spatial navigation uses real pixel geometry.
- **Persistence safety (`multiplexerLayoutStore.ts`):** Do not overwrite the on-disk v1 entry until the next layout write (or write migrated v2 safely after successful `reviveLayout`); if a v1 payload is genuinely corrupted (invalid URIs, missing activeTileId, overlapping tiles), preserve it in `multiplexer.layout.rejected` as today.

## Potential Gaps & Pitfalls (with Recommendations)

- **Gap: `commitProject` drops into a layout that changed while the confirmation dialog was open.** Between dropping a standalone project handle (showing confirmation modal) and clicking "Recreate Project", the user or another command might close the target tile referenced by `dropTarget.paneId`.
  - *Recommendation:* Validate `dropTarget` at commit time; if the referenced `paneId` no longer exists, degrade gracefully to `appendProject` instead of failing the project transfer!
- **Gap: Floating-point cuts during v1 guillotine migration.** Cumulative track weight sums (`0.333333 + 0.333333 + 0.333333`) can differ by `1e-12`.
  - *Recommendation:* Compare v1 cut coordinates using an epsilon (`1e-6`) when testing whether a tile spans across a candidate cut line.

## Verification Checks

- Run unit tests for `vscode/src/vs/platform/multiplexer/test/common/multiplexerLayout.test.ts`, migration tests, `multiplexerLayoutStore.test.ts`, and `multiplexerOverlay.test.ts`.
- Verify zero remaining references to `multiplexerLayoutReflow` or removed v1 fields (`rowStart`, `columnStart`, `presentationRowStart`, `restoreTrackWeights`) across `vscode/src/vs/` (except inside the v1 migration reader).
- Verify TypeScript compilation (`vscode` compile check) passes cleanly for `platform/multiplexer`.
