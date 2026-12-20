# Investigation: Window flashing when switching between projects in Project Multiplexer

- **Started:** 2026-12-20 · **Last updated:** 2026-12-20
- **Status:** fix-pending
- **Symptom:** Clicking another project tile in VSCodium Insiders (Project Multiplexer / Working Area) causes visible 1–2 frame flashes (~60–120 ms) on almost every switch: (A) clicked tile disappears into an empty dark hole (`#282a37` / `#252525`), (B) clicking the top-left tile shifts its right half into the left side of the slot while leaving the right half empty dark, and (C) the previously active project briefly appears inside its tile slot with its full outer chrome (menu/title bar, activity bar, sidebar) crammed into the tile.
- **Affected targets:** Desktop VSCodium Insiders (Windows x64, Electron 43.7.7 / Chromium 150.0.7871.250; installed build `1.143.17961` / commit `e646868227c3e3a9e3f24277c8c7220be42c0be7`; likely all Electron desktop platforms).
- **Access:** Local workspace (`R:\Dev\Personal\vscodium`), user ShareX capture (`S:\ShareX\Screenshots\2026-12\12_20_26_06-15_VSCodium_-_Insiders_QWTv92FVeS.gif`), isolated Electron 43.7.7 binary (`_review/multiplexer-native-proof/electron/electron.exe`).
- **Invasiveness agreed:** local implementation, desktop rebuild, and Project Hub release publish.
- **Changes made on live systems:** Published `vscodium-1.143.17963-win32-x64.zip` (`sha256:4f096b3efd460cab5de4e12f5234f21cd35059d651d3655987ff724c4b3a0fba`, commit `b4fa5e2`) to Project Hub Release Store (prior `1.143.17962` retained; undo: install `1.143.17962` or revert `b4fa5e2`, rebuild, and publish next patch).

## TL;DR
Commit `b81af0b` tried to eliminate switch flicker by freezing the clicked (`to`) and previously active (`from`) tiles with Electron `ImageView` covers (`coverTo` / `coverFrom`) during a two-phase `capturing → expanding → shrinking` transition. In Electron 43.7.7, `ImageView` wraps a plain Chromium `views::ImageView` without `SetPaintToLayer()`, so it paints onto the root `contentView` layer **behind** every layer-backed `WebContentsView` regardless of `addChildView` z-order. Both `coverTo` and `coverFrom` are completely invisible at runtime, exposing every raw mid-resize frame. Replaced `ImageView` with a pre-warmed reusable pool of two minimal sandboxed `WebContentsTransitionCover` (`WebContentsView`) covers, fixed secondary timing/chrome-sync/occlusion issues, verified 16/16 unit tests + 0 flash pixels in real Electron 43.7.7 compositor proof + independent `completion_validator` PASS.

## Pipeline / data flow
```text
Tile click (pointerup / focusin)
  → TileWorkbenchLayout sends IPC 'vscode:multiplexerActivate'
  → MultiplexerWindow.activate(tileId) → layout()
  → Phase 0 ('capturing', 60 ms timeout): capturePage() on `to` and `from`
  → Phase 1 ('expanding', 150 ms timeout):
       to.view resized tileRect → fullBounds at z=0 (BEHIND from.view)
       from.view stays fullBounds at z=1 (transparent gap at toRect)
       coverTo (ImageView) added at z=top over toRect   <-- BROKEN: paints BEHIND WebContentsViews!
  → Renderer `to` paints full layout → 2 rAFs → 'vscode:multiplexerPresentationReady'
  → Phase 2 ('shrinking', 120 ms timeout):
       from.view resized fullBounds → fromRect, active=false (.multiplexer-compact)
       coverFrom (ImageView) added at z=top over fromRect <-- BROKEN: paints BEHIND WebContentsViews!
  → Renderer `from` paints compact layout → 2 rAFs → 'vscode:multiplexerPresentationReady' → steady state
```

## Findings

