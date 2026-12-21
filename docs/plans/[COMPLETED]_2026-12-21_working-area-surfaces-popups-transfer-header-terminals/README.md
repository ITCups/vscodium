# Working Area Surfaces, Popup Layering, Transfer Recovery, Portrait Header & Terminal Persistence

- **Urgency:** high
- **Detail:** detailed

## Summary

Fixes five interconnected Project Multiplexer issues (plus two related regressions surfaced during triage) across Electron main, workbench renderer, auxiliary surfaces, CSS chrome, and terminal lifecycle:

1. **Project Hub & Atlas as Working Area tiles (`HostedSurface`)** — fixes the 32px surface header overlap over editor/browser content, fixes unstyled dark header text in auxiliary windows, repairs blank Project Hub (`WebviewPanel`) rendering and restart restoration, and repairs Atlas's dark/blank 3D canvas inside `HostedSurface`.
2. **Popups & notifications occluded by sibling projects** — anchors `.notifications-toasts` inside the owning tile's visible bounds (zero sibling click blocking) and broadens `vscode:multiplexerOverlay` elevation to click-outside popups (Notification Center, `ContextView` dropdowns, shared-chrome popups).
3. **Project transfer (`$beginTerminalTransfer not found`), stuck close veto, and `accessor.get` crashes** — fixes `ProjectTerminalHandoff` / `ProjectCombinationContribution` rollback so failed transfers never permanently veto closing (`Closing was cancelled by <project>`), adds an explicit user-confirmed fallback ("Move & Recreate Terminals") for older SSH servers lacking `$beginTerminalTransfer`, fixes four `accessor.get(...)` after `await` bugs (including `+ Project` and **Recover Project Handoff and Unsaved Editors**), and checks `homeserver` server parity.
4. **Portrait / narrow tile header (`two-tier-narrow`)** — implements the user-picked 44px two-tier micro header below 440px (32px single row at ≥ 440px) with a shared height helper so editor bounds never overlap, and simplifies header buttons to **Add**, **kebab (`⋮`)**, and **Close**.
5. **Terminal preservation & `agy`/`omp` session resume across VSCodium restarts (Level B)** — fixes Working Area multi-tile shutdown so VS Code's `persistTerminalState()` runs when closing a Working Area or quitting/updating, restores local + Remote-SSH terminal tabs, split trees, CWDs, and scrollback, and auto-resumes tracked `agy`/`omp` sessions (`--resume`) with a `multiplexer.terminalPersistence.resumeAgents` setting.

## Key Decisions

| Topic | Agreed Decision |
|---|---|
| Project Hub & Atlas scope | Dedicated **Working Area tiles** (`HostedSurface`) including reload/restart restoration (not detached standalone OS windows). |
| Popup / notification layering | **Tile-anchored `.notifications-toasts`** (clamped to `min(450px, tileWidth - 16px)`) + **broadened `vscode:multiplexerOverlay`** for click-outside popups (Notification Center, `ContextView`, shared-chrome popups). |
| Missing `$beginTerminalTransfer` on remote SSH | Always roll back cleanly (never leave a close veto stuck) + offer explicit user-confirmed fallback (**Move & Recreate Terminals** preserving layout/CWDs, or **Cancel**) with a note to update the remote `vscodium-server`. |
| Portrait / narrow tile header | Look-page pick **`two-tier-narrow`**: 44px two-tier micro header below 440px (full machine name + tags on 14px micro-bar; full project name + attention pill + `+`/`⋮`/`×` below), snapping back to 32px single row at ≥ 440px. Across all widths, keep **Add** and **Close** visible and fold **Add Projects…**, **Layout**, **Transfer Files…**, and **Detach to Window** into **kebab (`⋮`)**. |
| Terminal persistence (Level B) | Revive all local + Remote-SSH terminal tabs, `ProjectAreaEditor` split trees, promoted terminal tiles, CWDs, and scrollback across VSCodium close/quit/update; persist tracked OSC 6337 `agentSessionBinding` and auto-resume via `agy --resume <id>` / `omp --resume=<id>` on startup (staggered, deduplicated per `sessionId`, configurable via `multiplexer.terminalPersistence.resumeAgents`: `"auto" \| "prompt" \| "off"`, default `"auto"`). |

