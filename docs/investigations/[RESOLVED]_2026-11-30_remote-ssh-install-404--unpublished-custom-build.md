# Investigation: Remote SSH server installation returns HTTP 404

- Started: 2026-11-30.
- Scope: diagnosis, then owner-authorized matching Linux x64 distribution build and transfer to <redacted-ssh-host> (2026-11-30).
- Symptom: Open Remote SSH 0.6.2 authenticates to <redacted-ssh-host> but cannot install the Linux x64 server.

## Findings

1. The supplied log proves public-key authentication succeeded: Linux/bash and x64 detection completed. The earlier OpenSSH-agent connection warning is nonfatal on this attempt.
2. The fatal operation is downloading `vscodium-reh-linux-x64-1.143.17954-insider.tar.gz` from the upstream VSCodium Insiders release tag `1.143.17954-insider`; the supplied log records HTTP 404.
3. Local `VSCode-win32-x64/resources/app/product.json:463-479` embeds that exact download template, version and source-base commit `e646868227c3e3a9e3f24277c8c7220be42c0be7`.
4. A read-only GitHub API request to `https://api.github.com/repos/VSCodium/vscodium-insiders/releases/tags/1.143.17954-insider` also returned HTTP 404. This independently establishes that the configured public release is currently unavailable; it does not establish whether it ever existed.
5. The previous multiplexer investigation, lines 114 and 128-144, explicitly records that the custom build's SSH checks used a separately matched, isolated source-built server. No upstream release or production server deployment was claimed. That fixture was retained inactive, not installed into the normal Remote SSH server location.

## Diagnosis and disposition

The custom desktop package advertises an unavailable upstream server release. Normal Remote SSH bootstrap therefore fails before server startup. No evidence implicates <redacted-ssh-host> authentication, architecture, or missing Linux libraries in this failure.

Repair delivered: built the real matching Linux x64 distribution from this checkout and preinstalled it into <redacted-ssh-host>'s normal matching-commit directory. The client can reuse it without the unavailable download. No validation bypass, commit rewriting or client settings change; upstream publishing and other hosts are outside this deployment.

## Evidence ledger

| Assumption | Observation | Learning |
|---|---|---|
| Missing archive is a client distribution issue | Supplied download 404; local product embeds exact URL; GitHub release API returns 404 | Configured public release unavailable; no additional SSH retry needed |
| Previous SSH acceptance meant normal bootstrap worked | Existing record identifies isolated source-built fixture and no production deployment | Prior proof did not cover this normal download path |

## Verification limits

Verified on <redacted-ssh-host>: matching packaged CLI identity, running server HTTP `/version`, actual PTY process/output, SQLite query, Git native file copy and native module loading. Interactive desktop reconnect was not exercised. The bounded startup probe exited and left no probe Node processes. Only <redacted-ssh-host> was deployed; no public release was published.

## Build and deployment — 2026-11-30

