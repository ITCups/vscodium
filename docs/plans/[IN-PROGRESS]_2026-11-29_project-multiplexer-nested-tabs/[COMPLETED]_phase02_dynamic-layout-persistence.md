# Phase 02 — Dynamic universal grid and persistence

## Context and outcome

The layout now includes project, file, extension-view, terminal and utility tiles. Any tile can span rows/columns and push other tiles into free space. The layout model must be deterministic, serializable and independent of native view pixels.

**Done when:** project tiles append equally to the initial row; regular tiles split the active tile; arbitrary tiles drag, resize and span tracks; overlaps push/reflow without losing content; implicit tracks are added when needed; restart restores tile content/runtime targets, placement, spans, track weights and active runtime.

## Files

### Add
- `vscode/src/vs/platform/multiplexer/common/multiplexerLayout.ts` — tile placement, track weights, validation, split/span/reflow and spatial navigation.
- `vscode/src/vs/platform/multiplexer/common/multiplexerLayoutReflow.ts` — deterministic overlap ordering, nearest-free placement and implicit-track growth.
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerLayoutStore.ts` — application-scoped persistence and migration.
- `vscode/src/vs/workbench/browser/multiplexer/multiplexerLayoutController.ts` — renderer-to-native layout coordination.
- `vscode/src/vs/workbench/browser/multiplexer/multiplexerShell.ts` — tile drag/span handles, sashes and shell commands.
- `vscode/src/vs/platform/multiplexer/test/common/multiplexerLayout.test.ts` and `multiplexerLayoutReflow.test.ts`.

### Modify
- `vscode/src/vs/platform/multiplexer/common/multiplexer.ts` — tile kind/content/runtime target and layout command DTOs.
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerWindow.ts` — atomic native bounds and stacking updates.
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts` — tile open/close/split/reorder orchestration.
- `vscode/src/vs/code/electron-browser/multiplexer/multiplexer.ts` — actual shell interactions.
- `vscode/src/vs/workbench/browser/layout.ts` — explicit compact/tile-mode API only.

## Implementation

1. Define versioned state:
   - `rows: { id, weight }[]` and `columns: { id, weight }[]` with finite positive weights.
   - `tiles: { id, kind, content, runtimeTarget, rowStart, columnStart, rowSpan, columnSpan }[]` using stable track IDs, not array indices alone.
   - `activeTileId` and `activeRuntimeId`; shell-only focus may leave `activeRuntimeId` unchanged.
2. Validate unique tile/track IDs, positive integer spans, known track boundaries, runtime target/content validity and exactly one placement per tile. Reject recursive content and unknown schema versions safely.
3. New projects append to the initial horizontal row and rebalance project columns equally. New regular tiles split the active tile in the requested direction, taking proportional space from its covered tracks and reflowing any affected neighbors through the same deterministic path.
4. Dragging a tile updates its requested start/spans. On collisions, order overlaps by visual row-major order and move each to the nearest suitable free placement that preserves its requested minimum span. Prefer the expansion direction, preserve relative order, and never move the tile being expanded. Derived neighboring spans may grow to absorb otherwise empty cells (owner decision: grow neighbors to fill gaps); never shrink below requested spans.
5. If no free placement exists, add an implicit track in the expansion direction and assign it a normalized weight based on neighboring tracks. Re-run placement once per displaced tile; detect cycles and fail to a visible layout-error state rather than looping or dropping content.
6. Sash resizing changes only the two adjacent track weights while preserving their sum. Spanned tiles follow their tracks. Enforce a compact minimum presentation; when space is constrained, collapse content chrome before changing the saved span.
7. Convert the grid plus host content rectangle into integer native bounds in one commit. Allocate rounding remainders deterministically so no gaps/overflow accumulate. Update active-expanded geometry in the same transaction.
8. Implement drag handles, span controls, Remove/Restore Tile, spatial Ctrl+Alt+Arrow and direct Ctrl+Alt+1…9 selection in current visual order. Focusing a regular tile activates its runtime target for shared chrome.
9. Persist through the existing delayed atomic state service. Save content/runtime descriptors and normalized grid state, not pixels, process IDs, connection tokens or transient errors. Corrupt state preserves evidence and opens a recoverable shell.

## Checks

- Unit tests: five-project equal row; regular split of a spanning active tile; row/column span growth; multi-tile overlap push; relative order; implicit-track growth; no infinite reflow; adjacent-only sash resizing; rounding; close/reopen and corrupt-state handling.
- Property-style deterministic sequences: arbitrary valid drag/span/resize operations never duplicate IDs, lose tiles, produce nonpositive weights or leave unintended overlaps.
- Persistence test: restore every tile kind/content/runtime target, exact track IDs/placement/spans/weights and active runtime; verify proportional resize to another display.
- Actual 3440×1440 smoke: five project columns; add a file, extension view and terminal tile; split active content; expand a file across two rows and columns; verify neighbors reflow and all space stays filled.
- Exercise mouse and keyboard placement/resizing, then restart and confirm the same layout. Normal editor-group persistence remains unchanged.
