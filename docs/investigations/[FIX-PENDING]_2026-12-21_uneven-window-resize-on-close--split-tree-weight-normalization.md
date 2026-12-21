# Investigation: Uneven window resizing when closing a project or terminal window

- **Started:** 2026-12-21 · **Last updated:** 2026-12-21
- **Status:** fix-pending
- **Symptom:** When a project window (Working Area tile) or terminal window (Working Area terminal surface or Project Area nested Terminal split pane) is closed, surviving windows do not take space evenly — some windows take significantly more space than others.
- **Affected targets:** Local VSCodium desktop build (`vscode/src/vs/platform/multiplexer/common/splitTreeLayout.ts`, shared by Working Area and Project Area `Terminal` tab).
- **Invasiveness agreed:** reversible source and patch fix (VS Code `Sizing.Auto` policy).
- **Changes made on live systems:** Published `vscodium-1.143.17966-win32-x64.zip` (`sha256:19448d1e8ee57a46731ec2f28225955e12f410dc88a096438d783f49ca99cdaa`, VS Code commit `e646868227c3e3a9e3f24277c8c7220be42c0be7`, repo HEAD `6fdd06d`) to Project Hub Release Store (prior `1.143.17965` retained; undo: install `1.143.17965` or revert `1f1d2f9`, rebuild `VSCode-win32-x64`, and publish next patch).

## TL;DR

Both Working Area project/surface tiles and Project Area nested Terminal panes share the pure split-tree layout engine in `vscode/src/vs/platform/multiplexer/common/splitTreeLayout.ts`. Closing a pane previously called `removeLeafNode()` → `normalizeWeights()`, which redistributed the closed pane's weight **proportionally** to each surviving sibling's existing weight (`weight / remainingSum`), while `splitPane()`, `applyDrop()`, `dockLeafAtRootEdge()`, and `normalizeNode()` created unequal sibling weights inside flattened branches. Fixed by implementing VS Code `Sizing.Auto` semantics in `splitTreeLayout.ts` (preserving uniform distribution on same-axis splits and same-branch drag reorders, re-equalizing on close when the branch or survivors were uniform, and otherwise returning freed space to the adjacent sibling / split partner) and syncing `patches/90-project-multiplexer.patch`.

## Pipeline / data flow

- **Working Area (project / terminal / file / browser tiles):**
  `MultiplexerMainService` (`close`) → `MultiplexerWindow.removeTile()` → `multiplexerLayout.removeTile()` → `splitTreeLayout.removePane()` → `removeLeafNode()` → `normalizeWeights()` → `normalizeSplitTree()` → `computePaneBounds()` → `WebContentsView.setBounds()` / `TileWorkbenchView.setPresentation()`.
- **Project Area nested Terminal tab:**
  `TerminalUtilityEditor` close button → `ProjectAreaEditorInput.detachDisposedChild()` / `removeTerminal()` → `splitTreeLayout.removeItemFromPane()` → `removePane()` → `removeLeafNode()` → `normalizeWeights()` → `normalizeSplitTree()` → `TerminalUtilityEditor.reconcile()` → `computePaneBounds()`.

Note: Bounds propagation (`MultiplexerWindow.layout()`, `TileWorkbenchLayout.layout()`, `TerminalUtilityEditor.reconcile()`) faithfully applies whatever rectangles `computePaneBounds()` produces; the uneven sizing originates in the split-tree weight and flattening rules.

## Findings

### 1. Same-axis `splitPane` halves only the target pane inside a flattened branch, and `removeLeafNode` scales all survivors proportionally
- **Code:**
  - `vscode/src/vs/platform/multiplexer/common/splitTreeLayout.ts:483-511` (`insertLeafRelativeToPane`): when splitting along the parent branch's orientation, replaces `targetChild` (`w`) with two siblings (`w/2`, `w/2`) directly inside the parent branch, discarding the binary split pairing.
  - `vscode/src/vs/platform/multiplexer/common/splitTreeLayout.ts:736-754` (`removeLeafNode`) & `256-271` (`normalizeWeights`): drops the closed leaf and divides every remaining child's weight by `total = 1 - removedWeight`. Each survivor gains `removedWeight * (w_i / total)` — so a pane with 2× weight absorbs 2× more of the closed pane's freed space.
- **Measured repro (against compiled `vscode/out/vs/platform/multiplexer/common/splitTreeLayout.js` on `1200×800`):**
  - 2 equal panes (`P1: 600 | P2: 600`) → split `P2` right with `Term` (`P1: 600 | P2: 300 | Term: 300`) → close `Term` → **`P1: 800 | P2: 400`** (`P1` takes +200px, `P2` recovers only +100px).
  - Repeating split-and-close on `P2` ratchets further: **`P1: 960 | P2: 240`**.
  - 3 equal projects (`400 | 400 | 400`) → open a terminal tile from middle project `P2` (`400 | 200 | 200 | 400`) → close terminal → **`P1: 480 | P2: 240 | P3: 480`**.

### 2. Reordering via `applyDrop` (`pane-edge`) creates unequal weights even from an equal layout
- **Code:** `vscode/src/vs/platform/multiplexer/common/splitTreeLayout.ts:1165-1179` (`applyDrop` for `pane-edge`): calls `removePane(tree, source)` first, then `splitPaneWithLeaf(withoutSource, targetPaneId, direction, sourceLeaf)`.
- **Measured repro (`1200×800`):**
  - 3 equal projects (`P1: 400 | P2: 400 | P3: 400`) → drag `P1` to right edge of `P3` → **`P2: 600 | P3: 300 | P1: 300`**.
  - Closing `P1` then yields **`P2: 800 | P3: 400`**.

