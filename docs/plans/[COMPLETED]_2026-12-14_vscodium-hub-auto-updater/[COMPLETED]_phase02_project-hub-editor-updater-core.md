# Phase 02: `project-hub` Extension — Streaming Download, Manifest Check, Lock & `EditorUpdater`

## Context & Goal

Extend the `itcups.project-hub` VS Code extension (`phub path project-hub`, `vscode/`) so it checks Project Hub's `/downloads/vscodium.json` manifest on startup and periodically (every 6 hours, mirroring `update.ts`), downloads and SHA-256-verifies `win32_x64` ZIP updates via O(1)-memory streaming under a cross-window filesystem lock, unpacks into a sibling `.stage-<version>` directory, checks Remote-SSH `server_linux_x64` `git_commit` parity, and offers **"Restart to Update"** (plus manual **"Project Hub: Check for VSCodium Update"**).

## Scope & Non-Goals

- **In scope:** `project-hub/vscode/package.json` (new setting + command), `vscode/src/api.ts` (streaming `downloadToFile`), `vscode/src/editorRelease.ts` (pure manifest/eligibility/version/parity logic), `vscode/src/editorUpdate.ts` (lock-guarded background staging & prompt orchestration), `vscode/src/extension.ts` (wiring `EditorUpdater`), and Vitest unit tests.
- **Out of scope:** The detached Windows swap script itself (Phase 03), Linux `tar.gz` extraction/apply, or changing `projectHub.autoUpdate` behavior for the extension's own `.vsix`.

## Codebase Anchors

- `project-hub` (`phub path project-hub`):
  - `vscode/package.json` — `contributes.commands`, `contributes.configuration.properties` (`projectHub.autoUpdate` pattern).
  - `vscode/src/api.ts` — `HubApi.download()` (HTTPS/loopback guard, `Authorization: Bearer`, `redirect: "error"`, timeout).
  - `vscode/src/release.ts` & `vscode/src/version.ts` — `checkSha256()`, `newer()`, manifest URL validation (`/downloads/` prefix).
  - `vscode/src/update.ts` — `Updater` lifecycle (20s startup delay, 6h interval, `globalState` cross-window coordination, error de-duplication).
  - `vscode/src/extension.ts` — `activate()` registration of `Updater` and `projectHub.checkForUpdates`.

## Caveats & Edge Cases

- **Strict install-eligibility guard:** `EditorUpdater` MUST stay completely inert (no network check, no lock file, no notification — except explicit message on manual command) unless ALL hold:
  1. `process.platform === "win32"` and `process.arch === "x64"` (clean seam for future `linux_x64`);
  2. `vscode.env.uriScheme === "vscodium-insiders"` (never runs in stock VS Code or other editors);
  3. `!process.env.VSCODE_DEV` (never runs in dev/private-desktop test harnesses unless explicitly overridden in unit tests);
  4. Resolved install root (`path.resolve(vscode.env.appRoot, "../..")`) contains `VSCodium - Insiders.exe`, is user-writable (parent directory writable, NOT under `Program Files` / `Windows`), and has no `unins000.exe` (or explicitly permits folder-swap installs).
- **Streaming download + incremental SHA-256:** Add `downloadToFile(path, destPath, expectedSha256, onProgress?)` to `HubApi` using `Readable.fromWeb` + `createHash("sha256")` writing to `<destPath>.tmp`, verifying exact 64-hex `sha256` (fail-closed if manifest omits `sha256` — unlike legacy `.vsix`, a 200 MB executable binary MUST require a valid 64-hex SHA-256!), and atomically renaming to `<destPath>`.
- **Cross-window & Working Area lock file:** Because every Working Area tile runs its own extension host, create `%LOCALAPPDATA%\Programs\.vscodium-update.lock` (`O_CREAT | O_EXCL` with `{ pid, version, startedAt }`). If locked by another live PID, skip redundant download and poll/check for completed `.stage-<version>/.stage-ready.json`; if PID is dead or lock is older than 30 minutes, reclaim stale lock safely.
- **ZIP slip & reparse-point safety during unpack:** Never blindly trust ZIP entry paths. Validate every ZIP entry is relative with no `..` traversal and no drive letters before extraction, verify critical files (`VSCodium - Insiders.exe`, `resources/app/product.json`, `resources/app/out/mainImpl.js`) exist in `.stage-<version>`, then write `.stage-<version>/.stage-ready.json` (`{ version, sha256, git_commit, stagedAt }`).
- **Stale stage cleanup:** Before staging a newer version, clean up any older `.stage-*` folders from previous versions/failed attempts.
- **Remote-SSH `git_commit` parity check:** Compare `release.git_commit` against installed `product.json` `commit`:
  - Same `git_commit` (or new release has no `git_commit`): normal prompt `"VSCodium <version> is ready. Restart to update."`
  - Different `git_commit`: check `manifest.files.server_linux_x64?.git_commit === release.git_commit`; append clear note to prompt (`"Remote-SSH server commit changed — matching Linux server is published on Project Hub."` or `"Warning: Remote-SSH server commit changed and matching Linux server is NOT yet published on Project Hub."`).

