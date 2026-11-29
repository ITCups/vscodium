# Phase 02 — Dynamic layout and persistence

## Context and outcome

The approved default is one equal-width row that fills all available space. Users can turn it into a custom grid and expect the same projects, topology, active tile and proportional sizes after restart. Existing editor `SerializableGrid` proves the grid operations but cannot own independent project views, so the multiplexer gets its own small layout model.

**Done when:** five projects open equally in one row; tile drag/split/sash operations work; all space remains filled; restart restores the same proportional layout and projects; display/window resizing preserves proportions.

## Files

### Add
- `vscode/src/vs/platform/multiplexer/common/multiplexerLayout.ts` — versioned topology, normalized weights, validation and spatial navigation.
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerLayoutStore.ts` — application-scoped persistence and migration.
- `vscode/src/vs/workbench/browser/multiplexer/multiplexerLayoutController.ts` — renderer-to-native view layout coordination.
- `vscode/src/vs/workbench/browser/multiplexer/multiplexerShell.ts` — tile drag handles, sash input and shell commands.
- `vscode/src/vs/platform/multiplexer/test/common/multiplexerLayout.test.ts`.

### Modify
- `vscode/src/vs/platform/multiplexer/common/multiplexer.ts` — layout command/result DTOs.
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerWindow.ts` — atomic native bounds and stacking updates.
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts` — project open/close/reorder orchestration.
- `vscode/src/vs/code/electron-browser/multiplexer/multiplexer.ts` — actual shell interactions.
- `vscode/src/vs/workbench/browser/layout.ts` — only the explicit compact/tile-mode API needed by project views.

## Implementation

1. Define `MultiplexerLayoutNode` as a leaf project ID or horizontal/vertical branch with children and numeric weights. Validate unique IDs, finite positive weights, known projects and a single root.
2. Normalize every sibling set after open/close/move/resize. New projects enter one horizontal root with equal weights; an explicit split converts the target leaf into a branch. Enforce usable minimum fractions without allowing zero/invisible accidental tiles.
3. Convert the validated tree plus host content rectangle into integer view bounds in one commit. Round without cumulative gaps/overflow and keep the active view’s native chrome composition synchronized.
4. Implement tile drag reorder/split, sash resizing, Remove/Restore Project commands, and spatial focus. Ctrl+Alt+Arrow chooses the nearest tile in the requested direction; Ctrl+Alt+1…9 uses stable current visual order. Shell shortcuts are handled before forwarding input to a workbench.
5. Persist `{ version, projects, root, activeProjectId }` through the existing delayed atomic state service. Save project identity/workspace/remote descriptor and normalized weights, not pixels, process IDs, connection tokens or transient runtime errors.
6. Restore and validate state before creating views. Corrupt/unknown-version state produces a visible recoverable empty shell and preserves the bad state for diagnosis rather than crashing startup.
7. Keep normal editor-group layout persistence unchanged.

## Checks

- Unit tests: equal five-project row; split into 3-over-2; nested move; minimum-size clamp; normalization after close; proportional resize; spatial navigation; stable direct selection; corrupt-state rejection.
- Persistence test: close/reopen a store and compare project order, topology, active ID and normalized weights.
- Actual ultrawide smoke at 3440×1440: five equal columns, create a custom grid, adjust all sash directions, resize the window and restart.
- Verify keyboard-only operation and visible focus/active indication; ensure no native view intercepts another tile’s sashes.
