# Phase 06 — Patch Sync, Build Verification, Docs & Project Hub Rollout

## Goal

Sync all verified `vscode/` changes back into `patches/90-project-multiplexer.patch`, update user documentation, run full proportionate verification + independent `completion_validator`, rebuild `VSCode-win32-x64`, verify remote server parity, and publish the new build to Project Hub for automatic desktop rollout.

## Codebase Anchors

- `patches/90-project-multiplexer.patch` — tracked patch file for all Project Multiplexer changes against upstream `vscode/`.
- `scripts/test_patch_layering.py` — patch layering & apply checks.
- `scripts/publish_hub_release.py` & `scripts/test_publish_hub_release.py` — conflict-guarded Project Hub release publisher & tests.
- `docs/usage.md` — Project Multiplexer usage section (update header actions / two-tier narrow header, tile-anchored notifications, terminal persistence & `multiplexer.terminalPersistence.resumeAgents`, transfer fallback).
- `docs/troubleshooting.md` — Remote-SSH server parity / `$beginTerminalTransfer` note if relevant.
- `VSCode-win32-x64/resources/app/product.json` — desktop build `commit` SHA for client/server parity check.

## Ordered Implementation Steps

1. **Sync `patches/90-project-multiplexer.patch`:**
   - Regenerate `patches/90-project-multiplexer.patch` cleanly from the `vscode/` diff (preserving existing patch layering conventions and confirming no stray/debug files are included).
   - Run `python scripts/test_patch_layering.py` and `python -m unittest discover -s scripts -v`.

2. **Update documentation:**
   - Update `docs/usage.md` to reflect:
     - Two-tier narrow header (`< 440px`) and simplified header controls (`Add`, `⋮` kebab menu, `Close`).
     - Tile-anchored notifications & broadened overlay elevation.
     - Remote transfer fallback when an SSH server lacks `$beginTerminalTransfer`.
     - Terminal persistence across VSCodium restarts and `multiplexer.terminalPersistence.resumeAgents` (`auto | prompt | off`).
   - Update `docs/troubleshooting.md` with a concise note on `$beginTerminalTransfer` remote-server parity if applicable.

3. **Build & run automated + changed-path verification:**
   - Run all added/modified unit test suites under `vscode/` (multiplexer, projectArea, terminal, workingAreaSurfaces, terminalAgentResume).
   - Rebuild `VSCode-win32-x64` desktop bundle cleanly.
   - Run targeted live smoke verification covering all 5 fixed areas (Project Hub & Atlas Working Area tiles + reload, left-tile update toast vs right sibling, transfer cancel/fallback without close veto, portrait 340px two-tier header + kebab menu, and close/restart terminal + agent resume).
   - Invoke native `completion_validator` with original task requirements, screenshots/decisions, diffs, and observed verification outputs; fix any demonstrated material gap and re-verify.

4. **Publish to Project Hub (`AGENTS.md` standard rollout rule):**
   - Check `phub release info vscodium --json` and verify `server_linux_x64` commit parity against `VSCode-win32-x64/resources/app/product.json`.
   - Dry-run packaging first:
     - `python scripts/publish_hub_release.py --package-win32-zip --auto-bump-patch --dry-run --skip-git-fetch`
   - Publish desktop release to Project Hub:
     - `python scripts/publish_hub_release.py --package-win32-zip --auto-bump-patch`
   - Report the published version, commit SHA, and whether `server_linux_x64` on `homeserver` also needs a rebuild/sync for lossless `$beginTerminalTransfer` (without claiming remote server deployment unless actually performed).

5. **Finalize plan lifecycle & commits:**
   - Commit verified changes explicitly (excluding ignored `_review/` and `assets/`).
   - Mark completed phase files and the plan directory `[COMPLETED]_` per `agent-plans` §4 and sync project state.

## Caveats & Edge Cases

- **Do not include unrelated untracked files or other sessions' edits:** Check `git status` immediately before staging in both repo root and `vscode/`.
- **Do not recommend manual local directory swaps** (`_review/swap-multiplexer-install.ps1`) as the rollout path — always publish via `scripts/publish_hub_release.py` per `AGENTS.md`.
- **Commit parity guard:** If the desktop rebuild updates `product.json` `commit` (or if `homeserver` is behind the current commit), note explicitly whether `server_linux_x64` needs to be rebuilt/published on the Linux build host so `vscodium_sync.py` can update `homeserver`.

## Potential Gaps & Pitfalls (with Recommendations)

- **Pitfall 1 — Editing `vscode/` without refreshing `patches/90-project-multiplexer.patch`:**
  - *Recommendation:* Treat `git diff` in `vscode/` vs `patches/90-project-multiplexer.patch` + `test_patch_layering.py` as a mandatory gate in Step 1 before publishing.
- **Pitfall 2 — Packaged Electron runtime differs from dev run (e.g., CSS bundling, `ws` / native modules, CSP):**
  - *Recommendation:* Always run the final smoke check against the rebuilt `VSCode-win32-x64` output before running `publish_hub_release.py`.

## Planned Verification Checks

- `python -m unittest discover -s scripts -v`
- `python scripts/test_patch_layering.py`
- Targeted VS Code mocha test runs for all modified/added multiplexer, projectArea, and terminal test suites.
- `python scripts/publish_hub_release.py --package-win32-zip --auto-bump-patch --dry-run --skip-git-fetch` followed by live publish.
- Independent native `completion_validator` check against all 5 user problem areas + Screenshot 1–3 evidence + look-page pick `two-tier-narrow`.
