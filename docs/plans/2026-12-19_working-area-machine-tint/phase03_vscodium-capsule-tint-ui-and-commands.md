# Phase 03 — `vscodium`: Segmented Capsule, Icon-First Tags, Tint CSS & Commands

## Goal & Scope

Implement the user-facing VSCodium Working Area settings, Command Palette actions, subtle graded CSS tinting across tile headers and Project Area tab bars, the **Segmented `[machine-icon machine | project-icon/abbr project]` Capsule**, and **Icon-First Project Tag Chips** with `ResizeObserver`-driven `+N` overflow refit — faithfully matching the approved Round 1 & Round 2 look-page picks.

## Files Touched (`vscodium`)

- `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.contribution.ts` *(settings schema, commands, CSS custom property binding, segmented capsule & tag rendering in `header()`)*
- `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.css` *(subtle tint wash, 2px left accent bar, segmented capsule, icon-first tag chips, High Contrast rules)*
- `vscode/src/vs/workbench/contrib/projectArea/browser/media/projectArea.css` *(subtle tint wash & machine-colored active tab underline on `.project-area-utilities`, `.project-area-files`, `.project-area-terminal-pane-header`, plus High Contrast rules)*
- `vscode/src/vs/workbench/electron-browser/multiplexer/machineCapsule.ts` *(new — pure DOM builder for segmented capsule, curated Material/OS inline SVG icons, and `ResizeObserver`-driven tag overflow refit)*
- `vscode/src/vs/workbench/electron-browser/multiplexer/test/machineCapsule.test.ts` *(new)*

## Codebase Anchors

- **Configuration registration:** `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.contribution.ts` lines 70–87 (`Registry.as<IConfigurationRegistry>` under `id: 'multiplexer'`, `ConfigurationScope.APPLICATION`).
- **Working Area commands:** `multiplexer.contribution.ts` lines 118–126 (`workbench.action.workingArea.capabilities`, `workbench.action.workingArea.open`).
- **Tile header renderer:** `multiplexer.contribution.ts` `MultiplexerContribution.render()` (lines 352–395) and `header()` (lines 397–426) — note `this.root` hosts own tile header AND pending/connecting/failed sibling tile headers.
- **Tile chrome CSS:** `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.css` (lines 1–27).
- **Project Area tab bars CSS:** `vscode/src/vs/workbench/contrib/projectArea/browser/media/projectArea.css`:
  - `.project-area-utilities`, `.project-area-files` (lines 14–44)
  - `.project-area-terminal-pane-header`, `.project-area-terminal-tab.active` (lines 84–144)

## Ordered Implementation Steps

1. **Register `multiplexer.machineTint.*` settings (`ConfigurationScope.APPLICATION`) in `multiplexer.contribution.ts`:**
   - `multiplexer.machineTint.enabled` (`boolean`, default `true`)
   - `multiplexer.machineTint.syncSource` (`string`, enum `['agentTrackerAtlas', 'projectHub', 'off']`, default `'agentTrackerAtlas'`, with `enumDescriptions`)
   - `multiplexer.machineTint.strength` (`number`, minimum `0`, maximum `100`, default `45`)
   - `multiplexer.machineTint.colors` (`object`, `additionalProperties: { type: 'string' }`, default `{}`)
   - `multiplexer.machineTint.showTags` (`boolean`, default `true`)
2. **Register Working Area commands in `multiplexer.contribution.ts`:**
   - `workbench.action.workingArea.setSyncedMachineMetadata` (internal/extension-callable, not `f1: true`): forwards `{ type: 'setSyncedMachineMetadata', payload }` via `sendMultiplexerCommand`.
   - `workbench.action.workingArea.syncMachineColors` (`f1: true`, title `"Working Area: Sync Machine Colors"`): checks if `projectHub.syncMachineColors` is registered via `ICommandService` / command registry and invokes it; if the Project Hub extension is unavailable, shows an actionable info notification pointing to `multiplexer.machineTint.colors`.
   - `workbench.action.workingArea.setMachineTintColor` (`f1: true`, title `"Working Area: Set Machine Tint Color…"`):
     - Step 1 QuickPick: lists machines seen in the current Working Area snapshot (showing current tint/source) plus `"local"` and `"Enter custom machine/SSH host…"`.
     - Step 2 QuickPick: offers Atlas Prism/Cobalt/Plum swatch hex presets, `"Custom hex color (#rrggbb)…"`, `"None (disable tint for this machine)"`, and `"Reset to synced color"` (deletes manual key).
     - Updates `multiplexer.machineTint.colors` at `ConfigurationTarget.USER` via `IConfigurationService.updateValue`.
