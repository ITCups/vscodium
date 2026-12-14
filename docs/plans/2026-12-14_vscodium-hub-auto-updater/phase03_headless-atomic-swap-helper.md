# Phase 03: Detached Headless Windows Atomic Swap Helper & Rollback Backup Retention

## Context & Goal

Implement the detached, headless Windows swap helper (`project-hub/vscode/src/editorSwap.ts` + generated/embedded PowerShell helper script staged into `%TEMP%`) that performs the actual restart-and-swap safely when the user clicks **Restart to Update**:
1. Copies the helper script into `%TEMP%\vscodium-hub-swap-<uuid>.ps1` (outside the target installation directory so it holds zero handles in the renamed folder).
2. Spawns the helper detached and completely hidden (`windowsHide: true`, `CREATE_NO_WINDOW`, `cwd: os.tmpdir()`, `detached: true`, `unref()`), then triggers clean `vscode.commands.executeCommand("workbench.action.quit")`.
3. Helper waits up to **60 seconds** for all processes under the target installation directory to exit cleanly:
   - If any process is still running after 60s (e.g., user clicked **Cancel** on an unsaved-file save prompt), helper logs `ABORTED_STILL_RUNNING` to `%TEMP%\vscodium-hub-swap.log` and exits cleanly **without** force-killing VSCodium and **without** deleting `.stage-<version>` (so the user can retry later).
4. Once zero processes remain under target:
   - Verifies critical files + `.stage-ready.json` in `.stage-<version>`;
   - Atomically renames `Target` -> `Target.bak-<timestamp>` (with brief retry for Windows Defender/AV handle release);
   - Atomically renames `.stage-<version>` -> `Target` (rolling back `Target.bak-<timestamp>` -> `Target` automatically if the second rename fails!);
   - Writes `.hub-release.json` (including verified `archive_sha256`) inside `Target`;
   - Prunes older `Target.bak-*` directories, keeping the **latest 1** rollback backup;
   - Writes a structured JSON receipt (`%LOCALAPPDATA%\Programs\.vscodium-swap-receipt.json`);
   - Relaunches `Target\VSCodium - Insiders.exe` detached with clean environment (scrubbing `VSCODE_IPC_HOOK*`, `ELECTRON_RUN_AS_NODE`, `NODE_OPTIONS`).

## Scope & Non-Goals

- **In scope:** `project-hub/vscode/src/editorSwap.ts` (helper script generator, detached spawner, receipt reader), `vscode/src/editorSwap.test.ts` (real PowerShell execution tests against temp fixture directories simulating: clean swap, rollback on simulated failure, backup pruning keeping latest 1, and abort-without-kill when a dummy process holds a lock).
- **Out of scope:** Linux `tar.gz` swapper (clean interface stub only), modifying user profiles (`%APPDATA%\VSCodium - Insiders`), or modifying Windows protocol handlers.

## Codebase Anchors

- `vscodium`: `_review/swap-multiplexer-install.ps1` — proven Windows swap patterns (`Get-RunningTargetProcesses`, `Assert-NoReparsePoints`, `Invoke-RenameWithRetry`, atomic backup+promote+rollback).
- `project-hub` (`phub path project-hub`):
  - `vscode/src/editorUpdate.ts` — calls `launchSwapHelper()` on **Restart to Update**.

## Caveats & Edge Cases

- **No terminal window flash on Windows:** Spawning `powershell.exe` from Node on Windows MUST pass `windowsHide: true`, `shell: false`, `-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File <tempScript>`, and `stdio: "ignore"`. Consult user lesson `shell/windows-headless-launch-safety` and verify zero visible console flash!
- **Relaunch environment scrubbing:** When the helper relaunches `VSCodium - Insiders.exe`, strip `VSCODE_IPC_HOOK*`, `VSCODE_PID`, `VSCODE_CWD`, `VSCODE_CLI`, `ELECTRON_RUN_AS_NODE`, `NODE_OPTIONS` so the newly launched VSCodium does not inherit stale IPC hooks from the exited instance.
- **Partial swap rollback:** If `Rename-Item Stage -> Target` fails after `Target -> Backup` succeeded, immediately attempt `Rename-Item Backup -> Target` so the user is never left without a working editor, and record the error in the swap receipt.
- **Backup pruning safety:** Only prune sibling directories strictly matching `<TargetBasename>.bak-\d{8}-\d{6}` sorted newest-first, skipping the newest 1 backup, and never failing the swap if an old backup cannot be deleted immediately.
- **Startup receipt notification:** On the next VSCodium startup, `EditorUpdater` can check `.vscodium-swap-receipt.json` once and show a brief confirmation or surface any rollback/abort error clearly.

## Potential Gaps & Pitfalls (with Recommendations)

1. **Pitfall: `powershell.exe` `-File` path with spaces (e.g. `VSCodium Insiders - Multiplexer`).**
   - Passing paths with spaces via command-line arguments to PowerShell can split or mis-quote if concatenated into a string.
   - **Recommendation:** Write a JSON parameter file `%TEMP%\vscodium-hub-swap-<uuid>.json` containing `{ targetDir, stageDir, version, sha256, gitCommit, waitTimeoutSeconds, keepBackups, receiptPath, relaunchExe }` and pass only `-ConfigPath <tempJsonPath>` (single path without spaces in `%TEMP%`) to the helper script!
2. **Pitfall: `Get-CimInstance Win32_Process` latency or permissions inside constrained sessions.**
   - `Get-CimInstance Win32_Process` works reliably in normal Windows user sessions (already verified in `swap-multiplexer-install.ps1`), taking ~150ms per poll. Poll every 500ms up to 60s.
   - **Recommendation:** Also check `Get-Process` fallback if `Get-CimInstance` ever throws, and log each poll milestone cleanly to `%TEMP%\vscodium-hub-swap.log`.

## Ordered Implementation Steps

1. Implement `project-hub/vscode/src/editorSwap.ts`:
   - `buildSwapScript()` returning the self-contained PowerShell swap helper reading a single JSON config file (`-ConfigPath`);
   - `launchSwapHelper(params)` writing the `.ps1` and `.json` into `%TEMP%`, spawning `powershell.exe` detached with `windowsHide: true`, and returning immediately so the extension can invoke `workbench.action.quit`;
   - `consumeSwapReceipt(parentDir)` for post-restart status/error reporting.
2. Wire `launchSwapHelper()` and `consumeSwapReceipt()` into `project-hub/vscode/src/editorUpdate.ts`.
3. Add real Windows PowerShell integration tests in `project-hub/vscode/src/editorSwap.test.ts` (using isolated temp fixture directories and `-SkipRelaunch` test flag, zero touch to real installations):
   - Clean swap promotes `.stage-1.143.17955` -> `Target`, writes `.hub-release.json` with exact `archive_sha256`, creates `Target.bak-*`, writes receipt with `status: "swapped"`.
   - Backup retention prunes older `.bak-*` directories keeping strictly the latest 1 backup.
   - Active process guard: spawn a short-lived dummy process referencing `Target` with `waitTimeoutSeconds: 2` -> helper aborts cleanly (`status: "aborted_running"`), does NOT kill the dummy process, leaves `Target` and `.stage-*` intact.
   - Reparse-point rejection: stage containing a directory junction fails closed before touching `Target`.

## Verification Checks

- `npm test` in `project-hub/vscode/` passes all unit + real PowerShell swap tests (0 failures, zero visible console windows).
- Receipt JSON schema verified for `swapped`, `aborted_running`, and `failed_rolled_back` states.
