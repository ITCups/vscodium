# Phase 03: Unit Tests, Electron E2E Verification, Patch Refresh & Release

## Goal

Verify all behavior with unit tests and isolated private-desktop Electron E2E runs, regenerate `patches/90-project-multiplexer.patch`, rebuild `VSCode-win32-x64`, run independent `completion_validator`, and publish the updated desktop build to Project Hub.

## Codebase Anchors

- `vscode/src/vs/platform/multiplexer/test/electron-main/workingAreaFolderRouting.test.ts`
- `_review/deep-working-area-testing/scenario-repro-hub-click.cjs`
- `_review/deep-working-area-testing/launch.py`
- `patches/90-project-multiplexer.patch`
- `scripts/publish_hub_release.py`

## Ordered Implementation Steps

1. **Unit tests:**
   - Update `workingAreaFolderRouting.test.ts` for the `'whenInWorkingArea'` default and `forceReuseWindow` standalone guard.
   - Add unit tests for `MultiplexerLayoutStore` (per-host read/write/clear + one-time `v1` migration).
   - Run multiplexer unit tests (`vscode` mocha suite for `multiplexer`).

2. **Isolated Electron E2E verification:**
   - Compile `vscode` (`out/`).
   - Update `_review/deep-working-area-testing/scenario-repro-hub-click.cjs` to assert the **fixed** behaviors end-to-end:
     1. Empty window #1 clicks `proj-a` -> adopts Window #1 in-place as Working Area #1 (no new window created).
     2. Standalone workspace window (`proj-b`) clicks `proj-c` -> replaces workspace in-place in that same standalone window (`proj-c`), does NOT jump to or focus Working Area #1.
     3. Standalone workspace window (`proj-c`) clicks `proj-a` (already open in Working Area #1) -> focuses Working Area #1 and activates `proj-a` tile.
     4. Second empty window (#2) clicks `proj-b` -> adopts Window #2 in-place as Working Area #2 (independent from Working Area #1; no focus jump to Working Area #1).
     5. Click in Working Area #1 opens in Working Area #1; click in Working Area #2 opens in Working Area #2.
     6. `Ctrl+click` (`focus: 'preserve'`) and `Shift+click` (`newInstance`) from standalone workspace window open a new standalone window without replacing the caller or jumping to a Working Area.
   - Run via `_review/deep-working-area-testing/prepare.cjs repro-hub-click` + `launch.py` and verify `result.json` shows `status: "passed"` with zero safety violations.

3. **Regenerate patch & rebuild `VSCode-win32-x64`:**
   - Regenerate `patches/90-project-multiplexer.patch` from the `vscode/` diff (ensuring clean layering over `00-*` patches).
   - Rebuild `VSCode-win32-x64` and verify `product.json` commit parity.

4. **Independent validation & rollout:**
   - Invoke `completion_validator` with original request, `grill-me` decisions, modified paths, and observed test/E2E results; fix any material gaps.
   - Commit verified changes (including plan completion rename `[COMPLETED]_` and any updated docs).
   - Publish to Project Hub via `python scripts/publish_hub_release.py --package-win32-zip --auto-bump-patch` (per `AGENTS.md`).

## Caveats & Edge Cases

- **Long-running build:** If rebuilding `VSCode-win32-x64` takes >2 minutes, wrap it with `antigravity/wrap.py` per `agent-tracker` rules.
- **Hidden desktop teardown exit code:** On Windows, Electron in a hidden private desktop may exit with `3221226505` after `app.exit(0)` during teardown; always inspect `result.json` (`status`, `assertions`, `safetyViolation`) as the authoritative E2E verdict.

## Verification

- Unit tests pass.
- Isolated Electron E2E `result.json` passes all assertions with zero safety violations.
- `patches/90-project-multiplexer.patch` applies cleanly and matches `vscode/` changes.
- `completion_validator` returns pass.
- Project Hub release published and verified.