### 3. Collapsing a perpendicular nested branch flattens shrunk child weights into the grandparent
- **Code:** `vscode/src/vs/platform/multiplexer/common/splitTreeLayout.ts:285-307` (`normalizeNode`): when a branch collapses to one child whose orientation matches the grandparent, children are flattened with `weight = child.weight * grandChild.weight`.
- **Measured repro (`1200×800`):**
  - Nested layout `[A: 600×800 | (B: 600×400 / [C: 300×400 | D: 300×400])]` → close `B` → `BranchV` collapses to `[C | D]` and flattens into horizontal root as **`A: 600 | C: 300 | D: 300`**.
  - Closing `D` then yields **`A: 800 | C: 400`**.

### 4. Root-edge docking injects fixed unequal weights (`0.3` / `0.7`)
- **Code:** `vscode/src/vs/platform/multiplexer/common/splitTreeLayout.ts:555-583` (`dockLeafAtRootEdge`): cross-axis root-edge drop assigns `0.3` to the new pane and `0.7` to the existing tree; subsequent closes amplify any weight imbalance via `normalizeWeights`.

## Root cause

`splitTreeLayout.ts` uses **flattened multi-child branches with purely proportional weight renormalization on close (`weight / sum`)**, while same-axis splits (`splitPane`), edge moves (`applyDrop`), outer-rim drops (`dockLeafAtRootEdge`), and branch-collapse flattening (`normalizeNode`) routinely create unequal weights inside those branches. Because proportional scaling gives more freed space to whichever sibling is already larger—and flattening erases which sibling a closed pane was split from—closing a pane systematically skews window sizes toward larger, often unrelated panes.

By contrast, upstream VS Code's `SplitView.removeView()` (`vscode/src/vs/base/browser/ui/splitview/splitview.ts:677-695`) uses `Sizing.Auto`: if siblings were evenly distributed it re-equalizes all survivors, and otherwise it hands the closed pane's space to an adjacent reference sibling instead of scaling unrelated panes proportionally.

## Fix

- `vscode/src/vs/platform/multiplexer/common/splitTreeLayout.ts` (synced into `patches/90-project-multiplexer.patch`):
  - Added `areChildrenUniform()` (`UNIFORM_WEIGHT_TOLERANCE = 1e-4`) to detect evenly distributed branches.
  - Updated `insertLeafRelativeToPane()` (`splitPane`): when splitting a pane along its parent branch's orientation and siblings are already uniform, distribute all `N + 1` children equally (`1 / (N + 1)`); otherwise halve only the target pane without disturbing manual sash ratios.
  - Updated `removeLeafNode()` (`removePane` / `removeItemFromPane`): if the branch (or remaining survivors) were uniform, re-distribute equally (`1 / surviving`); otherwise hand the closed pane's freed weight directly to its adjacent sibling (matching an exact split-partner weight when unambiguous, splitting 50/50 between equal-weight flanks, or defaulting to the previous sibling `removedIndex - 1` / `0` when closing index 0) rather than scaling all unrelated panes proportionally.
  - Added `reorderWithinBranch()` in `applyDrop()` (`pane-edge`): same-branch drag reordering moves the child in place and preserves exact weights instead of removing and re-splitting.
- Regression tests added in `vscode/src/vs/platform/multiplexer/test/common/splitTreeLayout.test.ts`, `vscode/src/vs/platform/multiplexer/test/common/multiplexerLayout.test.ts`, and `vscode/src/vs/workbench/contrib/projectArea/test/browser/projectAreaEditorInput.test.ts`.
- Verification:
  - `tsc --noEmit --strict` on `splitTreeLayout.ts` + `splitTreeLayout.test.ts`: exit 0.
  - `npm run gulp transpile-client-esbuild` in `vscode/`: exit 0.
  - Node Mocha suite (`splitTreeLayout`, `multiplexerLayout`, `multiplexerLayoutReflow`, `workingAreaLaunch`, `multiplexerCli`): 36 passing (35 suite tests + 1 harness `Errors` check).
  - Electron renderer suite (`workingAreaDocking`, `projectAreaEditorInput`, `projectAreaEditorSerializer`, `terminalUtilityEditor`): 38 passing.
  - `python -m unittest discover -s scripts -v` (including Windows & Linux patch-layering checks): 19 passing.

## Rollout

| Target | Affected | Fix deployed | Verified | Date |
|---|---|---|---|---|
| `vscode/` source + `patches/90-project-multiplexer.patch` | yes | yes | yes (unit + renderer + patch-layering tests) | 2026-12-21 |
| Local `VSCode-win32-x64` / Project Hub desktop release | yes | yes (`v1.143.17966`) | Pending live desktop verification | 2026-12-21 |

## How to reproduce / check

Run from repo root against the compiled `splitTreeLayout.js`:

```powershell
node --input-type=module -e "import * as st from './vscode/out/vs/platform/multiplexer/common/splitTreeLayout.js'; const r={x:0,y:0,width:1200,height:800}; let t=st.appendToRoot(st.createSplitTree('P1','P1'),'P2','P2'); t=st.splitPane(t,'P2','right','Term','Term'); t=st.removePane(t,'Term',r); console.log(st.computePaneBounds(t,r).map(b=>b.paneId+':'+b.width));"
```

Expected fixed output: `[ 'P1:600', 'P2:600' ]` (previously `[ 'P1:800', 'P2:400' ]`).

## Open questions / follow-ups

- Verify in the auto-updated live desktop app (`v1.143.17966`), then promote this doc to `[RESOLVED]_`.
