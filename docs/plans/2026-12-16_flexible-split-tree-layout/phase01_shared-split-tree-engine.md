# Phase 01 — Shared Split-Tree Layout Engine

## Context & Goal

Create the pure, headless TypeScript **Recursive Split Tree** engine that serves as the single source of truth for layout state, normalization, geometry, per-branch sash calculation, spatial navigation, drag hit-testing, and truthful drop simulation across both Working Area tiles and Project Area nested terminals.

## Scope & Non-Goals

- **In scope:**
  - Pure data structures, tree mutations, geometry calculation, sash descriptors, hit-testing, truthful preview simulation, validation, serialization helpers, and unit tests.
  - Shared browser-layer DOM primitives for the ghost preview overlay (including clipped cross-view rendering + action pill) and sash interaction helper.
- **Out of scope:**
  - Wiring into Electron main (`MultiplexerMainService`/`MultiplexerWindow`) or `TerminalUtilityEditor` (handled in Phases 02–04).

## Key Decisions

- **Orientation naming:** `'horizontal'` arranges children left-to-right (columns side-by-side); `'vertical'` arranges children top-to-bottom (rows stacked). Document this explicitly on the type so sash orientation (`horizontal` branch -> vertical divider line `col-resize`; `vertical` branch -> horizontal divider line `row-resize`) is unambiguous.
- **Policy-driven leaf & drop behavior:** Pass a `DropPolicy` object (`centerBehavior: 'swap' | 'stack'`, `outerRimPx`, `edgeRatio`, `maxEdgePx`, `allowSelfSplitWhenMultiItem`) rather than duplicating logic per host.
- **Deterministic ID allocation:** New pane/branch IDs use deterministic collision-free generation (`pane-1`, `branch-1`, ...) or caller-supplied IDs so unit tests and persistence are predictable.

## Codebase Anchors

- New pure core module: `vscode/src/vs/platform/multiplexer/common/splitTreeLayout.ts`
- New pure unit test suite: `vscode/src/vs/platform/multiplexer/test/common/splitTreeLayout.test.ts`
- New shared browser UI helpers:
  - `vscode/src/vs/platform/multiplexer/browser/splitTreeOverlay.ts` (renders clipped or full ghost footprint rect, true-edge-only borders, centered action pill, and source dimming)
  - `vscode/src/vs/platform/multiplexer/browser/splitTreeSashes.ts` (shared pointer-capture drag + double-click equalize + keyboard resize controller with optional throttle)
  - `vscode/src/vs/platform/multiplexer/browser/splitTree.css` (shared CSS variables/classes for `.split-tree-preview`, `.split-tree-preview-pill`, `.split-tree-sash`, `.split-tree-source-dragging`)
- Reference existing patterns:
  - `vscode/src/vs/platform/multiplexer/common/multiplexerLayout.ts` (current validation/bounds style)
  - `vscode/src/vs/workbench/electron-browser/multiplexer/workingAreaSashes.ts` (existing pointer-capture + throttle + keyboard accessibility pattern)
  - `vscode/src/vs/base/browser/ui/grid/grid.ts` (VS Code spatial navigation & orientation conventions)

## Files Touched

- Create `vscode/src/vs/platform/multiplexer/common/splitTreeLayout.ts`
- Create `vscode/src/vs/platform/multiplexer/test/common/splitTreeLayout.test.ts`
- Create `vscode/src/vs/platform/multiplexer/browser/splitTreeOverlay.ts`
- Create `vscode/src/vs/platform/multiplexer/browser/splitTreeSashes.ts`
- Create `vscode/src/vs/platform/multiplexer/browser/splitTree.css`

## Ordered Implementation Steps

1. **Define core types in `splitTreeLayout.ts`:**
   - `SplitOrientation = 'horizontal' | 'vertical'`, `SplitDirection = 'left' | 'right' | 'up' | 'down'`.
   - `SplitLeafNode`: `{ readonly kind: 'leaf'; readonly id: string; readonly items: readonly string[]; readonly activeItemId: string }`.
   - `SplitBranchNode`: `{ readonly kind: 'branch'; readonly id: string; readonly orientation: SplitOrientation; readonly children: readonly { readonly node: SplitTreeNode; readonly weight: number }[] }`.
   - `SplitTree`: `{ readonly root: SplitTreeNode; readonly activePaneId: string }`.
   - `LayoutRect`: `{ readonly x: number; readonly y: number; readonly width: number; readonly height: number }`.
   - `PaneBounds`: `LayoutRect & { readonly paneId: string; readonly activeItemId: string; readonly items: readonly string[] }`.
   - `SashDescriptor`: `{ readonly branchId: string; readonly index: number; readonly orientation: SplitOrientation; readonly x: number; readonly y: number; readonly width: number; readonly height: number; readonly branchExtent: number; readonly beforeWeight: number; readonly afterWeight: number }`.
   - `DropTarget`: discriminated union:
     - `{ readonly kind: 'pane-edge'; readonly paneId: string; readonly direction: SplitDirection }`
     - `{ readonly kind: 'pane-center'; readonly paneId: string; readonly action: 'swap' | 'stack' }`
     - `{ readonly kind: 'root-edge'; readonly direction: SplitDirection }`
   - `DropContext`: `{ readonly sourcePaneId?: string; readonly sourceItemId?: string; readonly external?: boolean }` (supports both in-tree drags and incoming external drops like docked files/views/standalone projects).
   - `DropPolicy`: `{ readonly centerBehavior: 'swap' | 'stack'; readonly outerRimPx: number; readonly edgeRatio: number; readonly maxEdgePx: number; readonly allowSelfSplitWhenMultiItem: boolean; readonly allowCenterOnExternal?: boolean }`.
