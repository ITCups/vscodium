# Phase 05 — Patch Sync, Documentation, Cross-Repo Verification & Rollout

## Goal & Scope

Bring `vscodium`'s patch queue, documentation, unit tests, and published desktop build into full sync, and verify end-to-end compatibility across `agent-tracker`, `project-hub`, and `vscodium`.

## Files Touched

- `patches/90-project-multiplexer.patch` (`vscodium` — refreshed from `vscode/` git diff)
- `docs/usage.md` (`vscodium` — document `multiplexer.machineTint.*`, segmented machine/project capsules, tags, and Atlas/Project Hub sync)
- `CHANGELOG.md` *(in `agent-tracker` and `project-hub` if modified, per `changelog` skill)*
- `docs/plans/2026-12-19_working-area-machine-tint/` *(lifecycle renames on completion)*

## Codebase Anchors

- **Multiplexer patch:** `patches/90-project-multiplexer.patch` (contains all Working Area changes against `vscode/`).
- **Usage documentation:** `docs/usage.md` (`#project-multiplexer` section, lines 80–148).
- **Project Hub release publisher:** `scripts/publish_hub_release.py` and `scripts/test_publish_hub_release.py` (standard rollout rule in `AGENTS.md`: `python scripts/publish_hub_release.py --package-win32-zip --auto-bump-patch`).
- **Project Hub extension packaging:** `project-hub/vscode/package.json` (`npm run package` -> `project-hub.vsix`).

## Ordered Implementation Steps

1. **Refresh `patches/90-project-multiplexer.patch` in `vscodium`:**
   - Ensure all new and edited files under `vscode/src/vs/platform/multiplexer/` and `vscode/src/vs/workbench/electron-browser/multiplexer/` and `vscode/src/vs/workbench/contrib/projectArea/` are staged/diffed cleanly into `patches/90-project-multiplexer.patch`.
   - Dry-run patch cleanliness check (`git apply --check` against clean base or verify zero stray hunks).
2. **Update `docs/usage.md` in `vscodium`:**
   - Document under `#project-multiplexer`:
     - Segmented `[machine | project]` tile header capsule, icon-first project tag chips, and subtle graded bar tinting (tile header + Project Area utility/file/terminal tab bars).
     - Application-scoped settings `multiplexer.machineTint.enabled`, `syncSource` (`"agentTrackerAtlas"` / `"projectHub"` / `"off"`), `strength` (`0–100`), `colors` (manual overrides + `"none"` opt-out), and `showTags`.
     - Command Palette actions (**Working Area: Sync Machine Colors**, **Working Area: Set Machine Tint Color…**).
3. **Run cross-repo automated test suites:**
   - `agent-tracker`: `uv run pytest tests/test_atlas_theme.py` + Atlas frontend unit tests (`vitest`) + frontend build.
   - `project-hub/vscode`: `npm run typecheck`, `npm test`, `npm run build`.
   - `vscodium`: multiplexer unit tests (`machineTint.test.ts`, `multiplexerMachineMetadataStore.test.ts`, `machineCapsule.test.ts`, plus existing `multiplexerLayout.test.ts` / `workingAreaLaunch.test.ts` / `workingAreaDocking.test.ts`), plus `python -m unittest discover -s scripts -v`.
4. **Rebuild & publish deliverables:**
   - Rebuild `VSCode-win32-x64` in `vscodium` and publish via Project Hub (`python scripts/publish_hub_release.py --package-win32-zip --auto-bump-patch`) so installed VSCodium instances receive the update via the Project Hub auto-updater extension.
   - Build/package updated `project-hub` VSIX (`npm run package` in `project-hub/vscode/`) and follow `project-hub`'s release workflow when ready.
   - Deploy `agent-tracker` backend + rebuilt SPA bundle (migration `0015_atlas_theme_settings.sql` applies automatically on startup under `db.migrate()`).
5. **Independent completion validation & cleanup:**
   - Run independent `completion_validator` check against the original user requirements and approved Round 1 + Round 2 look-page specs before closing the plan.

## Caveats & Edge Cases

- **Client/Server commit parity (`vscodium`):** Check `VSCode-win32-x64/resources/app/product.json` `commit` before publishing; if the desktop rebuild did not change `commit`, existing Linux Remote-SSH servers stay compatible with no server rebuild needed. If `commit` changed, note server parity requirements per `AGENTS.md`.
- **Standalone vs. Working Area regression check:** Confirm an ordinary standalone VSCodium window shows zero `.multiplexer-*` DOM nodes and zero tinting on its title bar or editor tabs.
- **High Contrast & Light+ spot check:** Confirm High Contrast themes show crisp capsule/accent borders with pure theme background (no washed-out background tint).

## Potential Gaps & Pitfalls (with Recommendations)

- **Pitfall: Forgetting to include new files in `patches/90-project-multiplexer.patch` (`git diff` omits untracked files in `vscode/`).**
  - *Recommendation:* Run `git status` inside `vscode/` and `git add -N` (intent-to-add) on every new file (`machineTint.ts`, `multiplexerMachineMetadataStore.ts`, `machineCapsule.ts`, test files) before generating `patches/90-project-multiplexer.patch`, then verify all new files appear in `Select-String -Pattern "^\+\+\+ b/" patches/90-project-multiplexer.patch`.
- **Pitfall: Publishing VSCodium before `project-hub` extension update.**
  - *Recommendation:* Safe in either order thanks to capability negotiation (`WORKING_AREA_CAPABILITIES.machineTint >= 1`) and graceful fallback in `machineCapsule.ts`; manual colors work immediately even before updating `project-hub` or `agent-tracker`.

## Planned Automated Regression Tests

- Re-run all new regression tests added in Phases 01–04 plus existing Working Area & publisher regression tests (`python -m unittest discover -s scripts -v`).

## Verification Checks

- All targeted unit tests pass across `agent-tracker`, `project-hub/vscode`, and `vscodium`.
- `patches/90-project-multiplexer.patch` contains every new/modified file cleanly and has no stray debug hunks.
- `python scripts/publish_hub_release.py --package-win32-zip --auto-bump-patch --dry-run --skip-git-fetch` succeeds before real publish.
- Smoke check in rebuilt Working Area window with at least 2 machines (local + Remote-SSH): verify segmented capsules, machine/project icons, tag chips + narrow `+N` overflow, active vs. inactive tinting, manual `"none"` opt-out, and live sync from `agent-tracker` Atlas.
