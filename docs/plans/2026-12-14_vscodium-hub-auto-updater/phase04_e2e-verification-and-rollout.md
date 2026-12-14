# Phase 04: Isolated E2E Verification, Packaging, Commits & Rollout Readiness

## Context & Goal

Verify the entire publish -> detect -> stream-download -> SHA-256-verify -> unpack -> atomic-swap -> relaunch lifecycle end-to-end in an isolated environment (using a loopback mock Project Hub server and isolated temp install directory — zero live Hub mutation and zero touch to running owner windows), package the updated `project-hub` VSIX and `vscodium` `win32_x64` ZIP, commit verified changes cleanly across both repos, run independent `completion_validator` review, and pause for explicit owner confirmation before publishing to live `hub.itcups-forge.ru` or installing over active desktop apps.

## Scope & Non-Goals

- **In scope:**
  - Isolated E2E test connecting `publish_hub_release.py --package-win32-zip --auto-bump-patch --dry-run` output to a loopback mock Project Hub server serving `/downloads/vscodium.json` and `/downloads/vscodium/vscodium-<ver>-win32-x64.zip`, exercising `EditorUpdater` + `editorSwap` end-to-end against a disposable temp install folder.
  - Negative E2E checks: corrupted ZIP bytes (SHA-256 mismatch aborts before unpack), zip-slip crafted archive (rejected before extraction), cross-window lock contention (second host skips redundant download), and dirty-quit timeout abort (no force-kill, staged folder preserved).
  - Packaging `project-hub` VSIX (`0.17.0` or next version per `project-hub` conventions) and staging `vscodium` `1.143.17955` ZIP locally.
  - Updating `docs/usage.md` / `AGENTS.md` in `vscodium` and `CHANGELOG.md` / docs in `project-hub`.
  - Committing verified changes in both `vscodium` and `project-hub`, running `phub sync`, and obtaining independent `completion_validator` `PASS`.
- **Out of scope:** Automatically uploading to live `hub.itcups-forge.ru` or installing the new `project-hub` VSIX / swapping `VSCodium Insiders - Multiplexer` without explicit owner sign-off.

## Codebase Anchors

- `vscodium`: `scripts/publish_hub_release.py`, `scripts/test_publish_hub_release.py`, `VSCode-win32-x64/`, `docs/usage.md`, `AGENTS.md`.
- `project-hub` (`phub path project-hub`): `vscode/package.json`, `vscode/dist/extension.js`, `vscode/src/{api,editorRelease,editorUpdate,editorSwap}.ts`, `tools/release_extension.sh`.

## Caveats & Edge Cases

- **No accidental live writes:** All E2E tests must target `http://127.0.0.1:<ephemeral-port>` and isolated temp directories; assert zero outbound traffic to `hub.itcups-forge.ru`.
- **Real ZIP size verification:** Confirm the real packaged `VSCode-win32-x64` ZIP size is comfortably under Project Hub's 512 MiB cap and log exact byte size + SHA-256 in the completion report.
- **Cross-repo commit hygiene:** Inspect `git status` in both `vscodium` and `project-hub` before staging; never stage `.serena/`, `_review/`, or unrelated edits.

## Ordered Implementation Steps

1. Run an isolated end-to-end integration test combining `publish_hub_release.py --package-win32-zip` (against a fixture install dir) + loopback mock Hub HTTP server + `EditorUpdater` + real PowerShell `editorSwap` helper:
   - Verify clean upgrade from `1.143.17954` -> `1.143.17955` (`.hub-release.json` updated, 1 rollback backup retained, receipt `status: "swapped"`).
   - Verify SHA-256 mismatch, zip-slip archive, concurrent lock, and active-process timeout abort all fail closed.
2. Run offline `python scripts/publish_hub_release.py --package-win32-zip --auto-bump-patch --dry-run --skip-git-fetch` against the real `VSCode-win32-x64` build and verify compressed ZIP size `<= 512 MiB` and exact `git_commit` parity.
3. Run full test suites in both repos:
   - `vscodium`: `python -m unittest discover -s scripts -v`
   - `project-hub`: `vscode/` `npm test` + `npm run build` + `web/` `npm test`.
4. Update documentation (`vscodium/docs/usage.md`, `vscodium/AGENTS.md`, and `project-hub` changelog/docs as applicable).
5. Commit verified changes in `vscodium` and `project-hub`, run independent native `completion_validator` review, and sync project state via `phub sync`.
6. Present exact rollout readiness (staged `vscodium-1.143.17955-win32-x64.zip` size/SHA-256, `project-hub` VSIX build, and one-step publish/install plan) and pause for owner confirmation before publishing to live Project Hub.

## Verification Checks

- `vscodium` `scripts/test_publish_hub_release.py` and `project-hub` `vscode/` + `web/` Vitest suites all pass with 0 failures.
- Isolated E2E test passes clean swap + all 4 negative/guard paths with zero visible console windows.
- Offline `--package-win32-zip --auto-bump-patch --dry-run` on real `VSCode-win32-x64` exits `0` with ZIP `<= 512 MiB`.
- Independent `completion_validator` returns `PASS`.
