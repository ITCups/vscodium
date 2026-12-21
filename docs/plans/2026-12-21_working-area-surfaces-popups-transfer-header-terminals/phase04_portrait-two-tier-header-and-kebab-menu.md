# Phase 04 — Portrait Two-Tier Tile Header & Kebab Actions Menu

## Goal

Implement the look-page-approved **`two-tier-narrow`** responsive Working Area tile header (`44px` two-tier micro header below `440px`, `32px` single row at `≥ 440px`) and simplify tile header actions across all widths to **Add**, **kebab (`⋮`)**, and **Close**—so project names remain unmistakably readable even in 270–340px portrait splits.

**Approved design reference:** `_review/portrait-tile-header/opt3_two_tier_narrow.html` ([hosted look page](https://pages.itcups-forge.ru/p/i0xKYtGXz0XPVex_frXP8A/working-area-tile-header-portrait-narrow-responsive-layout/), pick `two-tier-narrow`).

## Codebase Anchors

- `vscode/src/vs/platform/multiplexer/common/multiplexer.ts` — `TILE_HEADER_HEIGHT` (`32`), shared constants/helpers.
- `vscode/src/vs/workbench/electron-browser/multiplexer/machineCapsule.ts` — `populateTileHeaderHandle()`, `observeHeaderTagOverflow()`, `createMachineIconNode()`.
- `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.contribution.ts` — `MultiplexerContribution.header()` (~L660-L735), `render()` pending-card offset (~L636-L645), `addTile()` (~L740-L765).
- `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.css` — `.multiplexer-tile-header`, `.multiplexer-seg-capsule`, `.multiplexer-seg-machine`, `.multiplexer-seg-project`, `.multiplexer-attn-pill` (~L12-L139).
- `vscode/src/vs/workbench/electron-browser/multiplexer/tileWorkbenchLayout.ts` — `TileWorkbenchLayout.layout()` (`header = Math.min(TILE_HEADER_HEIGHT, ...)` ~L187-L198).
- `vscode/src/vs/workbench/electron-browser/multiplexer/workingAreaSashes.ts` — `openWorkingAreaLayoutMenu()`.
- Existing tests: `vscode/src/vs/workbench/electron-browser/multiplexer/test/multiplexerContribution.test.ts`, `vscode/src/vs/workbench/electron-browser/multiplexer/test/machineCapsule.test.ts` (if present).

## Ordered Implementation Steps

1. **Introduce a single shared pure header-height helper:**
   - In `vscode/src/vs/platform/multiplexer/common/multiplexer.ts`, export:
     - `TILE_HEADER_NARROW_BREAKPOINT = 440` (CSS px)
     - `TILE_HEADER_NARROW_HEIGHT = 44` (CSS px)
     - `computeTileHeaderHeight(tileWidthCssPx: number, tileHeightCssPx?: number): number` — returns `TILE_HEADER_NARROW_HEIGHT` (`44`) when `tileWidthCssPx > 0 && tileWidthCssPx < TILE_HEADER_NARROW_BREAKPOINT`, else `TILE_HEADER_HEIGHT` (`32`), clamped to `tileHeightCssPx` when supplied.
   - Update `TileWorkbenchLayout.layout()` (~L191) to compute `const header = computeTileHeaderHeight(bounds.width / zoom, bounds.height / zoom)` instead of hardcoded `TILE_HEADER_HEIGHT`.
   - Update `MultiplexerContribution.header()` and pending-card positioning (`render()`, ~L637) to use the exact same `computeTileHeaderHeight(bounds.width, bounds.height)` and set `--tile-header-height` on each `.multiplexer-tile-header` element (so mixed-width tiles in the same Working Area—e.g., a 340px portrait column beside a 600px column—each get their exact own header height!).

2. **Build the `two-tier-narrow` header DOM & CSS:**
   - Below `440px` (`header.classList.toggle('multiplexer-header-stacked', isNarrow)`):
     - **Top micro-row (`14px` tall):** machine SVG/emoji icon (`10px`) + full machine label (e.g., `Home server` / `Workstation`) + muted compact `#tags` (truncated cleanly with `text-overflow: ellipsis`, never wrapping).
     - **Bottom main row (`28px` tall):** draggable title handle containing `[project-badge | project-name]` with `flex: 1 1 0; min-width: 0` (removing the old `max-width: 72%` capsule cap so the project name uses 100% of available space), compact attention pill (`? 1` / `! 1` / `✓ 1` without the verbose word suffix in stacked mode), and compact `+`, `⋮`, `×` icon buttons.
   - At `≥ 440px` (standard `32px` single row):
     - Single horizontal row with `[machine-icon Machine | project-badge Project]` capsule (removing the artificial `max-width: 72%` cap when there are no tags, and keeping `min-width: 0` on `.multiplexer-seg-project`), icon-first tags with `+N` overflow when space allows, full attention pill (`? 1 input`), and `+ Add`, `⋮`, `×`.
   - Preserve all existing machine-tint washes, High Contrast overrides, active top border (`2px solid focusBorder`), drag-to-split handle (`titleHandle.draggable = true`), and Hub Notifier `header-wash-edge-glow` attention gradients in both 32px and 44px states.

3. **Simplify right-side actions to `Add`, `⋮` (kebab), and `Close`:**
   - Keep **Add** (`+ Add` at ≥ 440px, `+` icon at < 440px) and **Close** (`×` icon button with clear `title="Close tile"` / `aria-label="Close tile"` and subtle red hover) directly on the header.
   - Replace the old `+ Project`, `Layout`, and `Transfer` buttons with a single **`⋮` kebab button** (`aria-label="More tile actions"`, `aria-haspopup="menu"`) opening a native VS Code `IContextMenuService` menu (or QuickPick fallback) containing:
     - **Add Projects…** (`workbench.action.workingArea.addProjects` — fixed in Phase 03!)
     - **Layout…** (`openWorkingAreaLayoutMenu(...)`)
     - **Transfer Files…** (`Copy`, `Move`, `Recoveries`)
     - Separator
     - **Detach to Separate Window** (`workbench.action.workingArea.detachProject`, for project tiles)
   - Note: Using `IContextMenuService.showContextMenu(...)` for the `⋮` kebab menu automatically integrates with `TileWorkbenchLayout`'s `contextMenuOverlapsSibling()` overlay elevation from Phase 02, so the kebab menu is never clipped by adjacent tiles!

## Caveats & Edge Cases

- **Mixed-width tiles in the same host window:** A Working Area may have a 340px tile (44px header) next to a 640px tile (32px header). Because `TileWorkbenchLayout` runs per tile renderer using its own `bounds.width / zoom`, and `MultiplexerContribution.header()` sets `header.style.height = `${headerHeight}px`` per tile, each tile's header and editor viewport stay perfectly aligned independently.
- **Dragging from the micro-row vs. main row:** Make the entire left draggable zone (or both the micro-row and project capsule button) trigger the tile drag handle so users don't miss drag-to-split when grabbing near the top of a narrow tile.
- **Sash resize crossing the 440px breakpoint:** While dragging a sash across 440px, `TileWorkbenchLayout.layout()` and `MultiplexerContribution.render()` both run on the new bounds; verify there is no 1px gap or double-border flicker at 439px ↔ 440px.
- **Zoom levels (`zoom != 1`):** Always evaluate `tileWidthCssPx = bounds.width / zoom` consistently in both `MultiplexerContribution` and `TileWorkbenchLayout` so the breakpoint triggers simultaneously in both places.

## Potential Gaps & Pitfalls (with Recommendations)

- **Pitfall 1 — Hardcoded `TILE_HEADER_HEIGHT` left behind in drag-docking or view-tile bounds:**
  - *Recommendation:* Grep all occurrences of `TILE_HEADER_HEIGHT` across `vscode/src/` during implementation; update project-tile consumers (`tileWorkbenchLayout.ts`, `multiplexer.contribution.ts` view-tile bounds at ~L515, pending cards at ~L637) to call `computeTileHeaderHeight(bounds.width, bounds.height)`, while keeping `HostedSurface` (`auxiliaryEditorPart.ts`, `workingAreaSurfaces.ts`) on `TILE_HEADER_HEIGHT` (32px).
- **Pitfall 2 — Custom DOM kebab dropdown gets clipped by sibling `WebContentsView`:**
  - *Recommendation:* Do **not** build a hand-rolled `div.menu` dropdown inside the tile DOM—use VS Code's `IContextMenuService.showContextMenu` (anchored to the `⋮` button rect) so Phase 02's `multiplexerOverlay` raises the menu cleanly above all sibling tiles.
- **Pitfall 3 — Attention frame (`multiplexer-tile-attention-frame`) or border misaligned with 44px header:**
  - *Recommendation:* `multiplexer-tile-attention-frame` wraps the full tile rect `{ left, top, width, height }` and is unaffected by header height; verify visually that `.hdr.active` 2px top border and attention pulse border look crisp at both 32px and 44px.

## Planned Regression Tests & Verification

- **Unit tests** in `vscode/src/vs/workbench/electron-browser/multiplexer/test/`:
  - `computeTileHeaderHeight`: returns `44` for `270`, `340`, `439`; returns `32` for `440`, `500`, `840`; clamps cleanly when `tileHeightCssPx < 44`.
  - Header DOM rendering at `340px` vs `500px`: verifies `.multiplexer-header-stacked` class, presence of micro-row machine name + full project name, compact attention pill (`? 1` vs `? 1 input`), and exact right-side button set (`+`/`+ Add`, `⋮`, `×`) with kebab invoking `Add Projects…`, `Layout`, `Transfer Files…`, `Detach`.
  - `TileWorkbenchLayout` test: verifies `setEditorTileBounds` shifts `y` by `44` when tile CSS width `< 440` and `32` when `≥ 440` (including non-1.0 zoom).
- **Proportionate smoke check:** Resize a 2-column Working Area window to portrait width (~700px total -> ~340px per tile) with `hub_notifier` and `agent_tracker` on `Home server`; confirm both headers show `Home server` on the micro-row and full project names below with zero editor overlap, and verify clicking `⋮` shows all folded actions above sibling tiles.
