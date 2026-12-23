# Audit: Working Area starter pages, menus and Explorer

- **Date:** 2026-12-23
- **Scope:** Installed Windows Multiplexer 1.143.17978, Project Hub extension 0.20.0, authenticated Atlas, local projects
- **Commit:** `3aa4e7b` (master; checkout reference, not a claim of bundle identity)
- **Domains:** testing
- **Status:** open
- **Assessment:** completed
- **Assessment-scope:** scoped
- **Started:** 2026-12-23T06:41:35Z
- **Completed:** 2026-12-23T06:59:06Z
- **Verification:** exercised
- **Depth:** deep
- **Verification-limits:** Private Win32 desktops with fresh profiles, GPU disabled. Playwright input targeted renderers, not a physical mouse. Native PrintWindow captures establish cross-view visibility. No live data edits, SSH, restart recovery, 200% zoom or physical drag validation. Not a full accessibility audit.

## Executive Summary

The installed version matched Project Hub release info. Both apps responded to input, but their native panes covered workbench menus and the project picker. Focusing a starter page exposed an empty Explorer and duplicate menus over inactive project headers. Selecting the project again restored file access. No fix applied.

## Findings Summary

| ID | Domain | Severity | Confidence | Urgency | Status | Summary | Promoted-to |
|---|---|---|---|---|---|---|---|
| F-001 | testing | high | confirmed | high | open | Dropdowns disappear behind starter panes | — |
| F-002 | testing | high | confirmed | high | open | Add Project picker covered | — |
| F-003 | testing | high | confirmed | high | open | Compact menus cover project headers | — |
| F-004 | testing | medium | confirmed | high | open | Explorer loses the project context | — |
| F-005 | testing | medium | confirmed | normal | open | Reordering drops keyboard focus | — |

## Findings

### F-001 — Native starter panes cover top menus
- **Domain:** testing
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** open
- **Location:** `patches/94-working-area-ctrl-tab.patch:2294-2298`
- **Promoted-to:** None
- **Evidence:** Open both pages and a project. With Explorer visible, click File through Help in each of four layout/selection combinations. All 32 dropdowns opened in DOM but were clipped at x=348 or completely covered in native captures. Terminal spanned x=291–626; Help began at 355. With Explorer hidden the boundary moved to x=48. See menu sheets below.
- **Impact:** Menu commands and shortcuts become unreadable. The existing single-renderer CSS test passes despite this failure.
- **Recommendation:** Test overlay ordering across native sibling views, including starter-only hosts, rather than only the workbench DOM.

### F-002 — Add Project picker is hidden
- **Domain:** testing
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** open
- **Location:** `patches/95-working-area-startup-history.patch:3955`
- **Promoted-to:** None
- **Evidence:** Click + Project on split Hub or combined Atlas. The host quick input measured 602 × 386 at (492, 6), but the native window showed at most its title above the tiles. See `covered-picker.png` and `combined-picker.png`.
- **Impact:** Recent folders and Browse are not visible; the Hub Workstation button still opens local projects.
- **Recommendation:** Present the picker above all hosted panes and return focus on dismissal.

### F-003 — Duplicate File–Help row over inactive project labels
- **Domain:** testing
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** open
- **Location:** `patches/90-project-multiplexer.patch:32498` (menu handling; exact CSS origin not isolated)
- **Promoted-to:** None
- **Evidence:** Open two local projects, then select Hub. Both 412 px compact project tiles painted a second menu over their labels, matching the reported screenshot. Their menubar computed hidden but its buttons computed visible with pointer-events auto. At (75,16), menu title and button preceded the machine capsule in elementsFromPoint. Refocusing one project removed its duplicate; the other retained it.
- **Impact:** Labels are obscured and header clicks can target menu buttons.
- **Recommendation:** Exclude compact titlebar descendants from paint and hit-testing; retain one host menu.

### F-004 — Explorer shows No Folder Opened beside live project editors
- **Domain:** testing
- **Severity:** medium
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** open
- **Location:** `docs/usage.md:81-83`
- **Promoted-to:** None
- **Evidence:** Open a project via Hub, open a file from Explorer, select Hub or Atlas, then open Explorer. The starter host showed zero project rows while the visible vscodium editor retained 32 in its own workbench. Reproduced combined and split. Refocusing the editor and opening Explorer restored files.
- **Impact:** The left navigation suggests the workspace was lost. Files were not lost.
- **Recommendation:** Keep Explorer bound to the last project or offer an explicit project selector when a page is active.

### F-005 — Alt+Arrow loses tab focus
- **Domain:** testing
- **Severity:** medium
- **Confidence:** confirmed
- **Urgency:** normal
- **Status:** open
- **Location:** `patches/95-working-area-startup-history.patch:3563-3575`
- **Promoted-to:** None
- **Evidence:** Focus Project Hub, press Alt+Right. Order changed to Atlas, Hub; activeElement became BODY. The next Left did not focus Atlas. Ordinary Left then Enter worked before reorder.
- **Impact:** Consecutive keyboard navigation stops after a move.
- **Recommendation:** Restore focus to the moved tab after rebuilding the strip.

