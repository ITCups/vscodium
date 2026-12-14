# Implementation Plan: Project Hub–Backed VSCodium Auto-Updater (Option A)

- **Urgency:** normal
- **Detail:** detailed

## Summary

Build an automatic, rollback-safe VSCodium Insiders desktop updater powered by the existing Project Hub Release Store (`slug: vscodium`, `/downloads/vscodium.json`) and the `itcups.project-hub` VS Code extension, eliminating manual build-and-swap steps while preserving zero upstream `vscode/` updater patch burden.

On the publishing side (`vscodium`), `scripts/publish_hub_release.py` gains one-command packaging of `VSCode-win32-x64` into a verified `vscodium-<X.Y.Z>-win32-x64.zip` (with `.hub-release.json` sidecar) and optional monotonic `--auto-bump-patch` so fork-only releases advance cleanly without altering `product.json` `commit` (keeping Remote-SSH server parity intact). On the client side (`project-hub`), a new `EditorUpdater` polls `/downloads/vscodium.json`, streams and SHA-256-verifies the ZIP under a cross-window filesystem lock, stages it beside the installation, warns if `git_commit` changed relative to `server_linux_x64`, and on **Restart to Update** spawns a detached headless swap helper that waits for clean exit, swaps atomically while retaining 1 rollback backup, and relaunches VSCodium automatically.

## Key Decisions (from `grill-me`)

1. **Platform & install layout:** Windows user-writable folder/portable install (`%LOCALAPPDATA%\Programs\VSCodium Insiders - Multiplexer` via `win32_x64` ZIP swap) in v1, structured with a clean platform seam so Linux `linux_x64` `.tar.gz` can plug in later. Automatically disabled in stock VS Code, `VSCODE_DEV=1` runs, and read-only system installs.
2. **Versioning & detection:** Bump 3-part SemVer patch (`X.Y.Z`, e.g. `1.143.17955`) on each Project Hub publish while keeping `product.json` `commit` unchanged for fork-only releases. Track installed `{ version, sha256, git_commit }` in a `.hub-release.json` sidecar beside `VSCodium - Insiders.exe` (falling back to normalized `product.json` `version` on first upgrade).
3. **Config & UX:** Separate application-scoped setting `projectHub.editorAutoUpdate`: `"auto"` *(default)* | `"notify"` | `"off"`, plus manual Command Palette command `Project Hub: Check for VSCodium Update` (`projectHub.checkForEditorUpdates`).
4. **Restart & atomic swap:** Clicking **Restart to Update** spawns a detached headless swap helper (`CREATE_NO_WINDOW`, copied to `%TEMP%` so it holds no handle in the target directory), invokes clean `workbench.action.quit`, waits up to 60 seconds for all `VSCodium - Insiders.exe` processes under the target dir to exit (aborting cleanly without force-killing if quit is cancelled/vetoed by a dirty file), swaps atomically with retry, writes `.hub-release.json`, prunes older backups keeping the **latest 1** `.bak-*` directory, and relaunches `VSCodium - Insiders.exe`.
5. **Remote-SSH `git_commit` parity:** Compare the new release's `git_commit` against current `product.json` `commit`. If unchanged, update silently; if changed, display a warning in the Restart prompt stating whether matching `server_linux_x64` is published on Project Hub (never auto-SSH-mutating remote hosts from the extension).
6. **Publishing ergonomics:** Add `--package-win32-zip` and `--auto-bump-patch` to `scripts/publish_hub_release.py` in `vscodium`.

## Explicit Non-Goals (YAGNI)

- No patches to upstream `vscode/src/vs/platform/update/electron-main/updateService.win32.ts` and no Inno Setup installer migration.
- No automatic SSH mutation of remote servers (`homeserver`) from the VS Code extension.
- No force-killing of VSCodium processes on quit timeout or dirty-editor cancel.
- No Linux `tar.gz` apply helper in v1 (abstraction seam only).
- No Project Hub server API changes (existing `/downloads/vscodium.json`, `win32_x64`, `sha256`, and `git_commit` already support the full flow).

## Multi-Repo Scope (via `phub path <slug>`)

- **Primary repo (`vscodium`):** `scripts/publish_hub_release.py`, `scripts/test_publish_hub_release.py`, `docs/usage.md`, `AGENTS.md`.
- **Sibling repo (`project-hub`, locate via `phub path project-hub`):** `vscode/package.json`, `vscode/src/{api,extension,editorRelease,editorUpdate,editorSwap}.ts`, `vscode/src/*.test.ts`, `vscode/CHANGELOG.md` (if present).

## Cross-Phase Invariants & Caveats

- **Streaming O(1) memory downloads:** Never buffer a ~200 MB `win32_x64` ZIP in RAM via `arrayBuffer()`. Stream directly to a `.tmp` file while hashing SHA-256 incrementally, reject non-HTTPS (except loopback) and HTTP redirects, and refuse to unpack or stage on SHA-256 mismatch.
- **Cross-window & Working Area lock hygiene:** Multiple Working Area tiles and standalone windows each run an independent `project-hub` extension host. All download/unpack/stage mutations must acquire a PID-stamped lock file (`%LOCALAPPDATA%\Programs\.vscodium-update.lock` with stale-PID recovery) so only one host downloads/unpacks at a time.
- **Zero visible console flashes on Windows:** Every helper invocation (`powershell.exe` / `node` / ZIP extraction / relaunch) must run completely hidden (`windowsHide: true`, `-WindowStyle Hidden`, `CREATE_NO_WINDOW`).
- **Never hold a handle inside the target directory:** The swap helper script must be staged into `%TEMP%` (never executed from inside the target `VSCodium Insiders - Multiplexer` folder) and invoked with working directory `%TEMP%`.
- **Install & publish gate:** Pause before publishing live releases to `hub.itcups-forge.ru` or installing a new `project-hub` VSIX over the owner's active editor without explicit confirmation.

## Phases

| # | Phase | Status |
|---|---|---|
| 01 | [`vscodium` Publisher: `--package-win32-zip`, `.hub-release.json` & `--auto-bump-patch`]([COMPLETED]_phase01_publisher-zip-and-auto-bump.md) | done |
| 02 | [`project-hub` Extension: Streaming Download, Manifest Check, Lock & `EditorUpdater`]([COMPLETED]_phase02_project-hub-editor-updater-core.md) | done |
| 03 | [Detached Headless Windows Atomic Swap Helper & Rollback Backup Retention]([COMPLETED]_phase03_headless-atomic-swap-helper.md) | done |
| 04 | [Isolated E2E Verification, Packaging, Commits & Rollout Readiness]([COMPLETED]_phase04_e2e-verification-and-rollout.md) | done |