## Explicit Non-Goals (YAGNI)

- Detached standalone OS windows for Project Hub or Atlas.
- External Windows ConPTY broker daemons or automatic `tmux` wrapping for live process survival after VSCodium exits (Level C).
- A separate host-level IPC-mirrored notification `WebContentsView`.

## Look Pages

- **Working Area Tile Header — Portrait & Narrow Responsive Layout** (`pick: two-tier-narrow`):
  - Hosted: https://pages.itcups-forge.ru/p/i0xKYtGXz0XPVex_frXP8A/working-area-tile-header-portrait-narrow-responsive-layout/ (v1, expires: never)
  - Local source: `_review/portrait-tile-header/` (`_review/portrait-tile-header/index.html`, `_review/portrait-tile-header/look.json`)

## Cross-Phase Invariants & Caveats

- **Patch source of truth:** All edits under `vscode/src/` must be synced back into `patches/90-project-multiplexer.patch` before closing out, and verified with `python scripts/test_patch_layering.py` so clean rebuilds reproduce every fix.
- **No `accessor.get(...)` after `await`:** Any new or modified `Action2.run(accessor)` or `instantiation.invokeFunction(accessor => ...)` must resolve every required service synchronously before the first `await`.
- **Single-source-of-truth header height:** Once Phase 04 introduces responsive 44px / 32px tile header heights, every layout consumer (`TileWorkbenchLayout`, `MultiplexerContribution`, drag/docking overlays, and pending cards) must derive header height from the same pure helper rather than hardcoding `TILE_HEADER_HEIGHT` for project tiles.
- **HostedSurface vs. project tile height:** `HostedSurface` auxiliary tiles remain single-row `TILE_HEADER_HEIGHT` (`32px`) unless explicitly migrated; `auxiliaryEditorPart.ts` and `workingAreaSurfaces.ts` must keep `editorPartContainer` offset in lockstep with the surface header height.
- **Client/server commit parity (`AGENTS.md`):** Remote-SSH terminal transfer (`$beginTerminalTransfer`) depends on the remote `vscodium-server` matching the client's `product.json` `commit` SHA. Never publish or deploy a mismatched server archive; verify parity via `phub release info vscodium --json` during Phase 03 / Phase 06.
- **Release rollout (`AGENTS.md`):** After rebuilding `VSCode-win32-x64`, publish to Project Hub with `python scripts/publish_hub_release.py --package-win32-zip --auto-bump-patch` rather than recommending manual directory swaps.

## Phases

| # | Phase | Status |
|---|---|---|
| 01 | [Hosted surfaces: Project Hub & Atlas tiles]([COMPLETED]_phase01_hosted-surfaces-project-hub-and-atlas.md) | done |
| 02 | [Tile-anchored notifications & broadened popup overlays]([COMPLETED]_phase02_tile-anchored-notifications-and-popup-overlays.md) | done |
| 03 | [Project transfer rollback, remote fallback & accessor fixes]([COMPLETED]_phase03_project-transfer-rollback-fallback-and-accessor-fixes.md) | done |
| 04 | [Portrait two-tier tile header & kebab actions menu]([COMPLETED]_phase04_portrait-two-tier-header-and-kebab-menu.md) | done |
| 05 | [Working Area terminal persistence & agy/omp auto-resume]([COMPLETED]_phase05_terminal-persistence-and-agent-session-resume.md) | done |
| 06 | [Patch sync, build verification, docs & Project Hub publish]([COMPLETED]_phase06_patch-sync-build-verification-and-rollout.md) | done — published `v1.143.17971` (`497e874`) |
