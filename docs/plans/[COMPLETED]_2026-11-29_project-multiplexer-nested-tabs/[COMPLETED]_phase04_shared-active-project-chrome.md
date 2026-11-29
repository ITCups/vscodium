# Phase 04 — Shared active-runtime chrome

## Context and outcome

The owner selected one shared active-project sidebar/top menu with every built-in and extension view, including webviews. The universal layout amendment makes regular tiles globally independent: focusing any runtime-backed tile selects its runtime for shared chrome. The active tile’s real workbench supplies the chrome; inactive workbenches remain compact tile overlays.

**Done when:** focusing a project, file, extension, terminal or utility tile moves the shared sidebar/top menu to its runtime; arbitrary built-in/extension sidebar views and sandboxed webviews retain normal behavior; shell-only tiles retain the previous runtime; inactive tiles remain independently interactive.

## Implemented files

- `vscode/src/vs/workbench/services/layout/browser/layoutService.ts` — explicit tile-layout capability; ordinary workbench consumers do not receive a no-op multiplexer service.
- `vscode/src/vs/workbench/browser/layout.ts` — tile-local editor/view geometry and compact presentation.
- `vscode/src/vs/workbench/electron-browser/multiplexer/{tileWorkbenchLayout,multiplexerClient,multiplexer.contribution}.ts` — active/compact geometry, native IPC and actual controls.
- `vscode/src/vs/platform/multiplexer/electron-main/{multiplexerWindow,multiplexerMainService,tileWorkbenchView}.ts` — native expanded/compact stacking, focus/sender identity and independent runtime state.
- `vscode/src/vs/code/electron-main/app.ts` and native window/browser-view adapters — preserve sandbox/navigation/permission and exact sender boundaries.
- Actual extension-view/webview and targeted-input fixtures live under `_review/multiplexer-native-proof/`; verified behavior, geometry and compositor limits are recorded in the README/ledger. No copied extension HTML or unrestricted bridge was added.

## Implementation

1. Add explicit `active-expanded` and `inactive-compact` modes to each embedded tile workbench. Keep this separate from persisted user part visibility so leaving compact mode restores that tile’s previous state.
2. In active-expanded mode, the native view covers the host. Its title/menu and Activity Bar/Sidebar occupy shell chrome regions; its content uses the active tile rectangle. Hide unrelated parts only through the multiplexer presentation model.
3. In inactive-compact mode, bound the view to its tile and show its compact content. Local Sidebar is an explicit per-tile toggle and does not become shared until that tile activates.
4. On tile focus, resolve its runtime target and update both renderer geometries before the final z-order/focus commit. Shell-only tiles do not change the active runtime. Prevent stale asynchronous activation from routing one frame of input to the previous tile.
5. Route shell menu commands to the tile owning the active runtime selection; shell layout/tile commands stay in the multiplexer. Enablement and labels come from the same tile/runtime shown in the UI.
6. Keep extension views and webviews in their owning tile workbench process and existing sandbox/CSP/message path. No serialized HTML, unrestricted message bridge, cross-runtime webview reuse or transparent renderer overlays.
7. Handle crashes/reloads by retaining the saved tile and showing its runtime state without silently moving activation to another tile.
8. Preserve independent tile state when several tiles target one workspace/authority; filesystem updates may be shared externally, but renderer services, dirty buffers and webview state are not presented as shared singletons.

## Checks

- Layout unit tests: active/inactive rectangles for every tile kind; runtime selection from regular tiles; shell-only focus; compact visibility restoration; resize/span during activation; stale activation ordering.
- Actual desktop smoke with project, file, extension-view, terminal and utility tiles across local/SSH targets. Activate by mouse and keyboard and verify shared Explorer, Search, SCM, Run/Debug, Testing, extension trees and an extension webview.
- Verify webview CSP/messages/focus remain scoped to the active tile and stop affecting it after switching away.
- Test top-menu editing/run/terminal commands against the focused tile’s runtime only; test inactive local-sidebar toggles, spanning tiles and pointer input at every grid position.
- Inspect for flicker, overlapping hit targets, inaccessible focus and leaked hidden runtimes. Normal non-multiplexer windows must render unchanged.
