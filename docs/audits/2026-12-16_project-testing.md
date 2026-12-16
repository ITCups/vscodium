# Audit: Project Testing — Working Area Overlays, Context Menus, Sidebar Z-Order & Terminal Resize Stability (`standard`)

- **Date:** 2026-12-16
- **Scope:** UI & interaction verification and in-scope bug remediation for VSCodium Project Multiplexer / Working Area covering: (1) `F1` / Command Palette, `Ctrl+P` / Quick Open, and Quick Input prompts positioning and sizing across active and inactive tiles; (2) Project Panel terminal tab context menu dismissal (Escape, click outside, action execution, Rename prompt) and `ContextView.hide()` resilience; (3) Shared sidebar and menubar dropdown z-order occlusion by sibling project-panel `WebContentsView`s; and (4) Project Panel terminal formatting / resize thrash across repeated tile switches.
- **Commit:** `4c5a995` + local fixes (`master`)
- **Domains:** testing, reliability
- **Status:** resolved
- **Assessment:** completed
- **Assessment-scope:** scoped
- **Started:** 2026-12-16T03:27:00Z
- **Completed:** 2026-12-16T06:55:00Z
- **Verification:** exercised
- **Verification-limits:** Exercised isolated private-desktop Electron runs (`before-fix-1` reproducing all 4 defects and `after-fix-9` passing 7/7 live probes including `F1`/`Ctrl+P` on active & inactive tiles, terminal tab context menu Escape/click-outside/Clear/Rename, sidebar menu overlay z-order, and 3× tile-switch resize stability), 28-case pairwise IPOG matrix (`100%` 2-way coverage), `25/25` Node common multiplexer tests, `multiplexerOverlay.test.js` (`0` failures in Electron), and `15/15` `scripts/test_publish_hub_release.py` tests. Not exercised: (1) full Windows desktop installer/ZIP repackaging into `VSCode-win32-x64` (only `vscode/out` was transpiled with `gulp transpile-client-esbuild` and `patches/90-project-multiplexer.patch` was refreshed); (2) physical OS-desktop compositor hit-testing, multi-monitor DPI scaling, and live interactive ConPTY TUI rendering inside the installed `VSCodium - Insiders.exe` binary.

## Checkpoint Progress

| Domain / Surface | Status | Updated (UTC) | Notes |
|---|---|---|---|
| Discovery & pairwise matrix (`28` cases, `67/67` pairs) | done | 2026-12-16T04:45:00Z | Profiled `vscodium`, generated 2-way IPOG matrix covering trigger surfaces × actions × dismissal transitions |
| Before-fix isolated Electron reproduction (`before-fix-1`) | done | 2026-12-16T05:02:00Z | Reproduced all 4 defects live with exact DOM rects, console `TypeError: action.dispose is not a function`, view z-order, and `476 -> 541 -> 606 -> 541` resize thrash |
| In-scope fixes & iterative live verification (`after-fix-1`..`9`) | done | 2026-12-16T06:51:00Z | Fixed all 4 defects plus `.context-view-block` unfocused click-outside dismissal and `Error: Cant modify splitview` reentrancy; `after-fix-9` passed 7/7 live probes |
| Unit regression tests & patch sync | done | 2026-12-16T06:54:00Z | `25/25` Node common tests, `multiplexerOverlay.test.js` (`0` failures in Electron), `15/15` Python publisher tests; refreshed `patches/90-project-multiplexer.patch` |

## Executive Summary

Executed a `standard`-depth isolated desktop UI testing and remediation session against VSCodium Working Area (`vscode/out` launched on a private Win32 desktop inside a kill-on-close Job Object). All four user-reported defects — plus two additional root-cause defects uncovered during iterative live verification — were reproduced, diagnosed, fixed, and verified with zero unexpected console errors.

## Findings Summary

| ID | Domain | Severity | Confidence | Urgency | Status | Summary | Promoted-to |
|---|---|---|---|---|---|---|---|
| F-001 | reliability | high | confirmed | high | resolved | `Layout.activeContainer` returned `Parts.EDITOR_PART` and `{ top: 0, quickPickTop: 0 }` in Working Area tiles, mis-sizing (`295px`) and mispositioning (`left: 90px`, `-561px` off-center / off-screen left) `F1` / `Ctrl+P` / Quick Input overlays | `patches/90-project-multiplexer.patch` |
| F-002 | reliability | high | confirmed | high | resolved | `TerminalUtilityEditor.showTabContextMenu` called `action.dispose()` on `Separator` instances, throwing `TypeError: action.dispose is not a function` inside `ContextView.hide()` after `this.delegate = null` and permanently freezing the menu and `.context-view-block`; `.context-view-block` also needed direct `hideContextView(true)` on `mousedown` | `patches/90-project-multiplexer.patch` |
| F-003 | reliability | high | confirmed | high | resolved | Context menus and menubar dropdowns opened from the active tile's shared sidebar/titlebar were physically occluded by sibling inactive tile `WebContentsView`s stacked above `active.view` | `patches/90-project-multiplexer.patch` |
| F-004 | reliability | high | confirmed | high | resolved | Switching focus between tiles triggered `workbenchGrid.layout()` thrash and `Error: Cant modify splitview` during sidebar/auxiliary-bar width sync, oscillating `.part.editor` and embedded ConPTY terminal widths (`476 -> 606 -> 541`) on every click | `patches/90-project-multiplexer.patch` |

