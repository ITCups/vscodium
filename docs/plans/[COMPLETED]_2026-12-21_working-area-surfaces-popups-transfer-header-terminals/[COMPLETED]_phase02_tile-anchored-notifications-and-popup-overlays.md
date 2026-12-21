# Phase 02 — Tile-Anchored Notifications & Broadened Popup Overlays

## Goal

Ensure notifications (e.g., *Check for VSCodium Update*, *Restart to Update*, extension progress/error toasts), Notification Center, dropdowns, and shared-chrome popups triggered in any tile are **never occluded by sibling tiles**, while keeping sibling tiles freely clickable while non-modal notification toasts are visible.

## Codebase Anchors

- `vscode/src/vs/workbench/electron-browser/multiplexer/tileWorkbenchLayout.ts` — `TileWorkbenchLayout` (`updateOverlay()` ~L62-L71, `contextMenuOverlapsSibling()` ~L72-L98, `layout()` ~L187-L260, `vscode:multiplexerOverlay` IPC).
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerWindow.ts` — `overlayOwners` handling (~L270-L305, L866-L912) and steady-state z-order (`active.view` at bottom, siblings & surfaces on top, ~L1049-L1090).
- `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.css` — Working Area workbench CSS rules (`.multiplexer-overlay`, `.multiplexer-transparent-gap`).
- `vscode/src/vs/workbench/browser/parts/notifications/notificationsToasts.ts` & `vscode/src/vs/workbench/browser/parts/notifications/media/notificationsToasts.css` — `.notifications-toasts` container positioning (`right`, `bottom`, `max-width`).
- `vscode/src/vs/workbench/browser/parts/notifications/notificationsCenter.ts` & `vscode/src/vs/workbench/browser/parts/notifications/notificationsStatus.ts` — Notification Center open/close state and `INotificationService` / layout visibility events.
- `vscode/src/vs/platform/contextview/browser/contextViewService.ts` — `IContextViewService` (`showContextView`, `hideContextView`, `getContextViewElement`).
- Existing tests: `vscode/src/vs/platform/multiplexer/test/electron-main/multiplexerOverlay.test.ts`, `vscode/src/vs/workbench/electron-browser/multiplexer/test/multiplexerContribution.test.ts`.

## Ordered Implementation Steps

1. **Anchor `.notifications-toasts` inside the owning tile's visible bounds:**
   - In `TileWorkbenchLayout.layout()`, compute the CSS offsets from the active tile's viewport (`viewport.width / zoom`, `viewport.height / zoom`) to the tile's own visible rectangle (`bounds.x / zoom`, `bounds.y / zoom`, `bounds.width / zoom`, `bounds.height / zoom`):
     - When `this.presentation.active && hasSiblingTiles()` (full-window `WebContentsView` with sibling views stacked on top):
       - Set CSS custom properties on `mainWindow.document.documentElement` (and toggle a class like `.multiplexer-tile-anchored-toasts`):
         - `--multiplexer-toast-right`: `Math.max(8, viewportWidthCss - (tileRightCss) + 8)px`
         - `--multiplexer-toast-bottom`: `Math.max(28, viewportHeightCss - (tileBottomCss) + 8)px` (preserving status-bar clearance when the tile reaches the bottom edge)
         - `--multiplexer-toast-max-width`: `Math.max(220, Math.min(450, tileWidthCss - 16))px`
     - When `!this.presentation.active` (compact tile whose `WebContentsView` is already bounded to its own rectangle):
       - Keep standard right/bottom anchoring inside the compact viewport, clamping `--multiplexer-toast-max-width` to `Math.max(220, Math.min(450, tileWidthCss - 16))px` so narrow portrait tiles never clip toast action buttons horizontally.
     - When single-tile or non-multiplexer window: clear custom properties and class so stock VS Code toast placement is completely untouched.
   - Add targeted CSS overrides in `multiplexer.css` (scoped under `body.multiplexer-tile-anchored-toasts .monaco-workbench > .notifications-toasts` and `.multiplexer-compact .monaco-workbench > .notifications-toasts`) to apply `right`, `bottom`, and `max-width` (plus wrapping on toast message/action containers so narrow-tile toasts stay readable and clickable).
   - Ensure `notificationsToasts.layout()` (if it computes `maxHeight` or `maxWidth` in JS) respects the tile height/width so long notification stacks do not extend above the tile's top edge behind a top sibling tile.

2. **Broaden `vscode:multiplexerOverlay` for click-outside popups crossing sibling bounds:**
   - **Notification Center:** Observe `.notifications-center` visibility (via `INotificationsCenter` / `MutationObserver` on `.notifications-center.visible` or `NotificationsCenter` event). Because Notification Center is explicitly opened by the user and closes on click-outside/Escape, elevate via `vscode:multiplexerOverlay` whenever it is open in a multi-tile Working Area so it renders at full readable width above all sibling tiles without clipping.
   - **ContextView popups (`IContextViewService`):** Currently `TileWorkbenchLayout` only subscribes to `IContextMenuService.onDidShowContextMenu`. Many workbench popups (Settings dropdowns, select boxes, terminal profile dropdowns, SCM/editor menus, custom anchored widgets) use `IContextViewService` directly without going through `IContextMenuService`.
     - Observe `contextViewService.getContextViewElement()` (or emit/hook show/hide on `ContextViewService`) and reuse the existing `overlapsSibling(rect)` geometry check so any `ContextView` popup whose bounding rect crosses outside `this.presentation.bounds` (or into any sibling tile rect) elevates `vscode:multiplexerOverlay` until it hides.
   - **Shared-chrome hover/menu popups:** Verify that popups anchored to shared left/right sidebar, activity bar, title bar, or status bar (e.g., Accounts/Manage gear menus, Git branch/remote status bar menus, panel overflow menus) pass the overlap check and elevate cleanly above sibling tiles, then release `multiplexerOverlay` immediately on dismiss.

3. **Verify zero regression in steady-state sibling interaction:**
   - Confirm that when only `.notifications-toasts` is visible (e.g., *Checking for updates…*, *Restart to Update*), `multiplexerOverlay` stays `false`, the toast renders visibly inside the originating tile's bottom-right corner, and clicking any sibling tile activates that sibling immediately without interference.

## Caveats & Edge Cases

- **Active tile switching while a toast is visible:** When the user clicks a right-hand sibling tile while a toast is visible on the left-hand tile, the left tile transitions from `active` (full-window) to `compact` (tile-rect). Its toast must seamlessly remain anchored inside the left tile's compact bounds without jumping offscreen or flashing.
- **Toast taller than a short split tile:** In a 2-row portrait or horizontal split, a tile may only be ~260px tall. Clamp `.notifications-toasts` `max-height` to `Math.max(120, tileHeightCss - headerHeight - 16)px` with vertical overflow handling so toasts never extend above the tile's top edge under an upper sibling.
- **Zoom factor (`getZoomFactor(mainWindow)`):** `presentation.bounds` and `presentation.viewport` are in physical/native DIP coordinates from Electron, while CSS coordinates are divided by `zoom`. Always divide by `zoom` consistently (matching `TileWorkbenchLayout.layout()` ~L189-L191).
- **Overlay leak prevention:** Every new trigger added to `updateOverlay()` (Notification Center, ContextView) must have a guaranteed cleanup path on hide, blur, disposal, and renderer reload so a stale `overlayVisible = true` can never trap the host window.

## Potential Gaps & Pitfalls (with Recommendations)

- **Pitfall 1 — Inline `style.maxWidth` or `style.bottom` set dynamically by `NotificationsToasts.layout()` overrides CSS rules:**
  - *Recommendation:* Inspect `vscode/src/vs/workbench/browser/parts/notifications/notificationsToasts.ts` before writing CSS; if VS Code sets inline styles on `.notifications-toasts`, either integrate the tile bounds check directly into `NotificationsToasts.layout()` (guarded by a lightweight CSS var / layout callback) or use `!important` strictly on the scoped `.multiplexer-tile-anchored-toasts` rules—preferring clean JS + CSS coordination so toast list height math stays accurate.
- **Pitfall 2 — Hover tooltips / editor suggest widgets triggering `multiplexerOverlay` unexpectedly and stealing clicks:**
  - *Recommendation:* Do **not** blindly bind hover tooltips to `multiplexerOverlay` (hover widgets are non-modal and appear constantly as the mouse moves). Only elevate click-outside interactive popups (`dialogs`, `quickInput`, `contextMenu`, `contextView` when overlapping a sibling, `menubar`, and `Notification Center`).
- **Pitfall 3 — `ContextView` element exists in DOM even when hidden (`display: none` or `0×0` rect):**
  - *Recommendation:* Check both `rect.width > 0 && rect.height > 0` and computed visibility before declaring overlap, and clear the flag immediately when the context view hides or empties.

## Planned Regression Tests & Verification

- **Unit tests** (new test cases in `vscode/src/vs/workbench/electron-browser/multiplexer/test/` and `multiplexerOverlay.test.ts`):
  - Verify toast anchoring CSS vars (`--multiplexer-toast-right`, `--multiplexer-toast-bottom`, `--multiplexer-toast-max-width`) for a left tile with a right sibling, a top-left tile in a 2×2 grid, a narrow 340px portrait tile, and non-zero zoom (`1.25`).
  - Verify `.notifications-toasts` alone does **not** send `vscode:multiplexerOverlay: true`.
  - Verify opening Notification Center and opening a sibling-overlapping `ContextView` popup **do** send `vscode:multiplexerOverlay: true` and cleanly release `false` on close.
- **Proportionate smoke check:** Open two tiles side-by-side, trigger *Project Hub: Check for VSCodium Update* in the left tile, confirm the notification toast renders clearly inside the left tile (never covered by the right tile) while the right tile remains immediately clickable; also open Notification Center and a sidebar/status-bar menu and confirm neither clips under the right tile.
