# Phase 06 — Lifecycle and cross-project files

## Context and outcome

Independent projects need independent close vetoes. Closing the shell must not bypass a dirty project. Cross-project file operations are explicit Copy/Move actions, never an implicit side effect of dragging file tabs between machines.

**Done when:** tile/shell close honors every project’s dirty veto and names the blocker; Copy/Move works between local and SSH projects with destination and overwrite confirmation; uncertain source data is retained under explicitly reported recovery paths.

## Implemented files

- `vscode/src/vs/platform/multiplexer/common/crossRuntimeFiles.ts` — bounded transfer and recovery DTOs.
- `vscode/src/vs/platform/multiplexer/electron-main/{crossRuntimeFileTransfer,crossRuntimeFileJournal}.ts` — acknowledged streaming, verification and fsynced receipts.
- `vscode/src/vs/workbench/electron-browser/multiplexer/{crossRuntimeFileClient,tileBackupActions,multiplexer.contribution}.ts` — real provider operations, explicit pickers/confirmation and recoveries.
- `vscode/src/vs/platform/lifecycle/electron-main/{runtimeUnload,lifecycleMainService}.ts` and `platform/multiplexer/electron-main/{multiplexerMainService,multiplexerWindow,tileWorkbenchView}.ts` — transactional preflight/admission leases and actual runtime unload.
- `vscode/src/vs/platform/backup/` and `platform/userDataProfile/` — independent tile backup/profile ownership, legacy unknown authority and explicit replacement.
- `vscode/src/vs/base/parts/ipc/{common/ipc,electron-main/ipc.electron}.ts` — disconnect destroyed/crashed native contents before or after handshake.
- Focused transfer/journal/unload/recovery/profile/backup/IPC suites and actual local↔SSH/recovery UI fixtures provide the evidence indexed in the plan README and investigation ledger.

## Implementation

1. Closing a tile invokes that tile renderer’s normal unload/dirty protocol. Closing the multiplexer asks every ready tile, collects/identifies the first veto by tile and runtime label, and keeps the shell plus all tiles open. Never destroy all views before the checks complete.
2. Handle disconnected/crashed tiles explicitly. A tile with unknown dirty state blocks force-free close and offers a deliberate recovery path; do not mark it clean merely because the renderer is unavailable.
3. Copy/Move starts with source file/directory, destination project and destination URI pickers. Show overwrite confirmation with both project labels. Dirty source files require Save or Cancel before transfer so disk content and editor content cannot diverge silently.
4. Stream bytes between the source and destination projects through a bounded main-process relay using their own file providers. Apply cancellation/backpressure and clean partial destination data on failure where safely possible; never buffer an entire directory in memory.
5. Copy completes after destination close/write verification. Owner approved recoverable Move during implementation: after verified destination commit, relocate the source to a unique recovery path; retain it whenever deletion safety cannot be established. Existing providers lack atomic version-checked deletion, so recovery copies may remain even after a successful Move. Never silently delete uncertain data or attempt a clobbering rollback.
6. Destination confirmation explicitly authorizes replacement of the selected path even if it changes during transfer. Directory replacement is whole-destination, not merge; retain prior destination data in a reported recovery path. Report progress, truthful outcome and every recovery path; persist a receipt before mutation boundaries. File bytes remain bounded; traversal metadata is bounded by a single directory listing plus depth.
7. Refresh/reveal the destination through its workbench after success. Preserve the source editor when Move vetoes or fails.

## Checks

- Unit tests: clean close, dirty tile veto, named shell-close blocker, cancel after one project confirms, crashed/unknown dirty state and idempotent disposal.
- Transfer tests: file and directory copy, overwrite reject/confirm, source dirty veto, stream cancellation, mid-read/mid-write failure, destination verification failure and Move source preservation.
- Desktop smoke: Copy and recoverable Move between local→SSH and SSH→local fixtures; verify bytes, directory structure, absence of premature source removal, and retained/reported recovery data.
- Close the shell with dirty files in two projects, cancel at each blocker and confirm every project/view remains usable. Verify normal single-project close behavior is unchanged.