## Potential Gaps & Pitfalls (with Recommendations)

1. **Pitfall: Extracting a 200 MB ZIP in Node without adding heavy npm dependencies.**
   - `project-hub/vscode` keeps minimal runtime dependencies. On Windows 10/11, `tar.exe` (bsdtar, built into `C:\Windows\System32\tar.exe`) extracts ZIPs 10x faster than PowerShell `Expand-Archive` AND supports listing (`tar -tf`) for zip-slip pre-validation before extracting, with `windowsHide: true` and `shell: false`.
   - **Recommendation:** Pre-validate ZIP entry paths using `C:\Windows\System32\tar.exe -tf <zip>` (rejecting any absolute path, drive letter, or `..` segment), then extract with `C:\Windows\System32\tar.exe -xf <zip> -C <stageDir>` (`windowsHide: true`, `shell: false`).
2. **Pitfall: `projectHub.editorAutoUpdate` scope on Remote-SSH windows.**
   - Just like `projectHub.trackerUrl` / `editorProfile` / `authUrl`, `projectHub.editorAutoUpdate` MUST have `"scope": "application"` in `package.json` so Remote-SSH windows read the local Windows user setting.
   - **Recommendation:** Declare `"scope": "application"` and add an assertion to `editorRouting.test.ts` / `editorRelease.test.ts`.
3. **Pitfall: Multiple windows showing duplicate "Restart to Update" notifications.**
   - Every Working Area tile activates `project-hub`.
   - **Recommendation:** Only show the automatic startup/timer notification in the currently focused window (or gate via `globalState` last-notified version + timestamp); manual `projectHub.checkForEditorUpdates` always reports in the invoking window.

## Ordered Implementation Steps

1. Add `projectHub.editorAutoUpdate` (`"auto"` [default] | `"notify"` | `"off"`, `"scope": "application"`) and command `projectHub.checkForEditorUpdates` (`Project Hub: Check for VSCodium Update`) to `project-hub/vscode/package.json`.
2. Add `downloadToFile(path, destPath, expectedSha256)` to `project-hub/vscode/src/api.ts` with streaming write to `.tmp`, strict 64-hex SHA-256 verification, HTTPS/loopback + `redirect: "error"`, and 10-minute timeout for large binaries.
3. Create pure, unit-testable `project-hub/vscode/src/editorRelease.ts`:
   - `VSCODIUM_MANIFEST_PATH = "/downloads/vscodium.json"`
   - `parseEditorRelease(manifest, platformKey)` (validates `version`, `/downloads/` URL, mandatory 64-hex `sha256`, optional `git_commit`, and `server_linux_x64` parity)
   - `readInstalledEditor(installRoot)` (reads `.hub-release.json`, falls back to normalized `resources/app/product.json` `version` + `commit`)
   - `checkInstallEligibility(env, installRoot)` (Windows x64, `vscodium-insiders`, not `VSCODE_DEV`, writable dir, `VSCodium - Insiders.exe` present)
   - `validateArchiveEntries(entries)` (zip-slip / drive-letter / traversal guard).
4. Create `project-hub/vscode/src/editorUpdate.ts` (`EditorUpdater`):
   - Lock file acquisition/stale-PID recovery;
   - Download -> verify SHA-256 -> pre-validate ZIP entries -> extract into `.stage-<version>` -> verify critical files -> write `.stage-ready.json`;
   - Focused-window notification with `git_commit` parity note -> delegates actual restart & swap to Phase 03's `launchSwapHelper()`.
5. Wire `EditorUpdater` and `projectHub.checkForEditorUpdates` in `project-hub/vscode/src/extension.ts`.
6. Write comprehensive Vitest suites (`vscode/src/editorRelease.test.ts` and `vscode/src/editorUpdate.test.ts`) covering manifest parsing, mandatory SHA-256, version normalization/fallback, `git_commit` parity notes, eligibility guards, zip-slip rejection, lock contention & stale-PID recovery, and `"auto"` / `"notify"` / `"off"` modes.

## Verification Checks

- `npm test` in `project-hub/vscode/` passes all existing (140) + new Vitest tests with 0 failures.
- `npm run build` in `project-hub/vscode/` compiles `dist/extension.js` cleanly with 0 errors.
