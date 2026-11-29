# Phase 01 — Embedded workbench foundation

## Context and outcome

Current desktop startup creates one `WorkspaceService` and one `RemoteAgentService` per workbench renderer. Editor groups and auxiliary windows reuse those services and cannot represent independent SSH projects. This phase proves two independent local projects inside one native host before adding the full layout UI.

**Done when:** two local projects render simultaneously, edit different files, run terminals in their own working directories, and keep editor/storage/native-IPC state isolated. The active-expanded/inactive-composition model receives a minimal input/focus proof.

## Files

### Add
- `vscode/src/vs/platform/multiplexer/common/multiplexer.ts` — project descriptor, runtime state, window/view identity, versioned IPC DTOs.
- `vscode/src/vs/platform/multiplexer/electron-main/projectWorkbenchView.ts` — one `WebContentsView`, configuration object URL, lifecycle and native identity.
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerWindow.ts` — host view ownership, stacking, bounds and disposal.
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts` — creation and sender-to-project registry.
- `vscode/src/vs/code/electron-browser/multiplexer/multiplexer.html` and `multiplexer.ts` — minimal shell renderer and two tile anchors.
- `vscode/src/vs/base/parts/sandbox/electron-browser/preload-multiplexer.ts` — minimal context-bridge API for the shell only.
- `vscode/src/vs/platform/multiplexer/test/electron-main/projectWorkbenchView.test.ts` — identity/configuration/lifecycle tests.

### Modify
- `vscode/src/vs/code/electron-main/main.ts` and `app.ts` — service registration, view security/navigation handling and IPC server registration.
- `vscode/src/vs/platform/windows/electron-main/windowsMainService.ts` — extract reusable project window-configuration creation; sender lookup must not collapse projects into the host.
- `vscode/src/vs/platform/windows/electron-main/windowImpl.ts` — expose the reusable workbench URL/configuration seam without requiring project views to be top-level `BrowserWindow`s.
- `vscode/src/vs/platform/native/electron-main/nativeHostMainService.ts` and other sender-resolved native channels discovered by references — resolve the project context or explicitly delegate host-only operations.
- `vscode/build/tsconfig.electron-browser.json` and `build/next/standalone.ts` — build the shell preload.
- `vscode/src/vs/workbench/electron-browser/desktop.main.ts` — consume only the current view’s configuration.

## Implementation

1. Define `ProjectDescriptor { id, label, workspace, remoteAuthority? }`, `ProjectRuntimeState`, and internal command/result envelopes with schema version and project ID. Do not expose raw `ipcRenderer` to the shell.
2. Extract the existing native configuration construction/profile selection from `WindowsMainService` so each project receives an independent `INativeWindowConfiguration`. Reuse `IIPCObjectUrl` and `preload.ts`; do not duplicate environment/profile policy.
3. Create each sandboxed `WebContentsView` with the standard workbench HTML. Use the existing `WebContentsView` bounds/stacking APIs demonstrated by `platform/browserView`, but keep integrated-browser session/history/permission policy out of project workbenches.
4. Register project `webContents.id` and sender references before loading. Audit `IWindowsMainService.getWindowByWebContents`, native host channels, lifecycle callers and window-ID consumers. Host-level focus/fullscreen/display operations delegate explicitly; workspace/remote/native-resource operations resolve the project.
5. Preserve `app.ts` navigation denial and permission rules. A project view must not gain Node integration, an unrestricted shell API, or permission to navigate to arbitrary URLs.
6. Render the active project expanded behind the inactive compact view. Prove that only the intended tile receives pointer input and that sidebar/top-menu pixels can belong to the active workbench without intercepting inactive tiles.
7. Dispose sender mappings and configuration URLs on crash/close. A failed view must not prevent the other project from working.

## Checks

- Focused unit tests: two configurations retain different workspace IDs/remote authorities; sender resolution is exact; unknown/destroyed senders fail closed; disposal is idempotent.
- `npm run compile` from `vscode/`.
- Desktop smoke: open two temporary local projects, edit distinct files, verify separate terminals/CWDs, reload the host, and confirm no cross-project editor or storage leakage.
- Exercise clicks, text input, active sidebar and top menu in both stacking positions; inspect console logs for sender/navigation errors.

## Stop conditions

Stop and return to design review if a `WebContentsView` cannot receive independent native configuration/IPC or if active-view composition cannot provide reliable input routing. Do not substitute a shared-renderer global-service architecture.