3. **Create `machineCapsule.ts` (DOM builder + icons + tag refit):**
   - Include a small vetted inline SVG icon map for common `project-hub` Material Symbols (`desktop_windows`, `dns`, `laptop`, `laptop_mac`, `memory`, `terminal`, `storage`, `cloud`, `science`, `computer`) plus OS fallbacks (`windows` -> desktop, `linux` -> server/terminal, `darwin` -> laptop). If `machineIcon` is a short emoji/text glyph (non-Material-name), render it safely via `textContent`.
   - Render the **Segmented `[machine-icon machine | project-icon/abbr project]` Capsule** inside the tile's draggable title handle button:
     - Left segment (`.multiplexer-seg-machine`): machine SVG/emoji icon + canonical machine label (or host alias / `local`), tinted by `--multiplexer-machine-tint`.
     - Right segment (`.multiplexer-seg-project`): project icon/glyph or `abbr` monogram badge (tinted by `--multiplexer-project-color` when known) + project name (for `file`/`view`/`utility` tiles, show compact kind/filename beside the capsule, matching the Round 2 mockup!).
     - Full descriptive tooltip (`title` + `aria-label`) preserves tile kind, project name, canonical machine, remote authority, and full tag list for accessibility and screen readers.
   - Render **Icon-First Project Tag Chips** (`.multiplexer-hdr-tags`) when `showTags` is true and `tags.length > 0`:
     - Chips with a tag icon get class `has-ico` (`<span class="tag-ico">` + `<span class="tag-label">`); icon-less tags render `#tag` cleanly without `has-ico` so compact narrow mode NEVER creates blank pills.
     - Attach a `ResizeObserver` (disposed via `this.rendered`) on each tile header that toggles `.multiplexer-header-narrow` below a compact threshold (`< 430px`) AND runs `refitTagChips(container)` to hide any overflowing chips into a single `+N` tooltip chip (`.multiplexer-tag-more`) — zero mid-word slicing!
