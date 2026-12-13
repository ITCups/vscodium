# Phase 06: Patch Sync, Local Rebuilds, Persisted Report, Dashboards & Surgical `checklist-page`

## Context & Goal

Consolidate all verified fixes and reusable tests across `vscodium`, `project-hub`, and `hub-notifier`; regenerate and layer-verify patches; rebuild affected local binaries/packages; persist a validated `project-testing` audit report; generate a `look-page` visual dashboard and a short surgical `checklist-page` for physical-OS-only checks; and prepare swap readiness for `VSCodium Insiders - Multiplexer` without touching running owner windows.

## Scope & Non-Goals

- **In scope:**
  - `vscodium`: regenerate `patches/90-project-multiplexer.patch` (and `91-vscodium-internal-links.patch` if touched), verify reverse-check + forward-apply layering over upstream `00-*.patch`, update `docs/usage.md` to document `multiplexer.openFoldersInWorkingArea`, run full `npm run compile-client`, rebuild `VSCode-win32-x64` via private-desktop `vscode-win32-x64-min-packing` + rebuild companion VSIX in `assets/`, and verify packaged bundle strings + isolated packaged CLI/VSIX smoke.
  - `project-hub` (`phub path project-hub`): if modified, update `CHANGELOG.md` (if required), run full tests, and rebuild local VSIX artifact (do not publish remotely or overwrite running editor's installed extension without owner confirmation).
  - `hub-notifier` (`phub path hub-notifier`): if modified, update `CHANGELOG.md` (if required), run `flutter test`, and rebuild local Windows release artifact (do not swap running Notifier or publish remotely without owner confirmation).
  - Commit verified changes cleanly in each modified repository (explicit file staging, checking `git status` first, zero scratch files).
  - Persist `docs/audits/YYYY-MM-DD_project-testing.md` (avoiding same-day collisions with `-2` if needed) containing all `F-NNN` findings, test matrix verdicts, live-system remote cleanup proof, exact Quadrant 4 terminal-drag behavioral table, and Testability Gap Log; validate with `project-testing/scripts/validate_test_report.py`.
  - Generate an interactive `look-page` report dashboard under `_review/` and a short surgical `checklist-page` covering ONLY physical-OS-only checks:
    1. Physical Win32 mouse drag of standalone status-bar `Project` handle across visible windows into Working Area;
    2. Physical Win32 mouse drag of terminal tab (own center, 48px edge, cross-project center reject, cross-window);
    3. Native Windows foreground focus retention on Project Hub Ctrl-click (`focus:'preserve'`) and Hub Notifier / `EditorRouting` real OS focus handoff;
    4. Visual layout, drag-preview alignment, and tile header readability.
  - Run independent `completion_validator` check against original user requirements and observed results.
  - Stage install-swap readiness summary for `VSCodium Insiders - Multiplexer` (referencing `_review/swap-multiplexer-install.ps1` / hashes) and **pause for explicit owner confirmation** before closing or swapping any running desktop app.
- **Out of scope:** Closing/restarting the owner's running VSCodium or Hub Notifier apps, publishing releases to Project Hub / Release Store, or deleting historical `_review/` evidence.

## Codebase Anchors

- `patches/90-project-multiplexer.patch` and `patches/91-vscodium-internal-links.patch`
- `docs/usage.md` — Project Multiplexer documentation section (add `multiplexer.openFoldersInWorkingArea` docs).
- `docs/audits/2026-12-13_project-testing.md` — prior report schema & validation reference.
- `_review/working-area-integration-smoke/package-launch.py` — private-desktop `vscode-win32-x64-min-packing` packager (`installedApplicationModified: false`, `protocolCommandUnchanged: true`).
- `_review/swap-multiplexer-install.ps1` & `_review/multiplexer-swap-receipt.json` — swap readiness pattern (do not execute swap automatically).
- `dev/custom-server-support/distribute.py` — companion VSIX builder & unit tests.
- `scripts/publish_hub_release.py` & `scripts/test_publish_hub_release.py` — offline `--dry-run` sanity check.
- Skills used in this phase: `project-testing` (`validate_test_report.py`), `look-page` (`build_report_page.py`), `checklist-page`, `changelog`, `agent-tracker` (`project-state-sync.md`).

## Caveats & Edge Cases

- **Long-running build commands:** `vscode-win32-x64-min-packing` (~3 min) and Flutter Windows release build (~2–4 min) must be wrapped via `agent-tracker` / `wrap.py` and run with appropriate `NotificationTimeoutSeconds` (`600`–`1200`).
- **Patch layering verification:** Before committing `patches/90-project-multiplexer.patch`, verify BOTH `git -C vscode apply --reverse --check ..\patches\91-vscodium-internal-links.patch ..\patches\90-project-multiplexer.patch` AND forward-apply from pristine upstream `HEAD` + `00-*` patches -> `90` -> `91` so future upstream merges stay clean.
- **Redaction & secret hygiene:** Never write real machine keys, bearer tokens, or credentials into `docs/audits/`, `_review/`, or chat; redact with `<redacted>` and reference source paths only.
- **Honest verdict classification:** Every physical-OS check deferred to `checklist-page` must be classified honestly (`inconclusive` / human-verified pending) in the persisted report until the owner runs the checklist — never marked `pass` from hidden DOM events.
- **Installed app safety:** Confirm `installedApplicationModified: false` and `protocolCommandUnchanged: true` after repackaging `VSCode-win32-x64`.

## Potential Gaps & Pitfalls (with Recommendations)

1. **Pitfall: Dirty `vscode/` submodule/nested repo files leaking into `patches/90-project-multiplexer.patch`.**
   - Unrelated upstream build artifacts or test outputs inside `vscode/` could pollute the patch diff if `git diff` is run blindly.
   - **Recommendation:** Diff only explicitly tracked/scoped multiplexer file paths when regenerating `patches/90-project-multiplexer.patch`, then run reverse-check and forward-apply layering verification.
2. **Pitfall: Overly bloated manual `checklist-page`.**
   - Dumping 40 automated checks into a manual checklist wastes the user's time.
   - **Recommendation:** Limit `checklist-page` strictly to 6–10 crisp, high-signal physical-OS-only checks (physical mouse drags, real OS foreground focus, visual drag-preview/header rendering) with clear Pass/Fail/Skip criteria.
3. **Pitfall: Forgetting `project-state-sync` after committing plan completion and persisted audit report.**
   - `agent-plans` and `project-testing` require syncing tracked docs with `agent-tracker/references/project-state-sync.md` after updating plans/audits.
   - **Recommendation:** Rename completed phase files and plan directory (`[COMPLETED]_...`) in the final transition, run `validate_test_report.py`, sync project state, and finish with independent `completion_validator` review.

## Ordered Implementation Steps

1. Re-export and layer-verify `patches/90-project-multiplexer.patch` (and `91` if changed); update `docs/usage.md` for `multiplexer.openFoldersInWorkingArea` and any changed behavior.
2. Run final full Tier-1 regression pass across `vscodium` (Node + real Electron main + real Electron renderer + `scripts/` + `dev/custom-server-support/`), `project-hub`, and `hub-notifier`.
3. Rebuild local artifacts:
   - `vscodium`: `npm run compile-client` + private-desktop `vscode-win32-x64-min-packing` + companion VSIX (`assets/`) + isolated packaged CLI/VSIX smoke;
   - `project-hub`: rebuild VSIX (if modified);
   - `hub-notifier`: rebuild Windows release (if modified).
4. Write and validate `docs/audits/YYYY-MM-DD_project-testing.md` (`validate_test_report.py`), generate the `look-page` visual dashboard under `_review/`, and generate the surgical `checklist-page` for physical-OS checks.
5. Commit verified tracked changes in each modified repository (`vscodium`, and `project-hub`/`hub-notifier` if edited), keeping `_review/` artifacts git-ignored.
6. Run independent `completion_validator` check against the original request and observed evidence; repair any material gap.
7. Report exact swap-readiness details (built paths, SHA-256 hashes, backup/rollback plan) and pause for owner confirmation before swapping installed `VSCodium Insiders - Multiplexer` (or `Hub Notifier`).

## Verification Checks

- `git -C vscode apply --reverse --check` + forward-apply layering check exits `0`.
- `vscode-win32-x64-min-packing` exits `0` with `installedApplicationModified: false` and `protocolCommandUnchanged: true`; isolated packaged smoke passes.
- `project-testing/scripts/validate_test_report.py <report-path>` exits `0`.
- `look-page` dashboard and `checklist-page` render cleanly and links resolve.
- Independent `completion_validator` reports no unresolved material gaps.
