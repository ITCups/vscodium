# Phase 01 — Embedded workbench foundation

## Context and outcome

Current desktop startup creates one `WorkspaceService` and one `RemoteAgentService` per workbench renderer. Editor groups and auxiliary windows reuse those services. The multiplexer will instead give every global tile a separate renderer and explicit runtime target. Multiple tiles may target the same project without sharing renderer globals.

This phase proves one local project tile plus a regular file tile inside one native host before adding the full grid.

**Done when:** both tiles render simultaneously; the regular file tile selects its runtime target on open; file edits, terminals, storage and native IPC resolve to the intended target; the active-expanded/inactive-composition model receives a minimal input/focus proof.

## Files

### Add
- `vscode/src/vs/platform/multiplexer/common/multiplexer.ts` — tile kind/content/runtime target, runtime state, view identity and versioned IPC DTOs.
- `vscode/src/vs/platform/multiplexer/electron-main/tileWorkbenchView.ts` — one tile’s `WebContentsView`, configuration object URL, lifecycle and native identity.
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerWindow.ts` — host view ownership, stacking, bounds and disposal.
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts` — creation and sender-to-tile/runtime registry.
- `vscode/src/vs/code/electron-browser/multiplexer/multiplexer.html` and `multiplexer.ts` — minimal shell renderer and tile anchors.
- `vscode/src/vs/base/parts/sandbox/electron-browser/preload-multiplexer.ts` — minimal context-bridge API for the shell only.
- `vscode/src/vs/platform/multiplexer/test/electron-main/tileWorkbenchView.test.ts` — identity/configuration/lifecycle tests.

### Modify
- `vscode/src/vs/code/electron-main/main.ts` and `app.ts` — service registration, view security/navigation handling and IPC server registration.
- `vscode/src/vs/platform/windows/electron-main/windowsMainService.ts` — extract reusable runtime window-configuration creation; sender lookup must not collapse tiles into the host.
- `vscode/src/vs/platform/windows/electron-main/windowImpl.ts` — expose the reusable workbench URL/configuration seam without requiring tile views to be top-level `BrowserWindow`s.
- `vscode/src/vs/platform/native/electron-main/nativeHostMainService.ts` and other sender-resolved native channels discovered by references — resolve the tile/runtime context or explicitly delegate host-only operations.
- `vscode/build/tsconfig.electron-browser.json` and `build/next/standalone.ts` — build the shell preload.
- `vscode/src/vs/workbench/electron-browser/desktop.main.ts` — consume only the current tile view’s configuration.

## Implementation

1. Define `TileDescriptor { id, kind, content, runtimeTarget }` and `RuntimeTarget { id, label, workspace, remoteAuthority? }`. Add runtime state and command/result envelopes with schema version, tile ID and runtime ID. Do not expose raw `ipcRenderer` to the shell.
2. Extract existing native configuration construction/profile selection from `WindowsMainService` so each tile receives an independent `INativeWindowConfiguration` for its runtime target. Reuse `IIPCObjectUrl` and `preload.ts`; do not duplicate environment/profile policy.
3. Create each sandboxed `WebContentsView` with standard workbench HTML. Use bounds/stacking APIs demonstrated by `platform/browserView`, but keep integrated-browser session/history/permission policy out of workbench tiles.
4. Register tile `webContents.id`, runtime ID and sender references before loading. Audit `IWindowsMainService.getWindowByWebContents`, native host channels, lifecycle callers and window-ID consumers. Host focus/fullscreen/display operations delegate explicitly; workspace/remote/native-resource operations resolve the tile runtime.
5. Preserve `app.ts` navigation denial and permission rules. A tile must not gain Node integration, an unrestricted shell API or arbitrary navigation.
6. Render the focused runtime-backed tile expanded behind the other compact tile. Prove intended-only pointer input and active sidebar/top-menu rendering without intercepting the inactive tile. Do not use transparent multi-region views or mouse-event replay.
7. A regular file tile opens with a chosen existing/new runtime target. Focusing it updates the active runtime used by shell chrome. Shell-only focus leaves the previous runtime selected.
8. Dispose sender mappings and configuration URLs on crash/close. One failed tile must not prevent another tile from working.

## Checks

- Focused unit tests: two tiles retain their runtime/workspace IDs; two tiles may reference one runtime target without sharing view identity; sender resolution is exact; unknown/destroyed senders fail closed; disposal is idempotent.
- `npm run compile` from `vscode/`.
- Desktop smoke: open a temporary local project and a regular file tile, edit distinct files, verify terminal/CWD targeting, reload the host and confirm no cross-tile editor or storage leakage.
- Exercise clicks, text input, active sidebar and top menu in both stacking positions; inspect console logs for sender/navigation errors.

## Stop conditions

Stop and return to design review if a `WebContentsView` cannot receive independent native configuration/IPC or if active-view composition cannot provide reliable input routing. Do not substitute shared-renderer globals, transparent multi-region views or input-event replay.
