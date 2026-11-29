# Phase 05 — Nested editor utility tabs

## Context and outcome

Each project’s main working area presents outer Files, Terminal, Output, Ports and Problems tabs. Files owns a nested row of ordinary child file editors. Utilities retain native terminal-instance/output-channel controls. Existing `TerminalEditorInput`, editor serialization and view widgets provide primitives, but current editor groups own only one active `EditorPane` and panel views are not editor panes.

**Done when:** files open as child tabs under Files; terminal/output/ports/problems are outer utilities; child/utility activation, dirty/save/close, layout and persistent terminals survive reload; normal non-multiplexer projects may use the feature only when explicitly enabled by the same project-area mode.

## Files

### Add
- `vscode/src/vs/workbench/contrib/projectArea/common/projectAreaEditorInput.ts` — child file inputs, active utility/file, capabilities and delegation.
- `vscode/src/vs/workbench/contrib/projectArea/browser/projectAreaEditor.ts` — outer utility and nested file tab UI, focus and layout.
- `vscode/src/vs/workbench/contrib/projectArea/browser/projectAreaEditorSerializer.ts` — versioned child/utility persistence through the editor factory.
- `vscode/src/vs/workbench/contrib/projectArea/browser/projectArea.contribution.ts` — registration, commands, keybindings and menus.
- `vscode/src/vs/workbench/contrib/projectArea/browser/terminalUtilityEditor.ts` — active terminal host using `ITerminalEditorService` attach/detach semantics.
- `vscode/src/vs/workbench/contrib/projectArea/browser/panelUtilityEditors.ts` — scoped Output, Ports and Problems hosts.
- `vscode/src/vs/workbench/contrib/projectArea/test/browser/projectAreaEditorInput.test.ts` and `projectAreaEditorSerializer.test.ts`.

### Modify
- `vscode/src/vs/workbench/browser/parts/editor/editorGroupView.ts` and `editorPanes.ts` — integrate the project-area pane without recursive project-area children or changing ordinary editor-pane ownership.
- `vscode/src/vs/workbench/services/editor/common/editorService.ts` and browser editor service — route file-open/close/save requests to the active group’s Files child model in project-area mode.
- `vscode/src/vs/workbench/contrib/terminal/browser/terminalEditorService.ts`, `terminalEditor.ts` and `terminalActions.ts` — reveal/create terminals in the utility host while preserving persistent-session and drag behavior.
- `vscode/src/vs/workbench/contrib/output/browser/outputView.ts`, `contrib/markers/browser/markersView.ts`, and `contrib/remote/browser/tunnelView.ts` — extract/reuse widget bodies with explicit disposal and scoped context rather than moving the singleton PanelPart DOM.
- `vscode/src/vs/workbench/workbench.common.main.ts` or the existing contribution import boundary — register the feature.

## Implementation

1. Define one project-area input per participating editor group with `files: EditorInput[]`, `activeFile`, and `activeUtility`. Reject nesting another project-area input. Assign stable child identity through existing `EditorInput.matches` semantics.
2. Register the composite pane and serializer. Serialize each child through the existing editor factory, persist file order/active file/utility, and revive only serializable children. Preserve terminal process revival through `TerminalInputSerializer`; do not snapshot Output/Problems/Ports contents.
3. Route ordinary file opens to Files, preserving pinned/preview/dirty behavior, view state and child activation. Closing the last file leaves an empty Files utility rather than destroying unrelated utilities.
4. Delegate `isDirty`, save/saveAs/revert and close vetoes to the correct child set. Closing the project area checks every dirty child and reports its file; no auto-save.
5. Reuse terminal DOM attach/detach, layout, focus and active-instance handling. The outer Terminal utility contains the existing instance navigation; do not create a second nested terminal-tab row.
6. Extract Output, Problems and Ports widget hosts with their original project-local models/actions. Audit assumptions about active editor group, visibility, view context keys and focus. Do not share widget instances across editor groups or projects.
7. Implement keyboard tab navigation, mouse reorder and file drag within the owning project. Cross-project file-tab drag remains unavailable; explicit transfer is phase 06.
8. Keep normal editor tabs and panel behavior unchanged outside project-area mode.

## Checks

- Unit tests: open/reuse/reorder/close files; dirty aggregation and close veto; save/revert delegation; active utility; serializer round-trip; malformed state; no recursive composite; one project area per group.
- Terminal tests: switch Files→Terminal→Files without losing terminal output/focus/layout; revive a persistent terminal; utility channel selectors remain native.
- Desktop smoke: edit dirty files, close with veto/cancel, reload with multiple files and each utility active, use Output/Problems/Ports actions and verify live provider updates.
- Run focused existing editor and terminal suites to detect contract regressions, then exercise the same project area in two independent project views.
