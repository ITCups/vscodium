# Flexible Split-Tree Layout & Multiplexing System

- **Urgency:** normal
- **Detail:** detailed

## Summary

Replace the rigid global track-grid layout (`rows[] × columns[]` with text-input `row, col, rowSpan, colSpan` placement) in **Working Area (Project Multiplexer)** and upgrade the **Project Area nested `Terminal` tab** (`TerminalUtilityEditor`) to a single shared **Recursive Split Tree** layout and drag-and-drop system.

Both surfaces will share the same pure TypeScript layout engine (`splitTreeLayout.ts`) and shared browser overlay/sash primitives (`platform/multiplexer/browser/`), supporting arbitrary horizontal and vertical layouts, rows with different column counts, columns with different row counts, per-branch independent sash resizing, double-click branch equalization, truthful drag-over ghost previews (computed via `simulateDrop()`), and full-span outer-rim drop zones.

## Key Decisions (from `grill-me`)

- **Surfaces in scope:** Working Area (Project Multiplexer tiles) and Project Area's nested `Terminal` tab (`TerminalUtilityEditor`). Stock VS Code's bottom/side Integrated Terminal panel (`TerminalGroup` / `TerminalTabbedView`) is explicitly out of scope.
- **Core layout model:** Pure, headless **Recursive Split Tree** (alternating `horizontal` / `vertical` branches with normalized positive child weights, auto-flattened and auto-collapsed on mutations).
- **Per-host leaf & center-drop policy:**
  - **Working Area:** 1 tile per leaf; dropping on a pane's **center swaps** the two tiles.
  - **Project Area `Terminal` tab:** Tab-capable leaves; dropping on a pane's **center merges as a tab**; dropping on any **edge splits** (including self-pane edge split when a pane holds 2+ tabs).
- **Drop zones:** 4 local pane edges + pane center + 4 full-span outer container rim zones (allowing full-width rows or full-height columns across existing splits). No intermediate ancestor-branch edge zones.
- **Drag-over preview:** Truthful ghost footprint overlay computed via `simulateDrop()` + dimmed source + concise action pill (`Split`, `Full-width`, `Swap`, `Add Tab`). Live panes stay stationary until drop to avoid Electron `WebContentsView` relayout jank and terminal PTY `SIGWINCH` spam.
- **Working Area cross-view preview:** Because Electron `WebContentsView` does not support click-through overlays (`ignoreMouseEvents`), HTML5 DnD events in whichever tile is under the cursor report host coordinates to `electron-main`, which broadcasts the computed global `previewRect` to every sibling tile/surface renderer so each paints its clipped slice seamlessly (including full-span outer-rim previews across tile seams).
- **Sash resizing:** Independent per-branch sashes with minimum pane constraints (~180×120px Working Area, ~120×80px Terminal). Throttled live resize (~40ms) in Working Area; smooth live resize in Project Area Terminal. Double-clicking a sash equalizes all siblings in that split branch.
- **Project Area `Terminal` tab UX:** Compact per-pane tab bar (tabs + `+` + Split Right / Split Down + close `×`), replacing the single global bar. New terminals (`+` or OMP/AGY launch) open as a new tab in the active pane. Dragging inside the Terminal container arranges/splits within the Terminal tab (including its outer rims); dragging outside onto another tile or the Working Area header promotes the terminal into a Working Area tile (alongside right-click **Move Terminal to Working Area**).
- **Working Area controls, docking & migration:** Remove the text-input `Layout` prompt (`row, col, rowSpan, colSpan`), replace with a compact **Layout** action menu (Equalize sizes, keyboard/picker Move & Swap). Unify tile header drags, docked file/view/terminal drops (`workingAreaDocking.ts`), and standalone project-handle combine drops (`projectCombination.contribution.ts`) onto the same split-tree drop engine. Auto-migrate saved v1 track-grid layouts on load.

## Explicit Non-Goals (YAGNI)

- Modifying upstream VS Code's bottom/side Integrated Terminal panel (`TerminalGroup`, `TerminalTabbedView`, `TerminalTabsList`).
- Non-guillotine "pinwheel" layouts (4 interlocking tiles with no full horizontal or vertical cut).
- Tab-stacking multiple project workbenches inside a single Working Area slot.
- Intermediate ancestor-branch drop strips.
- Live pane reflow during drag hover.

## Cross-Phase Invariants & Caveats

1. **VS Code layer boundaries:**
   - Pure layout core (`vscode/src/vs/platform/multiplexer/common/splitTreeLayout.ts`) must have **zero DOM, Node, or Electron imports** so it compiles and runs identically in `electron-main`, `workbench`, and Node unit tests.
   - Shared DOM preview/sash helpers live in `vscode/src/vs/platform/multiplexer/browser/` so both `vscode/src/vs/workbench/electron-browser/multiplexer/` and `vscode/src/vs/workbench/contrib/projectArea/browser/` can import them without violating ESLint layer rules.
2. **Tree normalization invariant:** Every mutating operation in `splitTreeLayout.ts` must return a normalized, validated tree:
   - Every branch has `children.length >= 2` (1-child branches collapse to their sole child).
   - No branch directly contains a child branch of the same `orientation` (flattened proportionally by multiplying weights).
   - Sibling weights are finite positive numbers summing to `1` within `1e-9`.
   - Every leaf has `items.length >= 1`, `activeItemId` is in `items`, and all pane IDs, branch IDs, and item IDs are globally unique within the tree.
3. **Truthful preview invariant:** Both Working Area and Project Area Terminal must obtain preview rectangles exclusively from `simulateDrop()` using the exact same `DropTarget` passed on drop — never hardcode half-rect guesses in UI code.
4. **Workspace/patch workflow:** Code edits live inside `vscode/` (gitignored by root repo) and must be exported back into the tracked `patches/90-project-multiplexer.patch` in Phase 05 so clean builds reproduce all changes.
5. **Release rollout reminder:** Per `AGENTS.md`, after rebuilding `VSCode-win32-x64` (if requested after implementation), publish via `python scripts/publish_hub_release.py --package-win32-zip --auto-bump-patch` rather than manual directory swaps.

## Phases

| # | Phase | Status |
|---|---|---|
| 01 | [Shared Split-Tree Layout Engine]([COMPLETED]_phase01_shared-split-tree-engine.md) | done |
| 02 | [Working Area Layout v2, IPC & v1 Migration]([COMPLETED]_phase02_working-area-layout-and-migration.md) | done |
| 03 | [Working Area Drag Preview, Per-Branch Sashes, Layout Menu & Unified Docking]([COMPLETED]_phase03_working-area-drag-preview-sashes-and-docking.md) | done |
| 04 | [Project Area Nested Terminal Split-Tree Multiplexing]([COMPLETED]_phase04_project-area-terminal-multiplexing.md) | done |
| 05 | [Patch Sync, Documentation & End-to-End Verification]([COMPLETED]_phase05_patch-sync-docs-and-verification.md) | done |
