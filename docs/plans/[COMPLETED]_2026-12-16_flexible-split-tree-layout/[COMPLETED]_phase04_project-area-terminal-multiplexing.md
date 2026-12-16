# Phase 04 — Project Area Nested Terminal Split-Tree Multiplexing

## Context & Goal

Upgrade the **Project Area nested `Terminal` tab** (`ProjectAreaEditorInput` + `ProjectAreaEditorSerializer` + `TerminalUtilityEditor`) to use the exact same Phase 01 `SplitTree` layout engine and browser preview/sash primitives — enabling arbitrary 2D terminal layouts (horizontal, vertical, varying column counts per row), tab-capable terminal panes with compact per-pane headers, drag-and-drop with truthful ghost previews, smooth live sash resizing with double-click equalize, clean boundary handoff to Working Area promotion, and layout persistence.

## Scope & Non-Goals

- **In scope:**
  - `ProjectAreaEditorInput`: store terminal `SplitTree` (`centerBehavior: 'stack'`), active terminal pane ID, and tree mutation methods while preserving existing `terminalInput` / `terminalInputs` / dirty-close / `releaseMovedChild` contracts.
  - `ProjectAreaEditorSerializer`: upgrade to `version: 2` persisting `terminalLayout` + `activeTerminalPaneId` with full backwards compatibility for `version: 1` payloads.
  - `TerminalUtilityEditor`: multi-pane layout host mounting one `TerminalEditor` per leaf pane (keyed by `paneId`), compact per-pane tab bar (tabs + `+` + Split Right / Split Down + close `×`), drag-and-drop with shared `SplitTreePreviewOverlay` + `SplitTreeSashes`, and clean Working Area drag boundary.
  - `projectArea.css` styling and unit/browser tests.
- **Out of scope:**
  - Stock VS Code bottom/side Integrated Terminal panel (`TerminalGroup` / `TerminalTabbedView`).
  - Splitting the `Files`, `Output`, `Ports`, or `Problems` utility tabs.

## Key Decisions

- **Stable terminal item identity inside `SplitTree`:** Assign each tracked terminal `EditorInput` in `ProjectAreaEditorInput` a stable in-memory string ID (e.g., `term-1`, `term-2`, mapped via `BiMap` / paired `Map<EditorInput, string>` + `Map<string, EditorInput>`) so `SplitTree` stays pure string-ID based even when a terminal is renamed or replaced.
- **Per-pane compact header chrome:** Replace `.project-area-terminal-controls` (single global bar) with a per-pane 30–32px header (`.project-area-terminal-pane-header`) containing:
  - Draggable terminal tabs (`role="tab"`, active indicator, label, inline close `×`, right-click context menu retaining Rename / Change Color / Change Icon / Clear / Move to Panel / Move to Working Area / Kill).
  - Compact action icons on the right: `+` (new terminal tab in this pane), Split Right (creates a new terminal in a right split of this pane), Split Down (creates a new terminal in a bottom split of this pane).
