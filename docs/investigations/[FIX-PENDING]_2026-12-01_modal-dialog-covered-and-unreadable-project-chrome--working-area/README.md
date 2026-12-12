# Working-area modal occlusion and unreadable chrome

- **Started:** 2026-12-01
- **Status:** fix-pending — fix installed and isolated checks passed; owner acceptance in the corrected build is pending. Existing older Multiplexer windows remain open and unchanged.
- **Affected:** working-area build installed from commit `38d3d53`; existing owner windows must remain open and unfocused by agent actions.
- **Evidence:** owner image `local://pasted-image-2b366a55ababa472.png` (1811×751 original). A trust dialog is covered by the right native tile, tile-header text is near-black on dark gray, and raw white Project buttons are clipped/duplicated in window/tile chrome.
- **Prior verification gap:** earlier hidden behavior checks disabled workspace trust and did not verify native modal composition or themed chrome. They did not cover this user-visible path.
- **Safety:** source edits and task-owned unswitched-private-desktop fixtures only. Do not reload, close, focus or overwrite a running owner installation. Ask before any update requiring owner windows closed.
- **Initial source evidence:** native layout restacks inactive tile WebContentsViews and promoted surfaces above the full-window active renderer; no workbench modal coordination. Tile chrome is appended to document.body outside its workbench theme root; Project handles use an unstyled fixed-position body button.
- **Bounded next experiment:** two real projects with trust enabled; trigger the actual terminal trust dialog, inspect native stacking/visibility and capture rendered UI before/after Cancel; inspect resolved header colors/font and project-handle geometry. Preserve normal tiling afterward. No trust bypass or fabricated compositor proof.

## Files

| Record | Purpose |
|---|---|
| [Modal findings](findings-01_modal-stacking.md) | Native overlay ownership, lifecycle and evidence |
| [Chrome findings](findings-02_theme-and-project-handles.md) | Theme scope, handles and header geometry |
| [Fix and rollout](fix.md) | Source changes, checks and installation state |
| `vscode/src/vs/platform/multiplexer/electron-main/multiplexerWindow.ts` | Native sibling view stacking |
| `vscode/src/vs/workbench/electron-browser/multiplexer/tileWorkbenchLayout.ts` | Renderer presentation/overlay integration |
| `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.contribution.ts` | Tile header creation |
| `vscode/src/vs/workbench/electron-browser/multiplexer/projectCombination.contribution.ts` | Ordinary-project draggable handle |
| `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.css` | Tile theme and controls |
| `artifacts/isolated-ui-result.json` | Real trust/Quick Pick, theme and native lifecycle acceptance |
| `artifacts/isolated-ui-cleanup.json` | Normal exit 0 and private-desktop cleanup |
| `artifacts/installed-fix.json` | Installed critical hashes, preserved data and exact rollback directory |
| `artifacts/installed-smoke-result.json` | Installed packaged build: five-project/terminal workflow |
| `artifacts/installed-smoke-cleanup.json` | Installed smoke exits 0 without protocol changes |

## Attempt ledger

| Approach / assumption | Distinguishing observation | Result | Next gate |
|---|---|---|---|
| 1: native sibling views cover an active workbench modal; body-mounted chrome lacks theme variables | Owner screenshot plus bounded source trace | User-visible failure established; source supports the implicated stacking/theme boundaries, not yet a runtime causal proof | Fix those boundaries, then real trust-enabled native visual/geometry checks |
| 2: integrated native reservation and theme-root fixes | Compiled output produced; isolated real terminal trust prompt hides the sibling and expands its owner to 1200×800; foreground resolves to rgb(191,191,191), header to rgb(25,26,27), label remains 96px | Native ownership and theme checks pass; first DOM probe incorrectly selected native button tags, then corrected role-button probe sampled a stale 276px renderer viewport immediately after native resize | Await renderer resize acknowledgment before hit-testing; no causal-model conclusion from invalid instrumentation |
| 3: native bounds alone imply a resized renderer | `611aaf36` retains the compact renderer viewport for 60 seconds despite full native bounds; cleanup confirms hidden private windows, closed Job, unchanged protocol | Contradiction: native geometry is not renderer/compositor proof. Waiting alone does not resolve it; earlier stale-frame explanation is insufficient | One focused boundary experiment: disable background throttling and capture hidden renderer with stayHidden/stayAwake, record viewport and pixels before hit-test. If still compact, trace native-to-Chromium sizing rather than repeat timing changes |
| 4: a fully hidden native window suppresses Chromium resize/compositing | `38773085` capture rejects UnknownVizError. Show only the task-owned host without activation on its unique unswitched Win32 desktop (`a01c9ccf`): renderer becomes 1200×800, actual trust Cancel is fully visible/hittable, dismissal restores native bounds; captured PNG shows unobscured trust dialog | Distinguishes fixture visibility from product geometry; direct forced app.exit causes shutdown fast-fail, so preserve it as a failed process receipt, not a clean pass | Natural application quit and final integrated acceptance |
| 5: final integrated overlays and chrome | `e5b88d7d`: native overlay regression suite zero failures; real trust dialog, Cancel restore, real Quick Pick restore, dark/light/high-contrast theme checks all pass; actual PNGs inspected. Normal quit exits 0, private desktop never switched, Job closed, protocol unchanged | Consumer-visible renderer proof plus native view visibility/order/bounds; not a physical-desktop compositor, pointer or IME proof. All owner windows untouched | Independent source review and packaged-build receipt; owner-safe installation decision |
| Infrastructure: fresh fixture copy exhausted R: | Incomplete `4963eb76` copy failed ENOSPC; removed only its partial app plus redundant prior task-owned `0a1c3c06` frozen app after confirming closed Job; retained receipts/logs/manifests and latest prior build | No product-causal conclusion; source and installed apps unchanged by cleanup | Fresh final fixture copy succeeded |
