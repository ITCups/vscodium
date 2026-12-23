# Working Area: switch recent project tabs with Ctrl+Tab
- **Detail:** detailed

Return to the exact file, terminal session or panel last used in the current project instance. A second quick tap goes back. This is a history of visits, not a list of everything that could be opened.

| # | Phase | Status |
|---|---|---|
| 01 | [Record visits and restore history](phase01_history.md) | pending |
| 02 | [Route shortcuts and activate exact targets](phase02_switching.md) | pending |
| 03 | [Show the recent-tabs row and verify desktop behavior](phase03_switcher.md) | pending |

## Agreed interaction

- One history per project instance in one Working Area window. Promoted tiles participate in both directions. Never follow a matching folder into another instance or window. Ordinary standalone windows retain their existing keybindings.
- Include each visited file tab, individual terminal across panes, Output, Ports, Problems, Settings, browser and extension panel. Files and Terminal are containers, not extra stops. Exclude closed and never-visited items. No previous item means no action.
- Ctrl+Tab selects the previous item. Release Ctrl to activate it. While holding Ctrl, Tab advances and Shift+Tab reverses through a fixed circular order. Esc cancels. No intermediate activation, terminal attention acknowledgement or history change.
- A quick tap shows nothing. After 200 ms, or immediately on a second Tab, show one horizontal row centered over the Working Area window. Include project name, icons, compact titles and distinguishing paths or pane labels. Scroll to keep selection visible. No thumbnails, live previews or persistent toolbar. Timing reference: [Firefox switcher](https://github.com/mozilla-firefox/firefox/blob/main/browser/components/tabbrowser/content/browser-ctrlTab.mjs#L586-L591).
- Restore visits only for reliably matched returning items. Do not reopen an editor, launch a terminal, move a tile, or guess from a title. No cross-project switcher, launcher, new settings or change to spatial navigation.

## Execution boundaries

Work in dependency order. The durable source is [the multiplexer patch](../../../patches/90-project-multiplexer.patch); paths beginning with src/vs/ below name files inside that patch, materialized under vscode/ for development. Inspect both trees for concurrent changes before editing. Carry only the intended hunks and tests back into the patch, not an unrelated checkout diff. Follow [patch guidance](../../patches.md) and update [Working Area usage](../../usage.md) in phase 3. No build, rollout or source change is part of drafting this plan.

The main integration risk is native view stacking: the input owner, project content and window-wide row need not share a document. Prove a non-focusing row can span sibling tiles early in phase 2. A tile-local fallback or focus-stealing popup changes the design; stop for review rather than silently accepting either.