## Test Matrix & Verdicts

| Check | Surface / Action | Verdict | Observed Evidence |
|---|---|---|---|
| `probe1_f1_active_tile` | `F1` Command Palette on active tile | pass | `left: 500px`, `top: 6px`, `width: 600px`, `centerOffsetPx: 1`, `visibleViewsDuring: 1`, restored to `2` on Escape |
| `probe1_f1_inactive_tile` | `F1` Command Palette on inactive compact tile | pass | `left: 500px`, `top: 6px`, `width: 600px`, `centerOffsetPx: 1`, `visibleViewsDuring: 1`, restored to `2` on Escape |
| `probe1_ctrl_p_active_tile` | `Ctrl+P` Quick Open on active tile | pass | `left: 500px`, `top: 6px`, `width: 600px`, `centerOffsetPx: 1`, dismissed cleanly on Escape |
| `probe1_ctrl_p_inactive_tile` | `Ctrl+P` Quick Open on inactive compact tile | pass | `left: 500px`, `top: 6px`, `width: 600px`, `centerOffsetPx: 1`, dismissed cleanly on Escape |
| `probe2_terminal_tab_context_menu` | Project Panel terminal tab right-click (Escape, click-outside, Clear, Rename) | pass | All 4 paths dismiss `.context-view` & `.context-view-block`, Rename QuickInput centered (`centerOffsetPx: 1`), `0` console errors |
| `probe3_sidebar_menu_overlay` | Shared sidebar context menu extending into sibling tile space | pass | `menuRect: { left: 338, right: 670 }`, `activeVisibleOnly: true` during menu, restored to `2` tiles on Escape |
| `probe4_terminal_resize_stability` | `.part.editor` width across 3× tile-switch round-trips (6 switches) | pass | `baselineWidth: 476`, `uniqueWidths: [476]`, `0` SplitView errors |
| `multiplexerOverlay.test.js` | Electron-main overlay & sidebar/auxbar sync regression tests | pass | `0` failures in Electron Mocha |
| `multiplexer*` common Mocha tests | Layout, CLI, launch boundary, backup recovery, reflow | pass | `25/25` passing |
| `scripts/test_publish_hub_release.py` | Release publisher unit suite | pass | `15/15` passing |

## Findings

### F-001 — Quick Input (`F1`, `Ctrl+P`, prompts) mispositioned and mis-sized in Working Area tiles
- **Domain:** reliability
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved
- **Location:** `vscode/src/vs/workbench/browser/layout.ts`; `vscode/src/vs/platform/quickinput/browser/quickInputController.ts`
- **Promoted-to:** `patches/90-project-multiplexer.patch`
- **Evidence:** In `before-fix-1` on a `1600×900` window, `F1` on both active and inactive tiles rendered `.quick-input-widget` in `.monaco-workbench` with `styleLeft: "90px"`, `styleTop: "0px"`, `styleWidth: "295.12px"` (`centerOffsetPx: -561`). Root cause: `layout.ts` overrode `activeContainer` to `Parts.EDITOR_PART` (tile width `476px`) and `activeContainerOffset` to `{ top: 0, quickPickTop: 0 }`, and `quickInputController.ts` did not clamp `style.left` to `[0, width - widgetWidth]`. Fixed and verified in `after-fix-9`: `F1`, `Ctrl+P`, and Terminal Rename QuickInput render at `left: 500px`, `top: 6px`, `width: 600px` (`centerOffsetPx: 1`).
- **Impact:** Triggering `F1`, `Ctrl+P`, or any Quick Pick/Input in Working Area opened the widget off-center or partially off-screen left and overlapping the title bar.
- **Recommendation:** Resolved in `vscode/` and synced to `patches/90-project-multiplexer.patch`.

