# Working Area Machine Color Tint & Capsule Metadata

- **Urgency:** normal
- **Detail:** detailed

## Summary

Add configurable per-machine color tinting and rich machine/project header capsules to VSCodium Working Area tile headers and Project Area tab bars, with automatic syncing from `agent-tracker` Atlas themes (`Prism` / `Cobalt` / `Plum`) or `project-hub` canonical machine colors (`color_eff`).

This feature spans three repositories (located via `phub path <slug>`):
- `agent-tracker` — persists per-owner Atlas palette and machine color slot assignments in PostgreSQL and exposes a read-only agent-key API (`GET /api/atlas/theme`).
- `project-hub` (`vscode/` extension) — fetches synced colors plus machine/project icons and tags, resolves SSH remote authorities to canonical machine names, and pushes a validated metadata payload into VSCodium.
- `vscodium` — owns configuration, color precedence, cold-start caching (`IStateService`), per-tile snapshot resolution, segmented `[machine | project]` header capsules, icon-first tag chips with `+N` overflow refit, and subtle graded tinting across tile headers and Project Area tab bars.

## Scope & Explicit Non-Goals

**In scope (v1):**
- Working Area tile headers (`.multiplexer-tile-header`) across project, file, terminal, view, utility, and pending/connecting sibling tiles.
- Project Area tab bars (`.project-area-utilities`, `.project-area-files`, `.project-area-terminal-pane-header`) including machine-colored active tab underlines.
- Segmented `[machine-icon machine | project-icon/abbr project]` tile header capsule + icon-first project tag chips (`ResizeObserver`-driven `+N` overflow).
- Configurable settings under `multiplexer.machineTint.*`, manual per-machine hex overrides (`"none"` opt-out), and Command Palette actions (**Sync Machine Colors**, **Set Machine Tint Color…**).
- Server-persisted Atlas palette + machine-slot sync in `agent-tracker` (with one-time browser `localStorage` migration) and `project-hub` extension bridge with deduplicated 5-minute polling.

**Explicit non-goals (v1):**
- Host window top title bar (`TitlebarPart`), standard non-Project-Area editor group tab bars, and standalone (non-Working-Area) windows.
- Per-machine color-slot picker UI inside `agent-tracker` Atlas (Atlas keeps its existing palette switcher and automatic first-seen slot assignment, now synced server-side).
- Live SSE/WebSocket push from `agent-tracker` (5-minute deduplicated polling + manual sync).
- Automatic fallback from `agentTrackerAtlas` to `project-hub` `color_eff` when a machine has not yet been assigned an Atlas slot.
- Fetching authenticated `icon_url` raster images inside VSCodium core chrome (v1 renders Material icon SVGs, emojis/text, and `abbr_eff` monograms; image URLs fall back cleanly to OS icon / `abbr_eff`).

## Key Decisions

1. **Dual-source clean separation (Model A):** `agent-tracker` owns Atlas `(palette, machine_slots)`; `project-hub` keeps owning `Machine.color` (`color_eff`) and machine/project metadata. VSCodium selects the sync source via `multiplexer.machineTint.syncSource`: `"agentTrackerAtlas"` *(default)* | `"projectHub"` | `"off"`.
2. **Ownership boundary:** VSCodium core stays free of private auth/HTTP clients. `itcups.project-hub` handles `~/.config/itcups-auth/key`, `agent_tracker_url` discovery (`/api/whoami`), and SSH-host → canonical machine resolution, pushing a validated payload to `workbench.action.workingArea.setSyncedMachineMetadata`.
3. **Precedence & fallbacks:**
   - Manual `multiplexer.machineTint.colors` always wins per machine (with `"none"` able to opt any machine out).
   - Remote key lookup specificity: exact `ssh-remote+<host>` → raw SSH host alias → canonical machine name → canonical SSH `HostName` (from `SshRestoreHostIdentity`).
   - Local key lookup specificity: canonical local machine name → `"local"`.
   - Local tiles are tinted by default using their machine color; unknown or Atlas-unassigned machines stay untinted.