## Surface Coverage & Inventory

| Surface | Type | Status | Reason / Evidence |
|---|---|---|---|
| Cold start and lazy Atlas | Desktop | tested | Hub selected; no Atlas browser before selection |
| Hub search, clear, local open | Webview | tested | Filter changed results; Workstation opened projects |
| Signed-in Atlas | Browser | tested | Embedded route, live map, Camera and Escape |
| Unsigned Atlas | Auth | blocked | External sign-in pending beyond 30 s; no manual authorization completed |
| Tab switching, split, merge, reorder, close | Desktop | tested | Rapid switch, Arrow/Enter, Alt+Right, Delete, split and regroup |
| Pointer drag and session restore | Desktop | skipped | Separate movement and persistence paths outside requested launch/navigation flows |
| File, Edit, Selection, View, Go, Run, Terminal, Help | Menus | tested | Native crops across both layouts and active pages |
| + Project and project headers | Desktop | tested | F-002 and F-003; hidden picker not submitted |
| Explorer, folders, file editors | Desktop | tested | Two projects, root and nested files; F-004 |

## Test Matrix & Verdicts

| ID | Surface | Theme | Oracle | Verdict | Evidence / Notes |
|---|---|---|---|---|---|
| T1 | Startup | Functional | Lazy Atlas, interactive Hub | pass | Webview search changed content |
| T2 | Atlas | Functional | Camera opens and Escape dismisses | pass | Text lengths 95→255→95, 97→257→97, 138→298→138 |
| T3 | Switching | Reliability | Survive rapid return, split, merge and close | pass | Search remained usable; Delete removed Atlas target |
| T4 | Menus | Visibility | Dropdown fully visible | fail | F-001, 32/32 clipped or hidden |
| T5 | Add Project | Visibility | Choices visible | fail | F-002 |
| T6 | Project opening | Functional | Preserve both pages | pass | Workstation opened vscodium split and agent-scripts combined |
| T7 | Explorer | Navigation | Files available with page selected | fail | F-004; opened build.sh, scripts/publish_hub_release.py, scripts/test_publish_hub_release.py, scripts/test_patch_layering.py and agent-scripts INDEX.md with project focused |
| T8 | Headers and keyboard | Input | No intercepted labels or lost focus | fail | F-003, F-005 |
| T9 | Hub Enter | Routing | Open search result | inconclusive | Enter after reconnect did not open a tile; explicit Workstation click succeeded |

## Combinatorial & Probe Evidence

`pairwise_matrix.py` strength 2: outer width 1440/960/640 × dark/light × Hub/Atlas. Executed 6/6 rows covering 16/16 pairs: 1440 dark Hub/light Atlas, 960 dark Atlas/light Hub, 640 dark Hub/light Atlas. Actual page widths 1376/896/576; Atlas content 1370/890/570. Project Playwright via Electron CDP and `ui_invariant_probe.js` on matrix viewports, starter wrappers and content, plus split and project samples. No console, page or failed request events during matrix loops; separate startup logs included browser screenshot capture errors. Probe flagged sticky occlusion at wide sizes despite successful search/Camera, small controls, contrast and clipping warnings; these are not independent proof of native occlusion. Narrow split at 640 squeezed Atlas controls and Hub filters. Additional exhaustive 2 layouts × 2 active pages × 8 menus, plus project-focused split. No live fault injection or load testing. Existing menu test passed with installed headless Chrome after bundled Chromium was unavailable.

## Usability & Ergonomics Analysis

A returning user can search, choose Workstation and open a file. Selecting a page then makes Explorer contradict the still-visible editor. Focus the editor and reopen Explorer to recover. Visibility, consistency, keyboard control and recovery failed; compact labels and target sizes warrant review. No formal WCAG conformance claim.

## Testability Gaps

Renderer input bypasses native dispatch. Use real desktop pointer tests for physical hit delivery and drag. External sign-in needs human confirmation; authenticated coverage used only the approved encrypted Atlas record and required Windows metadata. Private desktop jobs were bounded and ended by launcher timeout or explicit stop (124/259), not clean-exit tests. All three temporary profiles were removed. No user windows restarted.

## Human Review & Artifacts

Local-only captures in `_review/start-5750/`: `combined-hub-menus.png`, `combined-atlas-menus.png`, `split-hub-menus.png`, `split-atlas-menus.png`, `menus.png` (project active), `combined-two-projects.png`, `split-hub.png`, `split-file.png`, `second-project.png`, `combined-picker.png`, `covered-picker.png`. Screenshots are not bundled in Git. The earlier single-project investigation is not proof of sibling-view coverage.
