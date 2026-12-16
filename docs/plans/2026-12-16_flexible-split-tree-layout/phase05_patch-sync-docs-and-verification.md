# Phase 05 — Patch Sync, Documentation & End-to-End Verification

## Context & Goal

Sync all `vscode/` source changes into the tracked VSCodium patch (`patches/90-project-multiplexer.patch`), update user documentation in `docs/usage.md`, and run proportionate automated test suites and build/smoke verification across both Working Area and Project Area Terminal multiplexing.

## Scope & Non-Goals

- **In scope:**
  - Regenerate/update `patches/90-project-multiplexer.patch` cleanly against the `vscode/` tree and verify clean `git apply --check`.
  - Update `docs/usage.md` (Project Multiplexer section) to document drag-and-drop split-tree placement, outer-rim full-span docking, per-branch sash resizing + double-click equalize, the compact Layout menu (replacing the old text-input description), and Project Area Terminal split panes.
  - Run unit tests, TypeScript compile checks, and a focused desktop smoke verification.
- **Out of scope:**
  - Publishing a release to Project Hub (only done when the user explicitly requests a build/publish after reviewing changes; follow `AGENTS.md` `scripts/publish_hub_release.py` if requested).
  - Unrelated patches or upstream VS Code updates.

## Key Decisions

- Keep all new files (`splitTreeLayout.ts`, `splitTreeOverlay.ts`, `splitTreeSashes.ts`, `splitTree.css`, tests) cleanly included in `patches/90-project-multiplexer.patch` with no stray debug files or unrelated diffs.
- Preserve existing `docs/usage.md` sections outside the Project Multiplexer section untouched.

## Codebase Anchors

- `patches/90-project-multiplexer.patch` — tracked fork patch containing all Project Multiplexer & Project Area files.
- `docs/usage.md` — Project Multiplexer section (lines 79–133, especially line 96 referencing old placement controls and line 112–115 referencing nested terminals).
- `vscode/src/vs/platform/multiplexer/test/**` — common + electron-main tests.
- `vscode/src/vs/workbench/electron-browser/multiplexer/test/**` — browser docking/sash tests.
- `vscode/src/vs/workbench/contrib/projectArea/test/**` — Project Area input/serializer/terminal tests.

## Files Touched

- Modify `patches/90-project-multiplexer.patch`
- Modify `docs/usage.md`

## Ordered Implementation Steps

1. **Run full focused automated test suites inside `vscode/`:**
   - Common + Electron-main tests: `splitTreeLayout.test.ts`, `multiplexerLayout.test.ts`, v1→v2 migration tests, `multiplexerLayoutStore.test.ts`, `multiplexerOverlay.test.ts`, `workingAreaLaunch.test.ts`, `workingAreaFolderRouting.test.ts`.
   - Browser tests: `workingAreaDocking.test.ts`, `projectAreaEditorInput.test.ts`, `projectAreaEditorSerializer.test.ts`, `terminalUtilityEditor.test.ts`.
   - TypeScript compile / ESLint layer check on all touched `platform/multiplexer` and `workbench/` paths.
2. **Update `docs/usage.md`:**
   - Replace the old line 96 text ("Placement controls accept one-based row, column, minimum row span and minimum column span...") with accurate documentation of:
     - Dragging tile headers onto pane edges (split), pane center (swap), or outer container edges (full-width row / full-height column) with live ghost preview.
     - Dragging independent per-branch sashes (and double-clicking a sash to equalize that branch).
     - Compact **Layout** menu (Equalize Row/Column, Equalize All, Swap, Move).
     - Project Area `Terminal` tab multi-pane splits, tab stacking, drag-to-split, and drag-outside-to-Working-Area promotion.
3. **Sync `patches/90-project-multiplexer.patch`:**
   - Inspect `git diff` / untracked files under `vscode/src/vs/platform/multiplexer/`, `vscode/src/vs/workbench/electron-browser/multiplexer/`, and `vscode/src/vs/workbench/contrib/projectArea/` so every modified and newly created file is captured in `patches/90-project-multiplexer.patch` (and removed `multiplexerLayoutReflow.ts` is cleanly recorded as deleted).
   - Verify patch cleanliness (no stray `.bak`, `_review/`, or unrelated file diffs).
4. **Focused desktop smoke verification (when desktop build is available / rebuilt):**
   - Open Working Area with 4+ projects: drag to build 2 columns on top + 3 columns on bottom using outer-rim drop, verify truthful cross-tile ghost preview, resize bottom row's column sash independently of top row, double-click sash to equalize, restart and verify persisted v2 layout restores identically.
   - Inside a project tile's `Terminal` tab: create 3 terminals, drag to split horizontally + vertically + stack tabs, resize sashes smoothly, double-click equalize, drag a terminal tab outside the Terminal container onto another tile to promote it to a Working Area tile, reload and verify terminal split layout persists.
   - Test migrating an existing saved v1 Working Area layout state into v2 on launch.

## Caveats & Edge Cases

- **Untracked new files in `vscode/`:** Remember that `git diff` in `vscode/` ignores untracked files unless staged (`git add -N`) or diffed explicitly — verify every new file (`splitTreeLayout.ts`, `splitTreeOverlay.ts`, `splitTreeSashes.ts`, `splitTree.css`, new tests) appears in `patches/90-project-multiplexer.patch`!
- **Windows line endings in patch files:** Keep LF (`\n`) line endings in `patches/90-project-multiplexer.patch` so Linux/CI patch application (`dev/patch.sh`) succeeds without CRLF mismatches.
- **No partial claims:** Report exact commands run and observed pass/fail output; if a full desktop Electron rebuild/smoke is deferred to a separate build step, state that explicitly in the completion report.

## Potential Gaps & Pitfalls (with Recommendations)

- **Gap: `eslint` `local/code-import-patterns` violations between `platform/multiplexer/browser` and `workbench/`.**
  - *Recommendation:* Run VS Code's ESLint check on every touched and created file before updating the patch so layer violations are caught before build time.
- **Gap: Existing `_review/` or local data directory holding a v1 layout during manual testing.**
  - *Recommendation:* Keep a backup copy of a real v1 `storage.json` fixture to verify real-world v1 → v2 migration once, then verify v2 → v2 round-trip.

## Verification Checks

- All unit & browser tests in `platform/multiplexer`, `workbench/electron-browser/multiplexer`, and `workbench/contrib/projectArea` pass.
- TypeScript compile & ESLint checks pass with zero errors on touched files.
- `patches/90-project-multiplexer.patch` contains all new/modified/deleted multiplexer & projectArea files with LF line endings and no unrelated diffs.
- `docs/usage.md` matches actual UI controls and behaviors.
