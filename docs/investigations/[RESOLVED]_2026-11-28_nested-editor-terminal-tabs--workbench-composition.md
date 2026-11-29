# Investigation: nested editor and terminal tabs feasibility

- **Started:** 2026-11-28 · **Last updated:** 2026-11-29
- **Status:** resolved for the authorized implementation; owner accepted documented verification limits
- **Symptom:** The workbench cannot switch between files and terminals as nested tabs in the main editor working area.
- **Affected targets:** Local VSCodium Insiders source and build (`1.143.17954-insider`).
- **Invasiveness agreed:** owner authorized all seven implementation phases on 2026-11-29; verified custom Windows build installed side-by-side without replacing the locked previous installation.
- **Changes made on live systems:** Published private interactive look page v1 at https://pages.itcups-forge.ru/p/1OB0fagTMSJliEz-hOdhvA/nested-editor-and-terminal-tabs/ (expires 2026-12-28; shared with nobody). Undo: owner removes the hosted page through the look-page-host dashboard; local `_review/nested-editor-tabs/` remains.

## Look pages
- **Nested editor and terminal tabs:** https://pages.itcups-forge.ru/p/1OB0fagTMSJliEz-hOdhvA/nested-editor-and-terminal-tabs/ · v1 · expires 2026-12-28 · shared with nobody. Source and local page: `_review/nested-editor-tabs/`.

## TL;DR
Technically feasible. This source already supports terminals as ordinary editor tabs through `TerminalEditorInput` and `TerminalEditor`; no terminal-backend work is needed for mixed file/terminal tabs. True two-level tabs require a new composite editor/tab model and explicit child lifecycle behavior.

## Pipeline / data flow
Workbench editor area → editor groups and tabs → editor inputs/panes → existing `TerminalEditorInput` / `TerminalEditor` or text editor panes.

## Findings
### 1. Terminals already use the main editor-group contract
`src/vs/workbench/contrib/terminal/browser/terminal.contribution.ts:72-82` registers `TerminalEditorInput`, `TerminalEditor`, and `TerminalInputSerializer` with the standard editor registries. `terminalEditorService.ts:140-157` opens a terminal through `IEditorService` in the active or requested group. `terminalActions.ts:315-355` already provides create-in-editor and create-in-side-group commands.

### 2. Existing terminal lifecycle covers several required primitives
`terminalEditor.ts:76-103` attaches/detaches the terminal DOM on input changes and preserves layout. `terminalEditorSerializer.ts:18-43` revives persistent processes. `terminal.contribution.ts:83-102` contributes terminal editor drag/drop. These mechanisms are reusable evidence for mixed file/terminal tabs, but do not provide a second tab strip.

### 3. Nested tabs are a composite-editor feature, not a terminal feature
`src/vs/workbench/browser/parts/editor/editorPanes.ts:66-90` owns one active `EditorPane` per group. A true nested design therefore needs an owning editor input/pane or a broader editor-group model change, plus policies for child activation, close/dirty semantics, persistence, keyboard navigation, and drag/drop. The smallest safe product decision must be resolved before choosing between a contained composite and changes to the group model.

## How to reproduce / check
Inspect the current editor and terminal implementations and identify whether a terminal can be hosted by the existing editor-pane contract or requires a new composite editor.

## Product decisions
- Outer utility tabs include Files, Terminal, Output, Ports, and Problems. Files reveals a nested tab for each open file.
- Only Files uses a nested tab row. Terminal, Output, Ports, and Problems retain their existing native instance/channel selectors.
- Per project, restore file order, active file, active outer utility, and persistent terminal sessions. Output, Problems, and Ports repopulate from live providers rather than persisted snapshots.

## Open questions / follow-ups
- `docs/plans/[COMPLETED]_2026-11-29_project-multiplexer-nested-tabs/` — composite model/pane, native consumers and utilities implemented and installed; native validation reported no demonstrated defect, and owner explicitly accepted its recorded verification limits.
- Actual nested desktop proof covers shared untitled Save As, independent selection, terminal migration/close cancellation, Close Others and scoped Output ownership. Three fresh native processes prove persistent terminal process revival. See the companion [implementation ledger](%5BRESOLVED%5D_2026-11-28_cross-project-split-layout--per-window-remote-authority.md) for exact receipts and verification limits.