2. **Implement tree construction, normalization & validation:**
   - `createSplitTree(paneId, itemId)` and `normalizeSplitTree(tree)`.
   - Normalization rules: recursively flatten child branches matching parent `orientation` (multiplying child weights by parent child's weight), collapse 1-child branches, re-normalize positive weights to sum to `1`, ensure `activePaneId` points to an existing leaf.
   - `validateSplitTree(tree, options?: { maxLeaves?: number; maxDepth?: number; maxItemsPerPane?: number })`: return human-readable error strings (never silently repair malformed input). Enforce finite positive weights, unique branch/pane/item IDs, non-empty leaves, `activeItemId` membership.
3. **Implement tree mutation primitives:**
   - `appendToRoot(tree, newPaneId, newItemId, orientation = 'horizontal')`: inserts a new child at the end of a root horizontal split with weight `1 / (count + 1)` scaling existing root siblings by `count / (count + 1)` (preserves existing ratios!).
   - `splitPane(tree, targetPaneId, direction, newPaneId, newItemId)`: splits target pane 50/50 in `direction` (if parent branch already matches direction's axis, inserts adjacent sibling taking half of target's weight; otherwise wraps target in a new branch).
   - `dockAtRootEdge(tree, direction, newPaneId, newItemId)`: inserts a full-span leaf along the outer root edge (default weight `min(0.35, 1 / (siblings + 1))` when inserting into same-axis root, or `0.3` when wrapping perpendicular root).
   - `addItemToPane`, `removeItemFromPane`, `setActivePaneItem`, `removePane` (collapses empty leaf and redistributes vacated weight proportionally among remaining siblings; selects visually nearest surviving pane when closing active pane).
   - `swapPanes(tree, paneA, paneB)` (swaps leaf payloads/IDs in place, preserving all weights and tree structure).
   - `applyDrop(tree, target, drag, options?)`: unified mutation for all `DropTarget` kinds — handles moving an existing single-item pane, detaching one tab from a multi-item pane to split/stack elsewhere, swapping, or inserting an external item!
   - `resizeBranchSash(tree, branchId, index, deltaWeight, containerRect?, minPaneSize?)`: adjusts `children[index].weight` and `children[index + 1].weight` keeping their sum constant, clamping against minimum pixel sizes recursively across descendants of both subtrees!
   - `equalizeBranch(tree, branchId)` and `equalizeAll(tree)`: resets child weights to `1 / children.length`.
4. **Implement geometry, sashes, visual ordering & spatial navigation:**
   - `computePaneBounds(tree, containerRect)`: deterministic integer pixel layout using cumulative rounded edges (eliminates 1px rounding gaps between adjacent panes!).
   - `computeSashes(tree, containerRect, thickness = 4)`: emits one `SashDescriptor` per adjacent child boundary in every branch (positioned along the shared divider edge, with exact `branchExtent` in pixels).
   - `getVisualOrder(tree, containerRect)`: sorts leaves top-to-bottom (`y`), then left-to-right (`x`), then `paneId`.
   - `navigatePane(tree, paneId, direction, containerRect)`: chooses the closest adjacent pane in `direction` using edge distance + cross-axis overlap (matching current `multiplexerLayout.ts` spatial feel, now operating on true pixel rectangles).
5. **Implement drop hit-testing & truthful simulation:**
   - `resolveDropTarget(tree, containerRect, point, drag, policy)`:
     1. Reject points outside `containerRect`.
     2. Check **outer rim** (`outerRimPx`, default ~18px from `containerRect` edges — only when the resulting root-edge dock is meaningful, e.g., skip outer rim if tree has only 1 leaf and `drag` is that sole leaf, or if `drag` is already the full-span edge child on that side!).
     3. Hit-test leaf rects from `computePaneBounds(tree, containerRect)`.
     4. Inside the hit leaf, compare pointer distance to its 4 edges against `edgeThreshold = Math.min(maxEdgePx, Math.round(axisExtent * edgeRatio))` (e.g., `edgeRatio = 0.25`, `maxEdgePx = 120`): if inside an edge strip, choose the nearest edge (`pane-edge`); otherwise `pane-center`.
     5. **No-op suppression:** Run `simulateDrop()` (or structural check) — if dropping produces an identical layout (e.g., single-item pane dropped onto itself, swapping a pane with itself, or moving a pane into its own immediate adjacent slot with no visual change), return `undefined`.
   - `simulateDrop(tree, containerRect, target, drag, newItemId?)`: runs `applyDrop()` on a copy (using a synthetic placeholder ID for external drags), computes `computePaneBounds(nextTree, containerRect)`, extracts the landed pane's exact `previewRect`, and returns `{ nextTree, target, previewRect, actionLabel }` where `actionLabel` is `'Split'` | `'Full-width'` | `'Full-height'` | `'Swap'` | `'Add Tab'`.
6. **Build shared browser UI helpers (`platform/multiplexer/browser/`):**
   - `splitTreeOverlay.ts`: `SplitTreePreviewOverlay` renders a fixed/absolute ghost rectangle clipped to an optional viewport rect (`clipRect` for Working Area per-tile slices; full container for Terminal tab). Computes which of the 4 borders (`top`, `right`, `bottom`, `left`) lie on the true outer perimeter of `previewRect` (vs an internal clip seam) so cross-tile previews never draw fake border lines across tile seams! Renders the centered action pill only when the preview's center point falls inside `clipRect`.
   - `splitTreeSashes.ts`: `installSplitTreeSash` handles `pointerdown` + `setPointerCapture`, `pointermove` (optional throttle ms — 40ms for Working Area, 0ms/rAF for Terminal), `dblclick` equalize callback, and `keydown` arrow resizing (`aria-orientation`, `role="separator"`).
   - `splitTree.css`: theme-token styles using `--vscode-focusBorder`, `--vscode-editor-selectionBackground`, `--vscode-sash-hoverBorder`, `--vscode-editorWidget-background`, `--vscode-editorWidget-foreground`.
7. **Write exhaustive unit tests in `splitTreeLayout.test.ts`.**

## Caveats & Edge Cases

- **Minimum pane size in nested subtrees:** When resizing a top-level vertical sash between Row 1 (`[A | B]`) and Row 2 (`[C / D]` stacked vertically), Row 2's minimum height is `2 * minHeight`, not `1 * minHeight`! Compute recursive `minSubtreeSize(node, axis, minSize)` so resizing never crushes nested panes below minimum.
- **Integer pixel rounding:** Use cumulative boundary rounding (`edges[i] = Math.round(sum * size)`, last edge = `size`) rather than independently rounding each child's `width`/`height`, preventing 1px seams or overlaps between adjacent Electron `WebContentsView`s.
- **No-op suppression on adjacent edge drops:** If Pane A is immediately left of Pane B inside the same horizontal branch, dragging Pane A to Pane B's **left** edge results in `[A | B]` again — suppress this no-op so the user never sees a preview that does nothing on drop.
- **Outer rim on single-pane layouts:** When a container has only 1 pane and you drag an *external* item (or a tab from a multi-tab pane), the outer rim and the sole pane's edge both produce the same split — prefer `'Split'` label when there's only 1 pane so the pill doesn't confuse the user with `'Full-width'` on a 1-pane screen.
- **Self-pane split with multi-tab leaf:** When a Terminal pane has 2+ tabs and the user drags Tab 1 to that same pane's edge, `applyDrop` must detach Tab 1 from `sourcePaneId` and split `sourcePaneId` into `[remaining tabs | Tab 1]` without collapsing the pane first.

## Potential Gaps & Pitfalls (with Recommendations)

- **Gap: Stable pane/branch IDs during normalization.** If `normalizeSplitTree` regenerates branch IDs on every mutation, an in-flight throttled sash drag (`branchId`) will fail mid-drag.
  - *Recommendation:* Preserve existing `branch.id` and `leaf.id` whenever a node survives normalization; only allocate a fresh ID when creating a genuinely new branch or leaf.
- **Gap: Floating-point drift after repeated sash drags.** Repeated `weight += delta` can accumulate `1e-12` error and trip strict sum validation.
  - *Recommendation:* Re-normalize weights at the end of `resizeBranchSash` (keeping the adjusted pair's sum exact and clamping against `1e-4` floor) and allow `1e-9` tolerance in `validateSplitTree`.

## Verification Checks

- Run Mocha unit tests for `splitTreeLayout.test.ts` covering:
  - Asymmetric layouts (2 columns in Row 1, 3 columns in Row 2, nested vertical sub-splits) and independent sash resizes.
  - Normalization (same-axis flattening, 1-child collapse, weight sum = 1).
  - Recursive min-pane-size clamping on nested subtrees.
  - `resolveDropTarget` + `simulateDrop` across local pane edges, outer rims, swap vs stack center behavior, multi-tab self-split, and no-op suppression.
  - Spatial navigation (`navigatePane`) and visual order (`getVisualOrder`) on non-uniform trees.
  - Validation rejection of cyclic/malformed/negative-weight/duplicate-ID inputs.
