# Phase 02 — Shared-runtime surfaces and docking

- **Status:** done; shared-runtime implementation, boundary review repairs and real isolated native/DOM docking smoke passed. Final installed rollout remains phase 07.
- **Parent:** [Working-area integration](README.md).
- **Depends on:** Phase 01 identity/launch semantics.

## Goal and architecture constraint

Several independently placed surfaces belong to one live project runtime. Docking an existing terminal/file/view preserves process, buffer and extension ownership instead of allocating a new runtime. The current WebContentsView-per-tile model must be cleanly migrated; do not implement a false move by reopening content in a different renderer.

Owner amendment permits explicitly confirmed recreation of existing views when live hosting is unsupported; cancel must leave content unchanged. It does not permit restarting the extension host or silently discarding transient UI.

## Read/change scope

vscode/src/vs/platform/multiplexer/common/{multiplexer,multiplexerLayout,multiplexerLayoutReflow}.ts; electron-main/{multiplexerMainService,multiplexerWindow,tileWorkbenchView,multiplexerLayoutStore}.ts. Workbench electron-browser/multiplexer/multiplexer.contribution.ts; contrib/projectArea/browser/{projectAreaEditor,terminalUtilityEditor,panelUtilityEditors}.ts; common/projectAreaEditorInput.ts; browser/parts/editor/{editorGroupView,editorDropTarget}.ts; native terminal services and native view layout interfaces discovered through references. Main owns patch integration and relevant existing tests/docs.

## Steps

1. Map native editor/view/terminal hosting and compositor constraints. Select a real shared-runtime multi-surface hosting design that can represent disjoint regions without overlaying siblings or cloning live extension UI. Demonstrate a running terminal and a live extension webview with retained ownership in independently resized placements before scaling the cutover. If evidence rules out a candidate, record why; never silently switch to independent runtimes.
2. Separate runtime/project descriptors from surface descriptors and placement. Migrate saved layouts, profile/backup identities and lifecycle participants losslessly. Unknown/invalid prior data stays recoverable. Remove obsolete one-runtime-per-surface assumptions and migrate all callers.
3. Reuse native terminal drag payloads and editor/view drag infrastructure. Center nests supported same-project content; edge creates a global surface. Reject cross-project center with a clear reason. Files remain real borrowed inputs, with dirty/save/close semantics intact. Show owning project/authority on global surfaces.
4. Support terminal/file/supported extension-view promotion, native drop previews and cancellation. Provide Move to Working Area, Open as Working Tile, New Terminal Tile, return-to-project and keyboard-accessible placement equivalents. Preserve existing sashes/spans/reflow and utility sessions.
5. Distinguish closing a surface from closing the owning runtime; never kill a terminal or discard dirty buffers merely because a placement disappears. Ensure lifecycle checks, transfer leases, active chrome, crash recovery and persistence cover all owned surfaces once.

## Visual review

Review drop zones and live-surface owner labels on the planned five-project ultrawide look page before final UI polish. Keep existing controls/styles unless the owner chooses otherwise.

## Acceptance

Move a running terminal between nested and global placement without changing its process; resize it while files and siblings remain usable. Preserve unsaved editor bytes and selections. Move a real extension view without restarting its extension host or cloning HTML. Cancel drag with no ownership change. Cross-project center is rejected; edge retains source authority. Reload/restart preserves ownership/geometry and recoverable state. Actual native composition/input smoke is required; model tests alone do not prove multi-surface hosting.

## Parent verification

Compile-client passed with zero errors (tracker 3688); 69 focused terminal/request/layout/journal/model/checkpoint regressions passed. Native hidden, unswitched-private-desktop run `0c0d55a1-ca82-47ce-8439-a84b5815a521` (tracker 3705) passed 23 assertions: original dirty EditorInput/TextModel/Unicode bytes/selections on promotion and return, adopted auxiliary WebContents sharing renderer PID with positive independent native bounds, same terminal instance/PID 51076 and buffer on move/return, real extension view recreation Cancel/confirm/return with unchanged extension-host PID/token. Native Node replaced the fixture's Electron GUI-subsystem executable; production terminal code was unchanged.

Real DOM dragstart/drop run `4d545714-8ef6-4b63-8d12-ab35d8c42135` (tracker 3708) passed source-owner stamping, native docking IPC and return with unchanged terminal PID 40504. This is actual event-consumer/native-host execution, not physical pointer/OS hit-testing, IME or final on-screen compositor proof. All observed fixture windows remained hidden and unfocused. New run logs confirm run-owned shared storage in addition to private profile/extensions. Earlier default shared-storage access is disclosed in the parent evidence ledger.

Five-project 3440×1440 interaction comparison, including Global project rail + local sidebars, is linked in the parent's Look pages section. Its mockup feedback is separate from native acceptance.
