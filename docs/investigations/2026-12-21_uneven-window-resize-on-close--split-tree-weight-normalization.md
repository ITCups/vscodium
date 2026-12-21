# Investigation: Uneven window resizing when closing a project or terminal window

- **Started:** 2026-12-21 · **Last updated:** 2026-12-21
- **Status:** open
- **Symptom:** When a project window (Working Area tile) or terminal window (Working Area terminal surface or Project Area nested Terminal split pane) is closed, surviving windows do not take space evenly — some windows take significantly more space than others.
- **Affected targets:** Local VSCodium desktop build (`vscode/src/vs/platform/multiplexer/common/splitTreeLayout.ts`, shared by Working Area and Project Area `Terminal` tab).
- **Invasiveness agreed:** read-only investigation.
- **Changes made on live systems:** none.

## TL;DR

Both Working Area project/surface tiles and Project Area nested Terminal panes share the pure split-tree layout engine in `vscode/src/vs/platform/multiplexer/common/splitTreeLayout.ts`. Closing a pane calls `removeLeafNode()` → `normalizeWeights()`, which redistributes the closed pane's weight **proportionally** to each surviving sibling's existing weight (`weight / remainingSum`) instead of returning space to the split partner or equalizing. Because `splitPane()`, `applyDrop()`, `dockLeafAtRootEdge()`, and `normalizeNode()` routinely produce unequal sibling weights within a flattened branch, larger windows absorb proportionally more of every closed window's space (e.g., splitting one half of a 50/50 pair and closing the split turns `600 / 600` into `800 / 400`, then `960 / 240` on repeat).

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

## How to reproduce / check

Run from repo root against the compiled `splitTreeLayout.js`:

```powershell
node --input-type=module -e "import * as st from './vscode/out/vs/platform/multiplexer/common/splitTreeLayout.js'; const r={x:0,y:0,width:1200,height:800}; let t=st.appendToRoot(st.createSplitTree('P1','P1'),'P2','P2'); t=st.splitPane(t,'P2','right','Term','Term'); t=st.removePane(t,'Term',r); console.log(st.computePaneBounds(t,r).map(b=>b.paneId+':'+b.width));"
```

Current buggy output: `[ 'P1:800', 'P2:400' ]`.

## Open questions / follow-ups

Decide the desired resizing policy before implementing a fix (and syncing to `patches/90-project-multiplexer.patch`):
1. **VS Code `Sizing.Auto`-style policy (recommended):**
   - On `removeLeafNode`: if all children in the branch were equal (within epsilon) before removal, equalize survivors to `1 / (N - 1)`; otherwise, give the closed pane's weight to an adjacent sibling (e.g. `index - 1`, or `0` if closing index 0) rather than scaling all unrelated panes proportionally.
   - On same-axis `splitPane` / `applyDrop` reordering: preserve uniform weights when splitting or reordering within an already-equal branch (or keep manual splits localized to the split pair so closing restores the exact pre-split sizes).
2. **Always equalize branch on close:** simpler (every close resets the parent branch to `1 / remaining`), at the cost of resetting manual sash resizes in that branch.
3. **Equal-share additive redistribution on close:** add `removedWeight / remaining` equally to each survivor (prevents larger panes from taking more space, though a split-and-close of `P2` in `[0.5, 0.25, 0.25]` still shifts `P1` from `0.5` to `0.625`).
