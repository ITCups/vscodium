# Working Area startup and recently closed windows
- **Detail:** detailed
- **Urgency:** normal

Make every genuinely new, empty desktop window useful before a project opens. Give users a separate way to reopen a closed project window as it was arranged, without rolling back that project's current state in other windows.

## Decisions and acceptance criteria

| Event | Expected behavior |
|---|---|
| Plain launch with no session to restore, or New Window | Adopt that window as a Working Area. Show **one tile** with Project Hub Start Page selected and focused, then Atlas as an unloaded subtab. No initial split, standalone Welcome editor or extra window. |
| Select Atlas or run Open Atlas | Activate the existing subtab wherever placed, creating the browser and obtaining fresh access only on first use. Switching back and forth keeps the live page. |
| Close, reorder, detach or regroup | Both subtabs are independent. Drag either to a split to see both at once; drag back to regroup. Remember order, selection, closures, placement and focus per window. |
| Open a project from Start Page | Preserve both pages. Add a normal project tile using existing placement; retain exact-match reuse, modifiers, remote and profile routing. |
| Direct file, folder, workspace, deep link or targeted notification | Preserve current routing. An intermediate empty host is not an invitation to seed the pair. |
| Restore previous session, reload, recover or reopen from history | Restore saved state instead of applying defaults. Load Atlas if selected in its group, including a detached Atlas pane; do not steal focus from another active tile. Never recreate a closed tab automatically. |
| File → Open Recent → Recently Closed Windows | List the last ten eligible closed windows locally across restarts, newest first. Show project names and close time. Include standalone project windows and Working Areas with projects, not empty starter windows. |
| Choose an entry | Reopen that window's project layout and terminal arrangement. Consume only on success, retain failed entries for retry. Clear Recently Opened also clears this history. Do not list windows already restored automatically. |

## Implementation sequence

| # | Phase | Status |
|---|---|---|
| 01 | [Project-independent surface groups and persistence](%5BCOMPLETED%5D_phase01_surface-groups.md) | done |
| 02 | [Live subtabs, docking and lazy Atlas](%5BCOMPLETED%5D_phase02_live-subtabs.md) | done |
| 03 | [Fresh-window startup and session restore](%5BCOMPLETED%5D_phase03_window-startup.md) | done |
| 04 | [Window and terminal snapshot capture](%5BCOMPLETED%5D_phase04_window-snapshots.md) | done |
| 05 | [Closed-window history and Open Recent](%5BCOMPLETED%5D_phase05_closed-history.md) | done |
| 06 | [Transactional reopen and terminal recovery](%5BCOMPLETED%5D_phase06_window-reopen.md) | done |

01 → 02 → 03 delivers startup. 04 depends on the persisted model in 01; 05 builds on 04. Integrate both paths in 06. Keep menu activation gated on the real reopen handler, never ship a dead menu item.

## Cross-phase constraints

- Source paths below refer to the prepared `vscode/src/vs/` tree relative to this repository. Product and test changes live in `patches/95-working-area-startup-history.patch` after the terminal and Ctrl+Tab layers, rather than rewriting the shared base patch 90. Check clean application with `scripts/test_patch_layering.py` after patch refresh; run the focused TypeScript tests against the prepared sources, not just patch text.
- Existing hosted surfaces depend on a real project renderer. The starter group must outlive removal of any project. Use the empty host workbench as its owner, distinct from project-owned surfaces. Prove this before building the full UI. No dummy folder, synthetic project in Recents, or relaxed renderer ownership checks.
- Window restore, manual closed-window history and normal recent projects are separate. A window close is not an app quit, a tile close, a transfer, or a renderer reload. History is an immutable local snapshot, not a pointer to a mutable workspace or backup. Keep platform hot exit and unsaved recovery authoritative.
- Recover terminal tabs, split order and sizes, names, active pane and working directories. Reconnect only verified available sessions; otherwise launch fresh ordinary shells. No extra scrollback archive, command replay, secret-bearing bootstrap URLs, cookies, environment dumps or promise to resurrect dead processes. Existing normal restart and agent-resume policies remain intact.
- Scope: custom desktop build, not web startup, arbitrary extension tab grouping, cross-window surface transfer, cloud history, named templates or a new release. No change to explicit project routing settings. Review before implementation; if a required host or extension capability is missing, identify the smallest compatible change before expanding scope.

## Related work and documentation

- [Working Area usage](../../usage.md) and [troubleshooting](../../troubleshooting.md) — update in phases 03 and 06.
- [Caller-aware routing](../%5BCOMPLETED%5D_2026-12-16_caller-aware-project-hub-routing/README.md), [split tree](../%5BCOMPLETED%5D_2026-12-16_flexible-split-tree-layout/README.md), [surface and terminal behavior](../%5BCOMPLETED%5D_2026-12-21_working-area-surfaces-popups-transfer-header-terminals/README.md). Preserve their routing, ownership and recovery behavior outside the new paths.