### 1. User GIF frame-by-frame analysis matches three distinct intermediate states
Extracted all 108 frames (`1398×906`, ~60–70 ms/frame) from `12_20_26_06-15_VSCodium_-_Insiders_QWTv92FVeS.gif`:
- **Flash A (empty dark hole — F032, F040, F057, F078, F079):** Clicking `look_page_host` (bottom-left) or `AI-Agents` (right) turns its slot solid `#282a37` `(40,42,55)` (`to`'s body background) and then `#252525` `(37,37,37)` (host `BrowserWindow` background showing through both transparent-gap views). Because `to`'s old compact DOM sits at `(0, 0, w, h)` after resizing to `fullBounds`, it does not overlap `look_page_host` (`y=500..880`) or `AI-Agents` (`x=830..1398`).
- **Flash B (shifted left + right half dark — F020, F069):** Clicking top-left `vscodium` (`x=250..830, y=36..500`) shifts its right terminal column into the left half of the slot (`x=250..580`), clips its left/top behind the old active sidebar/titlebar, and leaves `x=580..830` empty dark — exact geometry of `vscodium`'s old compact DOM `(0, 0, 580, 460)` viewed through `from`'s transparent hole at `(250..830, 36..500)`.
- **Flash C (full outer chrome crammed inside tile — F082):** When switching `vscodium → AI-Agents`, `vscodium` shrinks to its top-left tile slot while still rendering its full-window frame (menu/title bar `File Edit Selection View Go Run ... vscodium`, activity bar, and Project Hub sidebar) for 1 frame before `.multiplexer-compact` paints.

### 2. Primary root cause: Electron `ImageView` (and plain `View`) always paint behind `WebContentsView`
Isolated private-desktop Electron 43.7.7 (`PrintWindow(PW_RENDERFULLCONTENT)`) z-order probe against a blue `WebContentsView` (`[34, 34, 204]`):

| Topmost child view (`addChildView` last) | Expected color | Observed pixel | Paints above `WebContentsView`? |
|---|---|---|---|
| `new View()` + `setBackgroundColor('#ffff00')` | `[255, 255, 0]` | `[34, 34, 204]` | No |
| `new View()` + `setBorderRadius(1)` + `ImageView` child | `[0, 255, 255]` | `[34, 34, 204]` | No |
| `new ImageView()` + `setImage` + `setBorderRadius(1)` | `[255, 128, 0]` | `[34, 34, 204]` | No |
| `new WebContentsView()` displaying captured `NativeImage` | `[0, 220, 0]` | `[0, 220, 0]` | **Yes** |

Electron's `ImageView` (`shell/browser/api/views/electron_api_image_view.cc`) wraps `views::ImageView` without `SetPaintToLayer()`. Non-layer-backed Chromium Views paint onto the root `contentView` layer underneath all compositor-layer-backed `WebContentsView`s regardless of child order. Existing unit test `multiplexerOverlay.test.ts` passed because it mocked `contentView` with a plain JS array and never tested compositor stacking.

### 3. Reproduction & prototype validation in Electron 43.7.7
Using an isolated 3-tile harness (`A` top-left, `B` bottom-left, `C` right) on Electron 43.7.7:
- **`ImageView` mode (current code):** Reproduced Flash A (`rectC = [40, 42, 55]` dark hole), Flash B (`rectA_left = [85, 51, 136]` right column shifted left, `rectA_right = [40, 42, 55]` dark), and Flash C (`rectA_left = [34, 51, 102]` `A`'s sidebar inside `rectA`).
- **`WebContentsView` cover prototype:** Two pre-warmed reusable `WebContentsView` covers painted at `z=0` (`visible=true`, occluded behind active tiles so Chromium still pumps `rAF`) before being raised to `z=top`. Total overhead: `2.9 ms` `capturePage()` + `20.1 ms` parallel cover paint (`img.decode()` + 2 rAFs). Observed pixels across all 5 stages (steady, expanding A→C, shrinking A→C, steady C, expanding C→A): **0 flash pixels**.
- **Important Chromium quirk observed during prototyping:** A `WebContentsView` with `setVisible(false)` pauses `requestAnimationFrame` even when `backgroundThrottling: false`. Pre-warmed covers must be `setVisible(true)` at `z=0` (occluded behind tiles, e.g. `1×1` when idle and sized to target rect during capture) while waiting for paint ack, then raised to top once painted.

### 4. Secondary contributing issues found in code review
1. **`multiplexerWindow.ts:747` (`captureTimer = 60 ms`):** Tight 60 ms cap can drop covers under GPU/terminal load and immediately enter `expanding` with `coverTo = undefined`.
2. **`tileWorkbenchLayout.ts:247–249` (`needsChromeSync` early ack):** When `sideBarWidth` / `auxiliaryBarWidth` sync is needed across projects, `TileWorkbenchLayout` queues `setSideBarWidth` in a microtask yet immediately calls `maybeAcknowledgePresentation()`, risking an ack before chrome settles; if `vscode:multiplexerChrome` subsequently changes `contentArea` by even 1 px, `multiplexerWindow.ts:770` (`boundsChanged`) calls `cancelPendingActivation()` and rips off any active cover mid-transition.
3. **Rapid double-switching / focus races:** Clicking a third tile mid-transition cancels the in-flight transition; any new cover mechanism must handle cancellation cleanly without leaving stale covers visible or stealing keyboard focus.

## Root cause
- **Primary:** `vscode/src/vs/platform/multiplexer/electron-main/multiplexerWindow.ts:577–589` (`createCoverView`) uses Electron `ImageView` to mask `WebContentsView` resize transitions, but `ImageView` lacks a Chromium compositor `ui::Layer` in Electron 43.7.7 and always renders behind `WebContentsView`s.
- **Secondary:** Early `maybeAcknowledgePresentation()` during `needsChromeSync` (`tileWorkbenchLayout.ts:247–249`), `boundsChanged` cancellation during chrome sync (`multiplexerWindow.ts:732,770`), and aggressive 60 ms `captureTimer` timeout (`multiplexerWindow.ts:747`).

## Related source
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerWindow.ts:577–660,720–865`
- `vscode/src/vs/workbench/electron-browser/multiplexer/tileWorkbenchLayout.ts:135–188,200–310`
- `vscode/src/vs/platform/multiplexer/test/electron-main/multiplexerOverlay.test.ts:314–400`
- Commit `b81af0b` (`patches/90-project-multiplexer.patch`)

## How to reproduce / check
1. In VSCodium Insiders Working Area with 3 projects (e.g. top-left, bottom-left, right), click rapidly between the three project tiles; record at ≥15 fps to observe Flashes A, B, and C.
2. Automated verification harness (Windows private Win32 desktop, zero visible popups):
   `python scripts/verify_multiplexer_compositor.py`
   Runs `multiplexerOverlay.test.js`, the 8-stage Electron 43.7.7 `MultiplexerWindow` compositor `PrintWindow` proof (A→C, C→A, B→C), and `tileWorkbenchLayout.test.js`.

## Fix
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerWindow.ts` (`patches/90-project-multiplexer.patch`):
  - Replaced `ImageView` with `ITransitionCover` / `WebContentsTransitionCover` (2 lazily pre-warmed sandboxed `WebContentsView`s with `#00000000` non-opaque background so Chromium's occlusion tracker never marks them `hidden` behind the active tile or each other).
  - Warmed up `loadURL` at `z=0` with `1×1` visible bounds so Chromium initializes `BeginMainFrame`/rAF, then detached while idle.
  - Painted both covers in parallel at `z=0` clamped inside `[0, width - toRect.width] × [0, height - toRect.height]` overlapping `fromRect`, raised `coverTo` to top during `expanding` while keeping pre-painted `coverFrom` parked at `z=0`, swapped to `coverFrom` on top during `shrinking`, and detached cleanly on steady state/cancel/dispose.
  - Added generation-fenced `paintGeneration` + `activationGeneration` cancellation guards, `isAlive()` cover self-healing, host `setBackgroundColor` propagation, `focusTile()` redirect, relaxed timeouts (`250 ms` capture/expand, `200 ms` shrink), and `fromRectChanged` check in `shrinking`.
- `vscode/src/vs/workbench/electron-browser/multiplexer/tileWorkbenchLayout.ts` (`patches/90-project-multiplexer.patch`):
  - Removed premature `maybeAcknowledgePresentation()` calls while `pendingChromeSync` / `needsChromeSync` is still settling sidebar/auxiliary-bar widths.
- `vscode/src/vs/platform/multiplexer/test/electron-main/multiplexerOverlay.test.ts` (`patches/90-project-multiplexer.patch`):
  - Updated snapshot cover tests for the `ITransitionCover` lifecycle and added regressions for `paintToRect` window clamping, rapid switch cancellation mid-paint, host `setBackgroundColor`, and `shrinking` chrome updates (`!fromRectChanged` vs `fromRectChanged`).
- Verification:
  - `gulp compile-client` (0 TS errors), `python scripts/verify_multiplexer_compositor.py` (electron-main `multiplexerOverlay.test.js` 16/16 pass, real Electron 43.7.7 `MultiplexerWindow` private-desktop `PrintWindow` compositor proof 8/8 stages with 0 pixel errors across A→C, C→A, and B→C bottom-to-tall switches, plus Electron renderer `tileWorkbenchLayout.test.js` 3/3 pass), `gulp vscode-win32-x64-min-packing`, and independent `completion_validator` **PASS**.

## Rollout
| Target | Affected | Fix deployed | Verified | Date |
|---|---|---|---|---|
| Local `VSCode-win32-x64` build | Yes | Yes (`b4fa5e2`) | Unit (16/16) + private-desktop compositor proof (0 flash px) | 2026-12-20 |
| Project Hub Release Store (`vscodium` `win32_x64`) | Yes | Yes (`v1.143.17963`) | Pending live GPU install verification on desktop | 2026-12-20 |

## Open questions / follow-ups
- Verify live GPU-accelerated DirectComposition inside the auto-updated installed VSCodium Insiders desktop app (including bottom-left → full-height right switches and Windows DPI scaling) before promoting this doc to `[RESOLVED]_`.