- **Default new-terminal placement:** Clicking `+` or launching an agent (OMP/AGY in `Project Terminal` via `multiplexer.contribution.ts` line 244–253) adds the new terminal as a tab in the active pane (calling `setTerminalInput()`).
- **Clean drag boundary with Working Area:**
  - Dragging a terminal tab inside `.project-area-terminal` is handled by `TerminalUtilityEditor` (`event.preventDefault(); event.stopPropagation()`), supporting local pane edges, pane center (`Add Tab`), self-pane edge split (when pane has ≥2 tabs), and Terminal container outer rims (`Full-width` / `Full-height`).
  - Dragging outside `.project-area-terminal` (onto another Working Area tile or onto the tile's Working Area header bar) does not hit `.project-area-terminal`'s listeners, so `workingAreaDocking.ts` automatically takes over and previews promoting that terminal into an independent Working Area tile!
  - Right-click **Move Terminal to Working Area** continues working identically.
- **No flicker on split/move/resize:** Maintain a `Map<string, TerminalPaneHost>` keyed by `paneId`. On state change, reconcile DOM containers in place (update `left/top/width/height` + call `pane.layout()`); only create `TerminalEditor` instances for brand-new panes and dispose them for removed panes.

## Codebase Anchors

- `vscode/src/vs/workbench/contrib/projectArea/common/projectAreaEditorInput.ts` — `terminals`, `terminal`, `setTerminalInput()` (lines 253–268), `removeTerminal()` (lines 270–278), `detachDisposedChild()` (lines 296–303), `replaceChild()` (lines 394–422), `releaseMovedChild()` (lines 202–208).
- `vscode/src/vs/workbench/contrib/projectArea/browser/projectAreaEditorSerializer.ts` — `SerializedProjectArea`, `serialize()`, `deserialize()` (lines 17–135).
- `vscode/src/vs/workbench/contrib/projectArea/browser/terminalUtilityEditor.ts` — `TerminalUtilityEditor` (full 223 lines).
- `vscode/src/vs/workbench/contrib/projectArea/browser/projectAreaEditor.ts` — hosts `TerminalUtilityEditor` inside `.project-area-terminal` (search `this.terminal`).
- `vscode/src/vs/workbench/contrib/projectArea/browser/media/projectArea.css` — `.project-area-terminal-*` styles (lines 14–70).
- `vscode/src/vs/workbench/contrib/terminal/browser/terminalEditor.ts` — `TerminalEditor`: `setInput()`, `clearInput()`, `mousedown` handler (lines 76–136 — calls `this._terminalEditorService.activeInstance`).
- Existing tests:
  - `vscode/src/vs/workbench/contrib/projectArea/test/browser/projectAreaEditorInput.test.ts`
  - `vscode/src/vs/workbench/contrib/projectArea/test/browser/projectAreaEditorSerializer.test.ts`

## Files Touched

- Modify `vscode/src/vs/workbench/contrib/projectArea/common/projectAreaEditorInput.ts`
- Modify `vscode/src/vs/workbench/contrib/projectArea/browser/projectAreaEditorSerializer.ts`
- Modify `vscode/src/vs/workbench/contrib/projectArea/browser/terminalUtilityEditor.ts`
- Modify `vscode/src/vs/workbench/contrib/projectArea/browser/media/projectArea.css`
- Modify `vscode/src/vs/workbench/contrib/projectArea/test/browser/projectAreaEditorInput.test.ts`
- Modify `vscode/src/vs/workbench/contrib/projectArea/test/browser/projectAreaEditorSerializer.test.ts`
- Create `vscode/src/vs/workbench/contrib/projectArea/test/browser/terminalUtilityEditor.test.ts`

## Ordered Implementation Steps

1. **Add `SplitTree` state & operations to `ProjectAreaEditorInput`:**
   - Maintain `terminalTree: SplitTree | undefined` (undefined only when 0 terminals exist), `terminalIdByInput: Map<EditorInput, string>`, and `terminalInputById: Map<string, EditorInput>`.
   - Keep `get terminalInput()` returning the active terminal of `terminalTree.activePaneId` and `get terminalInputs()` returning all tracked terminals in stable order so existing callers require zero breaking changes.
   - Update `setTerminalInput(input, targetPaneId?)`:
     - If `input` already exists in the tree, focus its pane and activate its tab.
     - If `input` is new, allocate an ID and either `createSplitTree('pane-1', id)` (first terminal) or `addItemToPane(tree, targetPaneId ?? tree.activePaneId, id)`.
   - Update `removeTerminal(input)`, `detachDisposedChild(child)`, and `replaceChild(child, replacement)` to keep `terminalTree` synchronized (collapsing empty panes via `removeItemFromPane`, swapping `input` identity in-place on `replaceChild`).
   - Add public layout APIs on `ProjectAreaEditorInput`:
     - `get terminalLayout(): SplitTree | undefined`
     - `getTerminalById(id: string): EditorInput | undefined`
     - `getTerminalId(input: EditorInput): string | undefined`
     - `focusTerminalPane(paneId: string, terminal?: EditorInput): void`
     - `splitTerminalPane(paneId: string, direction: SplitDirection, newTerminal: EditorInput): void`
     - `dropTerminal(terminal: EditorInput, target: DropTarget): boolean` (uses `applyDrop` with `centerBehavior: 'stack'`, supporting moving between panes, self-pane edge split when pane has ≥2 tabs, and outer-rim full-span split)
     - `reorderTerminalTab(paneId: string, terminal: EditorInput, newIndex: number): boolean` (optional horizontal reorder inside a pane's own tab strip!)
     - `resizeTerminalSash(branchId: string, index: number, deltaWeight: number, containerRect: LayoutRect): void` (with `minPaneSize = { width: 120, height: 80 }`)
     - `equalizeTerminalBranch(branchId?: string): void`
     - `restoreTerminalLayout(tree: SplitTree): void` (used by deserializer)
2. **Upgrade `ProjectAreaEditorSerializer` to `version: 2`:**
   - Serialize `terminalLayout` as a compact JSON tree where leaf `items` store integer indices into `state.terminals` (and `activeItem` index), plus `activePaneId`.
   - On `deserialize()`:
     - Accept both `version: 1` (existing flat behavior: all deserialized terminals go into one default pane) and `version: 2`.
     - For `version: 2`, map each surviving deserialized terminal's old index → new terminal ID, prune any indices whose child serializer returned `undefined`, normalize the resulting `SplitTree`, and call `input.restoreTerminalLayout(tree)`. If the serialized layout is malformed, fall back cleanly to single-pane layout rather than dropping terminals!
   - Verify Combine/Detach (`projectCombination.contribution.ts` → `ProjectEditorPartState`) preserves the serialized `ProjectAreaEditorInput` v2 terminal layout automatically.
3. **Refactor `TerminalUtilityEditor` into a multi-pane split-tree host:**
   - Create a root `.project-area-terminal-grid` container (`position: relative; width: 100%; height: 100%`) plus a shared `SplitTreePreviewOverlay` (from `platform/multiplexer/browser/splitTreeOverlay.ts`) and a `.project-area-terminal-sashes` layer.
   - Maintain `panes = new Map<string, TerminalPaneHost>()` where each `TerminalPaneHost` owns:
     - Positioned `.project-area-terminal-pane` wrapper (`position: absolute`)
     - `.project-area-terminal-pane-header` (tabs + `+` + Split Right + Split Down)
     - `.project-area-terminal-pane-body.editor-instance` hosting its own `TerminalEditor` instance.
   - Reconcile panes on `input.onDidChangeState`, `input.onDidChangeLabel`, `show()`, and `layout()`:
     - Compute `PaneBounds[] = computePaneBounds(tree, rect)` and `SashDescriptor[] = computeSashes(tree, rect)`.
     - Create missing `TerminalPaneHost`s, dispose removed ones (calling `setVisible(false)` and `clearInput()` without disposing borrowed `TerminalEditorInput`s!), position all panes, sync each pane's active `TerminalEditorInput` (only calling `pane.setInput()` when that pane's active input actually changed!), and call `pane.layout(new Dimension(b.width, Math.max(0, b.height - HEADER_HEIGHT)))`.
     - Render sashes via `installSplitTreeSash()` with `throttleMs: 0` (smooth live resize via `requestAnimationFrame`), `onDoubleClick` -> `input.equalizeTerminalBranch(sash.branchId)`, and keyboard arrow resize.
   - **Capture-phase pane activation:** Add a capture-phase `pointerdown` listener on each `.project-area-terminal-pane` that immediately calls `input.focusTerminalPane(paneId)` and `terminalEditorService.setActiveInstance(activeTerm.terminalInstance)` BEFORE `TerminalEditor`'s bubble-phase `mousedown` handler executes!
   - **Empty state:** When 0 terminals remain (user closed the last terminal), show a clean empty state with a `+ New Terminal` button instead of a blank void.
4. **Wire drag-and-drop inside `TerminalUtilityEditor`:**
   - Make each `.project-area-terminal-tab` draggable (`draggable="true"`). On `dragstart`:
     - Set a local `PROJECT_AREA_TERMINAL_TAB_MIME` payload (`{ paneId, terminalId }`), AND ALSO set `TerminalDataTransfers.Terminals` (the terminal's `resource.toString()`) so dragging it **outside** `.project-area-terminal` seamlessly triggers Working Area's `workingAreaDocking.ts` promotion!
     - Track `activeLocalDrag = { paneId, terminalId }` in memory (since `dataTransfer.getData()` is unreadable during `dragover`) and add `.split-tree-source-dragging` on the dragged tab/pane.
   - On `dragover` inside `.project-area-terminal-grid`:
     - Recognize both `activeLocalDrag` (internal terminal tabs) and incoming external `TerminalDataTransfers.Terminals` (e.g., dragging a terminal from VS Code's bottom panel or an editor tab directly into a Project Area Terminal split!).
     - Compute local `(x, y)` relative to `.project-area-terminal-grid.getBoundingClientRect()`.
     - Call `resolveDropTarget()` + `simulateDrop()` with `centerBehavior: 'stack'`, `outerRimPx: 16`, `edgeRatio: 0.25`, `allowSelfSplitWhenMultiItem: true`.
     - Call `event.preventDefault(); event.stopPropagation()` whenever inside `.project-area-terminal-grid` so `workingAreaDocking.ts` does NOT fight for the Terminal container's outer edges!
     - Update `SplitTreePreviewOverlay` (or hide it if `target` is `undefined`).
   - On `drop`: hide preview, clear `activeLocalDrag`, call `input.dropTerminal(terminal, target)` (or adopt incoming external terminal input into `target`), and focus the dropped pane.
   - On `dragleave` (when leaving `.project-area-terminal-grid` completely, checking `!grid.contains(event.relatedTarget)`!) and `dragend`: hide preview immediately so if the pointer moves out to a Working Area tile/header, the Terminal preview disappears cleanly while Working Area's preview appears!
5. **Update `projectArea.css` & add tests.**

## Caveats & Edge Cases

- **`TerminalEditor` `mousedown` bug on inactive split panes:** Verified in `vscode/src/vs/workbench/contrib/terminal/browser/terminalEditor.ts` lines 128–136: `TerminalEditor`'s `mousedown` listener reads `this._terminalEditorService.activeInstance` instead of `this._editorInput.terminalInstance`. Without capture-phase `pointerdown` activation on each pane wrapper, right-clicking or middle-clicking an inactive split terminal pane dispatches to the wrong terminal!
- **Borrowed `TerminalEditorInput` disposal safety:** Never call `input.dispose()` when closing or detaching a `TerminalPaneHost` (keep the existing comment/invariant from `terminalUtilityEditor.ts` line 220). Only explicit user Kill (`terminalService.safeDisposeTerminal(instance)`) disposes a live terminal process; closing a tab via `×` should go through `terminalService.safeDisposeTerminal(instance)` (which respects `terminal.integrated.confirmOnKill`!).
- **Switching away from the `Terminal` utility tab (to `Files` / `Output`):** `TerminalUtilityEditor.setVisible(false)` must call `setVisible(false)` on **every** mounted `TerminalEditor` pane (not just the active one), and `setVisible(true)` must restore visibility and re-layout all panes when returning to `Terminal` so xterm canvas rendering stays crisp!
- **Initial auto-create on first open:** Preserve existing behavior where opening an empty `Terminal` tab for the first time creates one default terminal (`this.initialized`), while NOT auto-spawning a replacement terminal if the user explicitly kills the last terminal (`this.initialized === true`).
- **Tab bar overflow in narrow panes:** Inside narrow split columns, use `flex: 1 1 0; min-width: 0` with `overflow-x: auto; scrollbar-width: none` on the tab list and `flex-shrink: 0` on the `+` / Split Right / Split Down action icons so split/add controls remain reachable even in a 150px-wide terminal pane.

## Potential Gaps & Pitfalls (with Recommendations)

- **Gap: Dragging a terminal tab over xterm's `<canvas>` / `.xterm-screen`.** xterm sometimes captures pointer/drag events if listeners are attached only in bubble phase.
  - *Recommendation:* Attach `dragover`, `drop`, and `dragleave` on `.project-area-terminal-grid` in **capture phase** (`useCapture = true`), matching `workingAreaDocking.ts`.
- **Gap: Async `show()` races when user clicks Split Right twice rapidly.** `createInput()` is async (`terminalService.createTerminal()`).
  - *Recommendation:* Use a per-action non-blocking `Sequencer` (same pattern as `ProjectAreaEditor.updates`) or reconcile panes synchronously after each `ProjectAreaEditorInput` state update so rapid splits never leave orphaned `TerminalEditor` widgets or mismatched active inputs.
- **Gap: Moving a terminal out to Working Area (`releaseMovedChild`).** When a terminal is promoted from a split pane to a Working Area tile, `ProjectAreaEditorInput.releaseMovedChild()` calls `removeTerminal(input)`.
  - *Recommendation:* Verify `removeTerminal()` removes that terminal from `terminalTree`, collapses its pane if it was the last tab there, and updates `activeTerminalPaneId` cleanly without triggering `safeDisposeTerminal`.

## Verification Checks

- Run `projectAreaEditorInput.test.ts` covering:
  - Creating, splitting (left/right/up/down), stacking, self-pane edge splitting (2+ tabs), outer-rim full-span docking, removing/collapsing empty panes, resizing sashes with min-size clamping, and branch equalization.
  - `releaseMovedChild()` collapsing a vacated split pane without disposing surviving panes.
- Run `projectAreaEditorSerializer.test.ts` covering:
  - Round-trip serialization/deserialization of `version: 2` multi-row asymmetric terminal trees.
  - Backwards-compatible deserialization of `version: 1` payloads.
  - Graceful fallback when a serialized terminal index is missing/unserializable.
- Run new `terminalUtilityEditor.test.ts` covering:
  - Multi-pane rendering, in-place pane reuse on split/resize (no detach of surviving terminals), capture-phase activation on `pointerdown`, and drag-over boundary (`stopPropagation` inside `.project-area-terminal-grid`, pass-through outside it).