### F-002 — Project Panel terminal tab context menu permanently frozen on dismissal
- **Domain:** reliability
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved
- **Location:** `vscode/src/vs/workbench/contrib/projectArea/browser/terminalUtilityEditor.ts:123`; `vscode/src/vs/base/browser/ui/contextview/contextview.ts:422`; `vscode/src/vs/platform/contextview/browser/contextMenuHandler.ts:80`
- **Promoted-to:** `patches/90-project-multiplexer.patch`
- **Evidence:** In `before-fix-1`, right-clicking `.project-area-terminal-tab` and pressing `Escape` or clicking `"Clear"` threw `TypeError: action.dispose is not a function` in `terminalUtilityEditor.ts:123` (`new Separator()` has no `.dispose()`). Because `ContextView.hide()` cleared `this.delegate = null` before invoking `delegate.onHide?.(data)`, `DOM.hide(this.view)` and `this.block.remove()` never ran, leaving the menu and `.context-view-block` stuck permanently. Live re-test `after-fix-2` also revealed `.context-view-block` only called `e.stopPropagation()` on `mousedown`, failing to dismiss when the menu lacked OS focus. Fixed all three and verified in `after-fix-9`: Escape, click-outside, Clear, and Rename all dismiss cleanly with `0` console errors.
- **Impact:** Right-clicking a terminal tab in any Project Panel permanently wedged the context menu and input-blocking backdrop until the window was reloaded.
- **Recommendation:** Resolved in `vscode/` and synced to `patches/90-project-multiplexer.patch`.

### F-003 — Shared sidebar and menubar menus drawn beneath project panels
- **Domain:** reliability
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved
- **Location:** `vscode/src/vs/workbench/electron-browser/multiplexer/tileWorkbenchLayout.ts`
- **Promoted-to:** `patches/90-project-multiplexer.patch`
- **Evidence:** In `before-fix-1`, `active.view` occupied `contentView.children[0]` while sibling inactive tile `WebContentsView`s occupied `children[1..N]` (`x: 348..824`), physically covering any DOM menu extending past the shared sidebar (`right: 348`) or titlebar (`y >= 35`). Extended `TileWorkbenchLayout` to observe `IContextMenuService` and `.menubar-menu-button.open` and activate `vscode:multiplexerOverlay` when a menu overlaps sibling tile bounds / shared chrome. Verified in `after-fix-9`: sidebar context menu (`left: 338, right: 670`) brings `active.view` exclusively to top (`activeVisibleOnly: true`) and restores both tiles on Escape.
- **Impact:** Clicking kebab (`...`) menus or context menus in the shared sidebar (e.g., Git/Source Control) or top menubar opened menus hidden beneath adjacent project panels.
- **Recommendation:** Resolved in `vscode/` and synced to `patches/90-project-multiplexer.patch`.

### F-004 — Project Panel terminal resize thrash on tile focus switch
- **Domain:** reliability
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved
- **Location:** `vscode/src/vs/workbench/browser/layout.ts`; `vscode/src/vs/platform/multiplexer/electron-main/multiplexerWindow.ts`; `vscode/src/vs/workbench/electron-browser/multiplexer/tileWorkbenchLayout.ts`; `vscode/src/vs/workbench/contrib/projectArea/browser/terminalUtilityEditor.ts`
- **Promoted-to:** `patches/90-project-multiplexer.patch`
- **Evidence:** In `before-fix-1` and `after-fix-2`, switching between two tiles oscillated `.part.editor` (and embedded ConPTY terminals) across `476 -> 541 -> 606 -> 541` px and threw `Error: Cant modify splitview` when syncing sidebar widths inside `onDidLayoutMainContainer`. Wrapped `editorPartView.layout`, skipped `workbenchGrid.layout()` while compact, pinned `width`/`height` in `setEditorTileBounds()`, synced `auxiliaryBarWidth` alongside `sideBarWidth` via `queueMicrotask` + `pendingChromeSync`, sent inactive presentation before shrinking view bounds, and called `pane.setVisible(this.visible)` before `pane.layout()`. Verified in `after-fix-9`: `uniqueWidths: [476]` across 3 full tile-switch round-trips with `0` SplitView errors, plus `multiplexerOverlay.test.js` passes in Electron.
- **Impact:** Switching between project tiles rapidly resized embedded ConPTY terminals back and forth across conflicting column counts, corrupting interactive TUI/ANSI formatting.
- **Recommendation:** Resolved in `vscode/` and synced to `patches/90-project-multiplexer.patch`.

## Testability Gaps (for project-autonomy)

| Surface / Area | Obstacle | Smallest Prep Needed |
|---|---|---|
| Installed `VSCode-win32-x64` package | `gulp transpile-client-esbuild` updates `vscode/out` only; packaging `VSCode-win32-x64` requires a full Windows desktop build/swap | Run VSCodium Windows build/repackage script and smoke-test `VSCode-win32-x64/VSCodium - Insiders.exe` |
| Live ConPTY TUI glyph rendering | Private-desktop harness verifies `.part.editor` dimension stability and DOM rects, not physical GPU glyph rasterization | Manual spot-check in installed `VSCodium - Insiders.exe` with an interactive CLI (`antigravity-cli` / `omp`) across tile switches |
