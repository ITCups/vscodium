# Phase 01: `vscodium` Publisher — `--package-win32-zip`, `.hub-release.json` & `--auto-bump-patch`

## Context & Goal

`scripts/publish_hub_release.py` already discovers, validates, and publishes `vscodium-<X.Y.Z>-win32-x64.zip` to Project Hub with `--git-commit` and conflict guards, but requires manually zipping `VSCode-win32-x64` and manually choosing a bumped `--version` when `1.143.17954` is already present on Project Hub.

This phase makes publishing a freshly built `VSCode-win32-x64` a single guarded command:
1. `--package-win32-zip`: validates `VSCode-win32-x64` (critical files present, zero symlinks/reparse points), stamps a clean `.hub-release.json` sidecar inside the archive, compresses with standard ZIP deflate into `assets/vscodium-<X.Y.Z>-win32-x64.zip` (using atomic `.tmp` rename), and verifies `<= 512 MiB`.
2. `--auto-bump-patch`: queries `phub release info vscodium --json` (or `--server-manifest`), and if the base normalized version is already published for any artifact being uploaded (or behind the server's latest version), bumps `Z` to `max(base_Z, server_Z) + 1` while keeping `product.json` `commit` unchanged so Remote-SSH server parity is preserved.

## Scope & Non-Goals

- **In scope:** `scripts/publish_hub_release.py`, `scripts/test_publish_hub_release.py`, `AGENTS.md` / `docs/usage.md` command reference updates.
- **Out of scope:** Building `VSCode-win32-x64` itself (already handled by `vscode-win32-x64-min-packing`), Inno Setup EXE packaging, or uploading to live Project Hub (deferred to Phase 04 with owner confirmation).

## Codebase Anchors

- `scripts/publish_hub_release.py` — `normalize_version()`, `check_version_guard()`, `discover_artifacts()`, `stage_artifacts()`, `main()`.
- `scripts/test_publish_hub_release.py` — stdlib `unittest` suite (currently 12 tests).
- `VSCode-win32-x64/resources/app/product.json` — source of `version` and `commit` SHA.

## Caveats & Edge Cases

- **Reparse point / symlink safety:** Refuse to zip `VSCode-win32-x64` if any symlink/junction/reparse point exists inside it (prevents packaging dev junctions or escaping the build tree).
- **Archive layout contract:** The ZIP root must contain `VSCodium - Insiders.exe`, `resources/`, `.hub-release.json`, etc. directly at archive root (no extra nested `VSCode-win32-x64/` wrapper folder) so unpacking into `.stage-<version>` produces an immediately swappable install tree.
- **`.hub-release.json` schema:** `{ "schema_version": 1, "app": "vscodium", "artifact_key": "win32_x64", "version": "<X.Y.Z>", "git_commit": "<40-hex>", "built_at": "<ISO-8601 UTC>" }` (note: the ZIP's own SHA-256 cannot be inside the ZIP itself; the swap helper adds `"archive_sha256"` after verifying the download!).
- **512 MiB cap:** Check compressed ZIP size against `MAX_BYTES` (`512 * 1024 * 1024`) before staging/uploading, and clean up `.tmp` on error.
- **`--auto-bump-patch` with `--version`:** Reject combining `--auto-bump-patch` with an explicit `--version` (ambiguous intent), and reject `--auto-bump-patch` with `--verify-only`.
- **Major/minor mismatch:** `--auto-bump-patch` only bumps `Z` when server `X.Y == base X.Y`; if server `X.Y > base X.Y`, fail closed rather than silently inventing a jump across minor versions.

## Potential Gaps & Pitfalls (with Recommendations)

1. **Pitfall: Stale `assets/vscodium-*-win32-x64.zip` causing ambiguity errors in `discover_artifacts()`.**
   - `publish_hub_release.py` intentionally aborts if multiple matching `win32_x64` ZIPs exist in `assets/`.
   - **Recommendation:** When `--package-win32-zip` is passed, pass the newly created ZIP path explicitly as the `win32_x64` artifact (or write to a version-scoped staging path) so old ZIPs in `assets/` do not cause false ambiguity failures.
2. **Pitfall: Slow Python `zipfile` compression of ~500 MB `VSCode-win32-x64`.**
   - `ZIP_DEFLATED` with `compresslevel=6` on 500 MB takes ~15–25s in stdlib Python and compresses to ~160–200 MiB (well under 512 MiB).
   - **Recommendation:** Use `compresslevel=6` (good speed/size balance) and print progress/size + SHA-256 on completion.

## Ordered Implementation Steps

1. Add `auto_bump_patch(base_version, server_manifest, artifact_keys)` helper to `scripts/publish_hub_release.py` with strict `X.Y` guard and conflict validation.
2. Add `package_win32_zip(source_dir, out_zip, version, commit)` helper validating critical files (`VSCodium - Insiders.exe`, `resources/app/product.json`, `resources/app/out/mainImpl.js`, `resources/app/out/vs/workbench/workbench.desktop.main.js`), zero symlinks/reparse points, writing `.hub-release.json` inside the archive, and checking `<= 512 MiB`.
3. Wire `--package-win32-zip` (default source `VSCode-win32-x64`) and `--auto-bump-patch` CLI flags into `main()`, supporting `--dry-run`.
4. Add focused unit tests in `scripts/test_publish_hub_release.py` covering `--auto-bump-patch` (same version already published, server ahead on same `X.Y`, server ahead on higher minor -> fail closed, incompatible flags), `--package-win32-zip` (archive root layout, `.hub-release.json` contents, missing critical file rejection, symlink rejection, size cap).
5. Run `python -m unittest discover -s scripts -v` and an offline `--package-win32-zip --auto-bump-patch --dry-run` against the real `VSCode-win32-x64` to verify actual compressed ZIP size (`<= 512 MiB`) and manifest staging.

## Verification Checks

- `python -m unittest discover -s scripts -v` passes all existing + new tests (0 failures).
- Offline `python scripts/publish_hub_release.py --package-win32-zip --auto-bump-patch --dry-run --skip-git-fetch` exits `0`, produces a valid ZIP `<= 512 MiB` containing root `VSCodium - Insiders.exe` and `.hub-release.json`, resolves version `1.143.17955` with commit `e646868227c3e3a9e3f24277c8c7220be42c0be7`, and uploads nothing.