- Owner requested building the matching distribution and transferring it to <redacted-ssh-host>.
- Decision: use a fresh isolated Linux build workspace on the remote host (`<redacted-build-root>/vscodium-server-build-01a22ad9`), rather than Windows native dependencies. Build from a source snapshot of this checkout with the normal REH bundler/packaging tasks and `BUILD_SOURCEVERSION=e646868227c3e3a9e3f24277c8c7220be42c0be7` (actual source-base HEAD, not a rewritten installed product).
- Read-only preflight: Linux x86_64, glibc 2.35, compiler/make/Python/npm available; 232 GiB free on build volume. The expected normal server directory currently occupies 4 KiB; no running process under `.vscodium-server-insiders` observed.
- Dependency reuse: previous retained fixture's complete remote lockfile equals current `vscode/remote/package-lock.json` after excluding only package/root version metadata; normalized SHA-256 `d7ca2f261732fbe242976de44d8385a2ed6b5bc1efeedc09ed223159acc048f4`. Copy its already verified Linux runtime dependencies and Node toolchain into the new workspace; leave the retained fixture unchanged.
- Access: existing MSYS OpenSSH `<redacted-ssh-host>` alias and existing identity/trust, BatchMode and strict host-key checking. No credentials copied or recorded.
- Planned live writes: new build workspace, its task-only npm cache/temp and output archive; staged install `$HOME/.vscodium-server-insiders/bin/e646868227c3e3a9e3f24277c8c7220be42c0be7.stage-01a22ad9`; final matching commit directory. Preserve any existing final directory by renaming it to the same path plus `.before-01a22ad9` before promotion. Do not alter client settings, other server commits, services, shell profiles or system packages.
- Undo: after closing clients and confirming no process uses the task installation, rename the new final directory to the same path plus `.retained-01a22ad9`, then rename `.before-01a22ad9` back to the original path. Retain build/staging/archive evidence; no remote deletion or shared-service termination.
- Verification plan: compare source identity and archive checksums; verify actual Linux native loaders, installed CLI version/commit, and a bounded loopback server startup using the installed distribution. Normal interactive desktop reconnect remains distinct from command-line startup unless exercised.
- Tracker focus repaired using installed CPython 3.10; session explicitly bound. No overlapping live peer or locks reported.
- Build source archive: 112574797 bytes, SHA-256 `b7bec51b3d371b7fc13ad8645b4e1333af4327ba27a27d506ad15629262411a1`, verified after SSH transfer. Only checkout source/build inputs and previously packaged built-ins; no Git metadata or personal configuration.
- Infrastructure failure (tracker 3577): Windows text-mode script transfer introduced CRLF and Bash rejected `pipefail` before build steps ran. Retransferred the same script as UTF-8 bytes with LF; source shell files already use LF. No causal build hypothesis falsified.
- Build prerequisite failure (tracker 3578): root and both native-extension locked installs succeeded; packaging could not import `gulp-merge-json` because `build/` has a separate lockfile/install. Gulp also selected its gulpfile directory as CWD. Bounded resume installs only `build/` locked tooling and passes explicit `--cwd .`; no full reinstall or dependency-version substitution.
- Build prerequisite failure (tracker 3579): separate build tooling installed successfully, but importing the normal task graph required omitted root `tsfmt.json`. Copied that exact checkout file (no source change). Built native Git-extension `@vscode/fs-copyfile` against the pinned Linux Node toolchain. Focused resume now starts at packaging, not another dependency reinstall.
- Snapshot completeness reassessment (tracker 3580): task registration eagerly reads selfhost-extension tsconfigs even when only building REH. One focused source pass identified the finite `compilations` list in `build/gulpfile.extensions.ts:55-100`; added checkout `.vscode/extensions`, scripts and test source (659379-byte supplemental archive). Discriminating check `gulp --cwd . --gulpfile build/gulpfile.reh.ts --tasks-simple` now succeeds. This closes task-graph input completeness; no source/build logic changed.
- Server-source compilation succeeded (tracker 3581): eight server bundles, 2708 NLS messages from 172 modules, six post-processed JavaScript syntax checks passed. Native-extension packaging then exposed the remaining separate `extensions/` shared build dependency install (`esbuild` 0.28.1); installed its exact lockfile. Resume uses the normal `-min-ci` package task to reuse the successful server compilation instead of rebuilding it.

## Delivered distribution and verification

- Build/packaging completed successfully (tracker 3582); Git and Microsoft authentication extensions bundled and typechecked with zero errors. Normal REH package task, no build-source edits.
- Archive: `assets/vscodium-reh-linux-x64-1.143.17954-insider-custom-e6468682.tar.gz`, 98275752 bytes, SHA-256 `5a3ccabeaced1d736a042e07b3f9e164e355dc601d815781df9c50b4ebd29003`. Identical checksum verified on <redacted-ssh-host> and after downloading the local archive. Remote original remains under the isolated build workspace named above.
- Installed: `$HOME/.vscodium-server-insiders/bin/e646868227c3e3a9e3f24277c8c7220be42c0be7` (315 MiB), extracted from the verified archive under the extension's install lock. Previous 4-KiB directory preserved at the same path plus `.before-01a22ad9`; no other commits or services changed.
- CLI: `1.143.17954-insider`, `e646868227c3e3a9e3f24277c8c7220be42c0be7`, `x64`. Actual loopback server `/version` returned that same commit (not just product.json inspection).
- Startup proof used the normal installed launch script with private token and separate task-owned data/extensions under `startup-proof`. Listening observed on loopback port 40717; task-only timeout exited 124 as planned, and follow-up `/proc` inspection found no probe Node processes.
- Runtime proof: SQLite `SELECT 6 * 7` returned 42; real `/bin/sh` PTY returned exactly `REMOTE_PTY_OK`; Git's Linux-native copyfile copied and read back exact content; spdlog, Parcel watcher and Kerberos loaders succeeded.
- Receipts: remote `deployment-receipt.json` and `runtime-receipt.json` under the isolated build workspace; local `_review/server-distribution/deployment-receipt.json` and `runtime-check-output.txt`. Build logs and isolated workspace retained as recovery/evidence; no shared process stopped or remote data deleted.
- Documentation: `README.md` and `docs/troubleshooting.md#custom-build-remote-ssh`. Recovery uses the pre-recorded rename-only undo above. Reconnect through the existing desktop extension normally; no new download URL or persistent server service was configured.