4. **Visual treatment (approved via Look Pages):**
   - Round 1 pick (`pill-badge-subtle`): **Subtle Wash + 2px Left Accent Bar + Top `focusBorder`** (`strength` `0–100`, default `45`, scaling active header `0.26×` / inactive `0.15×`, active tabs `0.14×` / inactive `0.08×`).
   - Round 2 pick (`segmented-capsule-icon-tags`): **Segmented `[machine-icon machine | project-icon/abbr project]` Capsule + Icon-First Tag Chips** that compact icon-bearing tags to icon-only on narrow tiles (never blank pills for icon-less tags) and collapse overflowing chips to `+N`.
   - High Contrast themes (`hc-black`, `hc-light`) suppress background `color-mix` washes and retain accent/capsule borders only.
5. **Cold-start & offline resilience:** Electron-main caches the last synced metadata in `IStateService` (`multiplexer.syncedMachineMetadata.v1`) so tiles render tinted immediately before extension hosts activate, and background poll failures silently retain cached data.

## Look Pages

- **Round 1 — Visual Treatment (`working-area-machine-tint`):** https://pages.itcups-forge.ru/p/L31f5p6Ie2-lr67yzTKX_Q/working-area-machine-color-tint-visual-treatment/ · source `_review/machine-tint/` · expires `2027-01-18` · picked `pill-badge-subtle` (Subtle Wash + Machine Pill Badge).
- **Round 2 — Machine/Project Icons & Tags (`working-area-machine-tint-r2`):** https://pages.itcups-forge.ru/p/lCd7ge77JsOv8PPozeoKuw/working-area-machine-tint-round-2-machine-project-icons-tags/ · source `_review/machine-tint-2/` · expires `2027-01-18` · picked `segmented-capsule-icon-tags` (Segmented Machine|Project Capsule + Icon-First Tags).

## Cross-Phase Invariants & Caveats

- **Palette parity:** `ZONE_COLORS` (`Prism`, `Cobalt`, `Plum`, 6 hex entries each) in `agent-tracker`'s Python backend (`app/atlas_theme.py`) MUST match `frontend/src/atlas/runtime/canvas.ts` verbatim. Add a unit test asserting exact parity.
- **CSS injection safety:** Every color string entering CSS custom properties (from user settings or synced payloads) MUST pass strict `^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$` validation and normalize to `#rrggbb`. Every icon/tag/machine/project label MUST be inserted via `textContent` / vetted inline SVG templates — never raw `innerHTML`.
- **Multi-tile extension host duplication:** Each Working Area tile runs its own extension host, so `itcups.project-hub` activates once per open tile. Background polling MUST be deduplicated via a shared timestamp in `ExtensionContext.globalState` (skip if synced within 60s), while manual sync and `syncSource` changes bypass the cooldown.
- **Independent deployment order:** All three repos degrade gracefully if rolled out in any order:
  - `vscodium` without updated `project-hub` still supports manual `multiplexer.machineTint.colors` and falls back to `[machine/host | tile label]`.
  - `project-hub` checks `WORKING_AREA_CAPABILITIES.machineTint >= 1` before invoking `setSyncedMachineMetadata`, and silently retains cache / logs no toast if `agent-tracker` returns `404` on `/api/atlas/theme` prior to backend deployment.
- **Single-renderer vs sibling-tile rendering:** Each live tile renders its own `.multiplexer-tile-header` AND its inner `ProjectAreaEditor`; the active tile ALSO renders `.multiplexer-tile-header` for pending/connecting/failed sibling tiles. Resolving `tileVisuals[tileId]` centrally in `MultiplexerMainService.snapshot()` guarantees consistent tints and capsules everywhere with zero duplicate resolution logic.

## Phases

| # | Phase | Status |
|---|---|---|
| 01 | [agent-tracker: Server-Side Atlas Theme Persistence & API]([COMPLETED]_phase01_agent-tracker-atlas-theme-sync.md) | done |
| 02 | [vscodium: Machine Tint Schema, Store & Main-Process Resolution]([COMPLETED]_phase02_vscodium-machine-tint-state-and-resolution.md) | done |
| 03 | [vscodium: Segmented Capsule, Icon-First Tags, Tint CSS & Commands]([COMPLETED]_phase03_vscodium-capsule-tint-ui-and-commands.md) | done |
| 04 | [project-hub: Extension Sync Bridge & Multi-Tile Deduplication]([COMPLETED]_phase04_project-hub-extension-sync-bridge.md) | done |
| 05 | [Patch Sync, Documentation, Cross-Repo Verification & Rollout]([COMPLETED]_phase05_patch-sync-docs-and-release-verification.md) | done |
