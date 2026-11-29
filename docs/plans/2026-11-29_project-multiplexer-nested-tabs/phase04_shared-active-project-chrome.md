# Phase 04 — Shared active-project chrome

## Context and outcome

The owner selected one shared active-project sidebar/top menu with support for every built-in and extension view, including webviews. Rather than reproducing those views through a generic DOM/IPC protocol, the active workbench supplies its real native chrome. Inactive workbenches are compact tile overlays.

**Done when:** activating any project moves the shared sidebar/top menu to that project; arbitrary built-in/extension sidebar views and sandboxed webviews retain their normal behavior; inactive tile overlays remain independently interactive and do not intercept shared chrome.

## Files

### Add
- `vscode/src/vs/workbench/services/multiplexer/common/multiplexerView.ts` — renderer mode and tile/chrome bounds contracts.
- `vscode/src/vs/workbench/services/multiplexer/browser/multiplexerViewService.ts` — active/compact transitions and layout coordination.
- `vscode/src/vs/workbench/browser/multiplexer/multiplexerWorkbenchLayout.ts` — native active-view geometry and compact-part rules.
- `vscode/src/vs/workbench/test/browser/multiplexer/multiplexerWorkbenchLayout.test.ts`.

### Modify
- `vscode/src/vs/workbench/browser/layout.ts` — explicit multiplexer presentation state; do not overload Zen Mode or auxiliary-window state.
- `vscode/src/vs/workbench/browser/workbench.ts` — register the project-local service only for embedded project windows.
- `vscode/src/vs/workbench/browser/parts/sidebar/sidebarPart.ts`, `parts/titlebar/titlebarPart.ts`, and `parts/editor/editorPart.ts` — consume the explicit geometry/mode seam without changing normal windows.
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerWindow.ts` — active-expanded bounds and z-order updates.
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts` — activation, focus and shell command routing.
- `vscode/src/vs/code/electron-main/app.ts` — preserve normal webview/navigation/permission boundaries for project views.

## Implementation

1. Add explicit `active-expanded` and `inactive-compact` modes to each embedded workbench. Keep this separate from persisted user part visibility so leaving compact mode restores the project’s previous state.
2. In active-expanded mode, the native view covers the host. Its title/menu and Activity Bar/Sidebar occupy shell chrome regions; its editor content uses the active tile rectangle. Hide unrelated parts only through the multiplexer presentation model.
3. In inactive-compact mode, bound the view to its tile and show the project’s compact editor/terminal content. Local Sidebar is an explicit per-tile toggle and does not become the shared sidebar until the project activates.
4. On activation, update both renderer geometries before the final z-order/focus commit. Avoid one-frame input routing to the previous project and preserve each project’s scroll/editor/webview state.
5. Route shell menu commands to the active project; shell layout/project commands stay in the multiplexer. Enablement and labels come from the same active project shown in the UI.
6. Keep all extension views and webviews in their owning workbench process and existing sandbox/CSP/message path. No serialized HTML, unrestricted message bridge, or cross-project webview reuse.
7. Handle crashes/reloads by retaining the saved tile and showing its runtime state without moving activation to another project silently.

## Checks

- Layout unit tests: active/inactive rectangles, sidebars on left/right where supported, compact visibility restoration, resize during activation, and stale asynchronous activation ordering.
- Actual desktop smoke with five projects: activate by mouse and keyboard; use Explorer, Search, SCM, Run/Debug, Testing, an extension-contributed tree view, and an extension webview in the shared sidebar.
- Verify webview CSP/messages/focus remain scoped to the active project and stop affecting it after switching away.
- Test top-menu editing/run/terminal commands against the active project only; test inactive local-sidebar toggles and every tile’s pointer input.
- Inspect for flicker, overlapping hit targets, inaccessible focus and leaked hidden runtimes. Normal non-multiplexer windows must render unchanged.
