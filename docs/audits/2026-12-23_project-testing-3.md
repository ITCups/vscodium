# Audit: Working Area mouse closes and window recovery

- **Date:** 2026-12-23
- **Scope:** Windows x64 desktop; project headers, terminal and file tabs, Open Recent menu and picker
- **Commit:** `2d5b864f6b` plus patch 97; embedded commit `e646868227c3e3a9e3f24277c8c7220be42c0be7`
- **Domains:** testing
- **Status:** resolved
- **Assessment:** completed
- **Assessment-scope:** scoped
- **Started:** 2026-12-23T07:29:00Z
- **Completed:** 2026-12-23T08:01:47Z
- **Verification:** exercised
- **Depth:** deep
- **Verification-limits:** Isolated Win32 desktops with GPU disabled and disposable project folders. Mouse messages posted to the top-level HWND, not hardware input. Playwright drove history controls and inspected renderers. No unsaved user files, running user shells, SSH or installed-profile testing.

## Executive Summary

Reproduced missing clicks on the previous build. All 52 intended closes on the final package removed exactly the target, with no second clicks. Three release-outside gestures preserved their targets. A persisted six-project Working Area and standalone window reopened independently.

## Findings Summary

No unresolved defects in the requested flows. An unrelated terminal status glyph test remains red.

## Findings

- On the previous package, a terminal close received down and up without a click. A 350 ms press on compact project 05 produced pointerup on a different button; the original was disconnected. Header and terminal refreshes now wait through native click dispatch. File tabs already retained button identity.
- A wide third-level preview covered the neighboring history row when neither side fit. On the final package the submenu started at x=946 in a 1440 px viewport rather than x=377, leaving both labels accessible. Direct hover between groups and selection succeeded.

## Surface Coverage & Inventory

| Surface | Type | Status | Reason / Evidence |
|---|---|---|---|
| Six simultaneous local projects | desktop | tested | Nine fixture folders, 18 files each; six selected via + Project |
| Files and terminal strips | desktop | tested | Real editors and cmd sessions; 16 tabs in the first round and 12 in the rapid round |
| Menu and Ctrl+R | desktop | tested | Mixed history after restart, search by sixth project, both restore paths |
| Hardware pointer, SSH and unsaved buffers | system | skipped | Avoid interfering with the owner and live data |

## Test Matrix & Verdicts

| ID | Surface | Theme | Oracle | Verdict | Evidence / Notes |
|---|---|---|---|---|---|
| T01 | File tabs | dark | Ordered survivors by filename | PASS | 14 normal and 10 rapid closes |
| T02 | Terminal tabs | dark | Ordered survivors by session ID, not identical cmd labels | PASS | 14 normal and 10 rapid closes |
| T03 | Project headers | dark | Only target renderer closes after reflow | PASS | Closed 05, 04, 01, 06; 02 and 03 remained |
| T04 | Cancellation | dark | Press then release 45 px below target | PASS | No file, terminal or project lost |
| T05 | Mixed recents | dark | Separate groups survive clean exit and restart | PASS | Restored standalone 08 from menu; 09 remained |
| T06 | Working Area | dark | Search ClickLab-07 and reopen from picker | PASS | Recovered 02–07 and note-01 through note-04 in 03; consumed only chosen entry |
| T07 | Retention | unit | Standalone churn does not evict one-project area | PASS | Reloaded snapshot after eleven newer standalone closes |

## Combinatorial & Probe Evidence

`pairwise_matrix.py` strength 2 generated nine cases covering 21/21 pairs. Ran all 18 combinations of file/terminal × first/last/middle × 40/220/350 ms holds, plus additional holds and 25 ms rapid presses. Used WM_MOUSEMOVE, WM_LBUTTONDOWN and WM_LBUTTONUP on the application window. Scrolled overflow targets into view, checked their hit points, compared survivors and recorded pointerdown, pointerup and click identity. No retry on a missed click. Project holds ranged from 45 to 350 ms.

`ui_invariant_probe.js` flagged generic accessible-name, occlusion, overlap and zero-size signals. These were not taken as evidence of lost clicks: all targeted file and terminal clicks reached the same connected control and changed the expected item set. No blanket accessibility verdict.

## Usability & Ergonomics Analysis

The menu bounds long previews and reports omitted counts. Ctrl+R displays the time and additional names on a second line. Searching for the sixth project matched both its ordinary folder and the saved group. The two independent lists retain ten entries each per profile.

## Testability Gaps

Native messages exercise Electron routing but not physical device drivers. Typecheck, packaging, four patch checks, seven main tests and 30 renderer checks passed. One pre-existing renderer assertion expected a clock for waiting_bg; the unchanged attention mapping returns a dotted circle. No glyph behavior or assertion changed.

## Human Review & Artifacts

Local `_review/mouse-5750/` contains the matrix, native captures and cropped views including `final-picker.png`, `accepted-menu.png`, `consumed.png` and `accepted-projects.png`. The menu crop stops short of the viewport edge; the full submenu width was measured at 494 px. Isolated desktops exited before publication.