4. **Propagate own tile's CSS variables to the tile renderer document root in `MultiplexerContribution.render()`:**
   - For the renderer's own tile (`snapshot.tileId`), apply `--multiplexer-machine-tint`, `--multiplexer-tint-header-pct`, `--multiplexer-tint-tab-pct`, and `.multiplexer-tile-tinted` / `.multiplexer-tile-active` classes onto `mainWindow.document.documentElement` (cleaning them up on dispose or when untinted!).
   - Because `ProjectAreaEditor` and `TerminalUtilityEditor` run in that exact tile's renderer DOM, `.project-area-utilities`, `.project-area-files`, and `.project-area-terminal-pane-header` inherit the CSS variables automatically without needing to inject `MultiplexerClient` into `projectArea`!
   - For every tile header rendered in `header()` (own tile AND pending/connecting/failed sibling tiles), set per-header inline CSS custom properties `--multiplexer-machine-tint`, `--multiplexer-project-color`, and `--multiplexer-tint-header-pct` directly on the `.multiplexer-tile-header` element (so pending sibling tiles display their own distinct machine colors even while rendered inside the active tile's DOM!).
5. **Update `multiplexer.css` and `projectArea.css`:**
   - `multiplexer.css`:
     - `.multiplexer-tile-header.tinted`: `background: color-mix(in srgb, var(--multiplexer-machine-tint) var(--multiplexer-tint-header-pct), var(--vscode-editorGroupHeader-tabsBackground));` + `box-shadow: inset 2px 0 0 var(--multiplexer-machine-tint-rail);` (100% active / 55% inactive).
     - `.multiplexer-tile-header.active`: `border-top: 2px solid var(--vscode-focusBorder);` (uncontested focus indicator).
     - Segmented capsule (`.multiplexer-seg-capsule`, `.multiplexer-seg-machine`, `.multiplexer-seg-project`, `.multiplexer-proj-badge`) and tag chips (`.multiplexer-hdr-tags`, `.multiplexer-tag-chip`, `.multiplexer-tag-more`) matching Round 2 mockup proportions.
     - High Contrast guard: `body.hc-black .multiplexer-tile-header.tinted, body.hc-light .multiplexer-tile-header.tinted` resets background to `var(--vscode-editorGroupHeader-tabsBackground)` (no background wash; retains crisp accent border & capsule borders).
   - `projectArea.css`:
     - Under `html.multiplexer-tile-tinted`: tint `.project-area-utilities`, `.project-area-files`, and `.project-area-terminal-pane-header` via `color-mix(in srgb, var(--multiplexer-machine-tint) var(--multiplexer-tint-tab-pct), var(--vscode-editorGroupHeader-tabsBackground))`, and tint active tab underline (`aria-selected="true"` and `.project-area-terminal-tab.active`) with `var(--multiplexer-machine-tint-rail)`.
     - High Contrast guard: `body.hc-black` / `body.hc-light` disables the tab-bar background wash while preserving focus/active tab underlines.

## Caveats & Edge Cases

- **Drag-and-drop on `.multiplexer-header-controls > button:first-child`:** The segmented capsule and tag chips live inside (or cleanly beside) the draggable tile handle button; ensure `dragstart` still fires smoothly from anywhere on the capsule/title handle without child elements stealing pointer focus or breaking tile dragging/swapping.
- **No horizontal scrollbar jitter in `.multiplexer-header-controls`:** Today `.multiplexer-header-controls` has `overflow-x: auto; scrollbar-width: none;`. With `flex: 1; min-width: 0; overflow: hidden;` on the title/capsule/tag cluster and `ResizeObserver` refitting tags to `+N`, action buttons (`Add`, `+ Project`, `Layout`, `Transfer`, `Close`) remain pinned and clickable on the right without pushing off-screen.
- **Stand-alone / non-multiplexer windows:** `MultiplexerContribution.render()` removes classes/custom properties immediately when `!snapshot?.enabled`, ensuring standalone windows and detached windows are 100% untouched (matching our v1 non-goal!).
- **Combined/Detached transitions:** When a window is detached from Working Area, its renderer gets a fresh window lifecycle; clearing document-root tint vars on `!snapshot.enabled` ensures zero lingering tint styles.

## Potential Gaps & Pitfalls (with Recommendations)

- **Pitfall: `ResizeObserver` layout-thrash during live sash dragging.**
  - *Recommendation:* Skip tag refit while `this.dragging` is true (matching the existing `deferredRender` pattern in `MultiplexerContribution`) and coalesce `ResizeObserver` callbacks into a single `requestAnimationFrame`.
- **Pitfall: Long project names crowding out the machine pill or action buttons.**
  - *Recommendation:* Keep `.multiplexer-seg-machine` `flex-shrink: 0`, give `.multiplexer-seg-project` a sensible `max-width` with `text-overflow: ellipsis` on the project name span, and collapse tags to `+N` BEFORE shrinking the project name.
- **Pitfall: Theme readability in Light+ vs Dark+ when mixing colors.**
  - *Recommendation:* Because we use `color-mix(in srgb, var(--multiplexer-machine-tint) <pct>, var(--vscode-editorGroupHeader-tabsBackground))` at subtle bounds (`11.7%` / `6.3%` at default strength `45`), foreground text using `--vscode-tab-activeForeground` / `--vscode-tab-inactiveForeground` retains high contrast on both Dark+ and Light+ (already verified visually in our Round 1 & Round 2 look-page screenshots).

## Planned Automated Regression Tests

- `vscode/src/vs/workbench/electron-browser/multiplexer/test/machineCapsule.test.ts`:
  1. Renders segmented `[machine | project]` capsule using safe `textContent` (verifies HTML/XSS-like machine/project/tag strings are never parsed as HTML).
  2. Icon-first tag refit collapses overflowing chips into `+N` with full hidden tag list in `title`, and never renders empty chips for icon-less tags in narrow mode.
  3. Renders clean fallback capsule when `project-hub` metadata is absent (`local` / SSH alias + tile label) and hides tags when `showTags: false`.
  4. Maps known Material icon names to inline SVG and passes emoji icons through safely.

## Verification Checks

- Run `machineCapsule.test.ts` and existing multiplexer renderer tests (`workingAreaDocking.test.ts`, `projectEditorState.test.ts`, `terminalUtilityEditor.test.ts`).
- Verify `vscode/` compiles cleanly (`npm run compile` / build script) with zero CSS/TS errors.
