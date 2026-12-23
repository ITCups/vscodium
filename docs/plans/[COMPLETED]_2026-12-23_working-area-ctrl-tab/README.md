# Working Area: switch recent project tabs with Ctrl+Tab
- **Detail:** detailed

Return to the exact file, terminal session or panel last used in the current project instance. A second quick tap goes back. This is a history of visits, not a list of everything that could be opened.

| # | Phase | Status |
|---|---|---|
| 01 | [Record visits and restore history]([COMPLETED]_phase01_history.md) | completed |
| 02 | [Route shortcuts and activate exact targets]([COMPLETED]_phase02_switching.md) | completed |
| 03 | [Show the recent-tabs row and verify desktop behavior]([COMPLETED]_phase03_switcher.md) | completed |

## Agreed interaction

- One history per project instance in one Working Area window. Promoted tiles participate in both directions. Never follow a matching folder into another instance or window. Ordinary standalone windows retain their existing keybindings.
- Include each visited file tab, individual terminal across panes, Output, Ports, Problems, Settings, browser and extension panel. Files and Terminal are containers, not extra stops. Exclude closed and never-visited items. No previous item means no action.
- Ctrl+Tab selects the previous item. Release Ctrl to activate it. While holding Ctrl, Tab advances and Shift+Tab reverses through a fixed circular order. Esc cancels. No intermediate activation, terminal attention acknowledgement or history change.
- A quick tap shows nothing. After 200 ms, or immediately on a second Tab, show one horizontal row centered over the Working Area window. Include project name, icons, compact titles and distinguishing paths or pane labels. Scroll to keep selection visible. No thumbnails, live previews or persistent toolbar. Timing reference: [Firefox switcher](https://github.com/mozilla-firefox/firefox/blob/main/browser/components/tabbrowser/content/browser-ctrlTab.mjs#L586-L591).
- Restore visits only for reliably matched returning items. Do not reopen an editor, launch a terminal, move a tile, or guess from a title. No cross-project switcher, launcher, new settings or change to spatial navigation.

## Execution boundaries

The implementation is [patch 94](../../../patches/94-working-area-ctrl-tab.patch), layered after the terminal changes in patch 93 rather than rewriting the original patch 90. Paths beginning with src/vs/ refer to the materialized vscode/ tree. See [Working Area usage](../../usage.md) and the [Electron input investigation](../../investigations/[RESOLVED]_2026-12-23_ctrl-tab-does-not-commit--electron-input.md).

Isolated Windows desktop receipts: `_review/working-area-ctrl-tab/smoke-8fbc2e19/` (two projects, files, terminals, Ports, browser, promotion, Quick Pick and standalone input), `main-7d0cf669/` (native stacking, resize and high contrast), `renderer-760998f0/` (history, restoration, editor and gesture suites). The renderer suite also reported an unrelated waiting-icon mismatch. Restart reconciliation was exercised through saved-state tests, not a full app relaunch. No release build or deployment.
