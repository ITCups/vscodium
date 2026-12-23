# Audit: Working Area starter pages after chrome fixes

- **Date:** 2026-12-23
- **Scope:** Packaged Windows x64 desktop, Project Hub, live Atlas and two local projects
- **Commit:** `bebeed38a2` plus patch 96; embedded VS Code commit `e646868227c3e3a9e3f24277c8c7220be42c0be7`
- **Domains:** testing
- **Status:** resolved
- **Assessment:** completed
- **Assessment-scope:** scoped
- **Started:** 2026-12-23T07:18:13Z
- **Completed:** 2026-12-23T07:24:40Z
- **Verification:** exercised
- **Depth:** deep
- **Verification-limits:** Isolated Win32 desktops, GPU disabled, renderer-targeted Playwright input and native PrintWindow captures. Not a physical pointer, screen reader or installed-profile test. No remote project changes.

## Executive Summary

All five [original findings](2026-12-23_project-testing.md) passed their targeted retests. All 32 dropdowns were visible across native pane boundaries. Explorer followed the last selected project while either starter had focus. No new confirmed defect in the requested flows.

## Findings Summary

No new confirmed findings. IDs below refer to the original audit, not new issues.

## Findings

- F-001: File, Edit, Selection, View, Go, Run, Terminal and Help opened and dismissed in each layout and focus combination. View → Explorer reopened the project tree.
- F-002: + Project displayed a focused input, filtered eight characters to one result and dismissed with Escape in all four cases. Also exercised before opening a project. Used Hub Workstation actions, not a stale recent path, to open both projects.
- F-003: Switching project ownership in both directions gave the compact menubar zero width. The machine label, not a menu button, received the header hit test. Native captures show unobstructed labels.
- F-004: Each Explorer toggle went from 300 px to zero and back to 300 px with VSCODIUM present. Verified file names and editor text, then opened agent-scripts/INDEX.md from its own Explorer and switched back.
- F-005: Alt+Right moved the focused Hub tab from position 0 to 1 without losing button focus. Left reached Atlas; Enter activated it. Delete closed Atlas in the light profile; both Atlas targets disappeared and Hub search still worked.

## Surface Coverage & Inventory

| Surface | Type | Status | Reason / Evidence |
|---|---|---|---|
| Cold start and no-project controls | desktop | tested | Hub first; Terminal and picker visible, dismissal restored Hub |
| Project Hub | extension | tested | Filter, clear, open two local projects |
| Atlas | embedded web | tested | Live graph, camera, Escape, unsigned recovery surface |
| Combined and split starters | desktop | tested | Split, merge, reorder, activate and close |
| Menus and Explorer | desktop | tested | Native composites, menu command, file contents and project switches |
| Physical drag, restart restore and SSH | system | skipped | Outside targeted regression; isolated renderer input cannot prove physical drag |

## Test Matrix & Verdicts

| ID | Surface | Theme | Oracle | Verdict | Evidence / Notes |
|---|---|---|---|---|---|
| T01 | Combined Hub | dark | 8 menus, picker and file | PASS | hub-group; build.sh |
| T02 | Combined Atlas | dark | 8 menus, picker and file | PASS | atlas-group; publish_hub_release.py |
| T03 | Split Hub | dark | 8 menus, picker and file | PASS | hub-split; test_publish_hub_release.py |
| T04 | Split Atlas | dark | 8 menus, picker and file | PASS | atlas-split; test_patch_layering.py |
| T05 | Two projects | dark | No duplicate menu; correct Explorer | PASS | two-projects-hub, two-projects-atlas, two-combined |
| T06 | Starter keyboard | dark/light | Focus survives reorder; close leaves usable Hub | PASS | after-keys; filter and clear after close |
| T07 | Cold start | dark/light | Hub available without eager Atlas load | PASS | host-terminal and host-picker on dark |
| T08 | Missing sign-in | 200% | Retry surface and return to Hub | PASS | zoom-retry and zoom-hub; no claim of sign-in success |

## Combinatorial & Probe Evidence

`pairwise_matrix.py` strength 2: ran 6/6 cases covering 16/16 factor pairs. At 1440 px tested dark Hub/light Atlas; at 960 dark Atlas/light Hub; at 640 dark Hub/light Atlas. An 18-character filter reduced Hub text to 586 or 137 characters; clearing restored over 8,000. Atlas camera text expanded and returned (97→257→97, 97→206→97 and 136→245→136). No console, page or network failures recorded during these cases.

`ui_invariant_probe.js` flagged occlusion, overlap, zero-size controls, accessible names, contrast and clipping, including underlying controls while menus were open and a sticky region on the wide light wrapper. Native inspection and direct interaction verified the requested controls. The generic signals are not an accessibility pass or proof of cross-window occlusion.

## Usability & Ergonomics Analysis

Before a project exists, the starter panes temporarily disappear while the host menu or picker is open and return on dismissal. With a project open the dropdown overlays the visible panes. Narrow split layouts wrap project controls; merging provides more editor space.

## Testability Gaps

DOM hit tests alone cannot establish native stacking. PrintWindow captures complement targeted input but do not prove OS-level pointer routing. No physical drag, GPU-on or screen reader verdict.

## Human Review & Artifacts

Local evidence in `_review/start-5750-fixed/`: four menu collages and individual menu captures, `combined-*-picker.png`, `split-*-picker.png`, matching file captures and the two-project views above. Compared the compact labels against the reported overlapping File–Help row. Temporary authenticated profiles were removed after exit. Images remain local, not in source control.
