# Phase 06 — Lifecycle and cross-project files

## Context and outcome

Independent projects need independent close vetoes. Closing the shell must not bypass a dirty project. Cross-project file operations are explicit Copy/Move actions, never an implicit side effect of dragging file tabs between machines.

**Done when:** tile/shell close honors every project’s dirty veto and names the blocker; Copy/Move works between local and SSH projects with destination and overwrite confirmation; failed/partial Move never deletes the source.

## Files

### Add
- `vscode/src/vs/platform/multiplexer/common/projectFileTransfer.ts` — transfer IDs, source/destination descriptors, progress and result DTOs.
- `vscode/src/vs/platform/multiplexer/electron-main/projectLifecycleCoordinator.ts` — per-project unload and aggregate veto coordination.
- `vscode/src/vs/platform/multiplexer/electron-main/projectFileTransferService.ts` — confirmed relay streaming, cancellation and source finalization.
- `vscode/src/vs/workbench/contrib/multiplexer/browser/projectFileTransferActions.ts` — source/destination/overwrite UI.
- `vscode/src/vs/workbench/services/multiplexer/browser/projectFileOperationChannel.ts` — bounded streamed reads/writes through each project’s own `IFileService`.
- `vscode/src/vs/platform/multiplexer/test/electron-main/projectLifecycleCoordinator.test.ts` and `projectFileTransferService.test.ts`.

### Modify
- `vscode/src/vs/platform/multiplexer/electron-main/tileWorkbenchView.ts` — project unload adapter and renderer file-operation channel.
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerWindow.ts` — host close interception without bypassing renderer hot exit.
- `vscode/src/vs/platform/lifecycle/electron-main/lifecycleMainService.ts` — reuse the existing unload/veto protocol for project adapters; do not register fake top-level BrowserWindows.
- `vscode/src/vs/workbench/contrib/projectArea/browser/projectAreaEditor.ts` — expose Copy/Move to Project actions; no cross-project tab-drop handler.

## Implementation

1. Closing a tile invokes that tile renderer’s normal unload/dirty protocol. Closing the multiplexer asks every ready tile, collects/identifies the first veto by tile and runtime label, and keeps the shell plus all tiles open. Never destroy all views before the checks complete.
2. Handle disconnected/crashed tiles explicitly. A tile with unknown dirty state blocks force-free close and offers a deliberate recovery path; do not mark it clean merely because the renderer is unavailable.
3. Copy/Move starts with source file/directory, destination project and destination URI pickers. Show overwrite confirmation with both project labels. Dirty source files require Save or Cancel before transfer so disk content and editor content cannot diverge silently.
4. Stream bytes between the source and destination projects through a bounded main-process relay using their own file providers. Apply cancellation/backpressure and clean partial destination data on failure where safely possible; never buffer an entire directory in memory.
5. Copy completes after destination close/write verification. Move deletes the source only after the complete destination operation succeeds. Overwrite and directory merge behavior must be explicit; no silent recursive deletion.
6. Report progress by source/destination tile ID, runtime ID and transfer ID. Cancelled/failed transfers leave the source intact and provide a concrete destination cleanup/error result.
7. Refresh/reveal the destination through its workbench after success. Preserve the source editor when Move vetoes or fails.

## Checks

- Unit tests: clean close, dirty tile veto, named shell-close blocker, cancel after one project confirms, crashed/unknown dirty state and idempotent disposal.
- Transfer tests: file and directory copy, overwrite reject/confirm, source dirty veto, stream cancellation, mid-read/mid-write failure, destination verification failure and Move source preservation.
- Desktop smoke: Copy and Move between local→SSH and SSH→local fixtures; verify bytes, directory structure and source deletion only on successful Move.
- Close the shell with dirty files in two projects, cancel at each blocker and confirm every project/view remains usable. Verify normal single-project close behavior is unchanged.
