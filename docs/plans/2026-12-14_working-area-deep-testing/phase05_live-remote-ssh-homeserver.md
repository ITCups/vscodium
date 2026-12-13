# Phase 05: Live Remote-SSH Deep Verification against `homeserver` (`live-system-safety`)

## Context & Goal

Verify that same-window project opening (default methods, `multiplexer.openFoldersInWorkingArea`, Project Hub `0.16.0`, Hub Notifier `0.11.0+16`) and terminal/project dragging & combine/detach work end-to-end against a **real live Remote-SSH host** — `itcupsserver` (`homeserver`, documented in `project-hub` at `docs/targets/host_home-server.md`) — using strictly bounded, disposable `/tmp/vscodium-deep-test-<uuid>/` workspaces under `live-system-safety`.

## Scope & Non-Goals

- **In scope:**
  - Pre-flight check on `homeserver`: SSH connectivity (`ssh -o BatchMode=yes homeserver`), Open Remote SSH extension availability in the isolated test profile, and exact client/server `commit` parity between local `VSCode-win32-x64` / `vscode/product.json` and `~/.vscodium-server-insiders/bin/<commit>/` on `homeserver`.
  - Disposable remote test fixtures: create `/tmp/vscodium-deep-test-<uuid>/{proj-a,proj-b}` with synthetic text files on `homeserver`, record exact creation & undo commands before mutating anything, and remove `/tmp/vscodium-deep-test-<uuid>` in cleanup.
  - Same-window Remote-SSH opening:
    - Open `proj-a` and `proj-b` over `vscode-remote://ssh-remote+homeserver/tmp/vscodium-deep-test-<uuid>/...` via Working Area launch & Multiplexer defaults;
    - Verify same-host SSH restore serialization (1-second interval after settlement) and mixed local + Remote-SSH tiles in the same Working Area window;
    - Verify standard open (`multiplexer.openFoldersInWorkingArea = 'whenInWorkingArea'`) inside a Remote-SSH tile opens another remote folder into the same Working Area;
    - Verify Project Hub `0.16.0` Remote-SSH checkout open (with `sshAliases` mapping `itcupsserver -> homeserver` via local mock Hub API) and Hub Notifier remote launch URL consumption.
  - Remote-SSH terminal & project dragging:
    - Remote terminal drag inside remote tile (center nest, 48px edge source-owned tile, return to remote project) retaining remote PTY PID;
    - Cross-project center drop rejection between Remote-SSH Project A and Local Project (and between Remote Project A and Remote Project B);
    - Remote-SSH project combine (Standalone Remote-SSH → Working Area) and detach (Working Area Remote-SSH → Standalone) preserving dirty remote files and live remote native terminal PID (`remoteTerminalBackend` / `remotePty` / `remoteTerminalChannel`).
  - Fix confirmed Remote-SSH defects in `vscodium`, `project-hub`, or `hub-notifier` and re-run until green.
- **Out of scope:** Mutating any real repository, Docker container, nginx config, SQLite DB, or production service on `homeserver`; installing or upgrading the remote VSCodium server without explicit parity verification and owner awareness (if remote server commit parity is missing, report the exact mismatch and pause/install only via authorized path or rebuild matching server archive).

## Codebase Anchors

- `project-hub` (`phub path project-hub`): `docs/targets/host_home-server.md` — target host note (`itcups@192.168.0.101`, alias `homeserver`, limits).
- `AGENTS.md` — Client/Server Commit Parity rule (`~/.vscodium-server-insiders/bin/<commit>/`).
- `vscode/src/vs/platform/multiplexer/electron-main/{projectRestoreScheduler,sshRestoreHostIdentity,tileWorkbenchView,multiplexerMainService}.ts` — same-host SSH start serialization & `remoteAuthority` identity.
- `vscode/src/vs/workbench/contrib/terminal/browser/{remotePty,remoteTerminalBackend}.ts` and `vscode/src/vs/server/node/remoteTerminalChannel.ts` — remote PTY transactional transfer.
- `project-hub` (`phub path project-hub`): `vscode/src/{open,hub,match}.ts` — `checkoutTarget`, `linkTarget`, `sshAliases`, `vscode-remote://ssh-remote+...`.
- `hub-notifier` (`phub path hub-notifier`): `app/lib/open/{opener,open_checkout}.dart` — `workspaceUriFromLink` for `ssh-remote+...`.
- `dev/custom-server-support/` — offline Linux x64 server VSIX companion & parity tools.

## Caveats & Edge Cases

- **`live-system-safety` mandatory pre-flight & undo ledger:** Before running any remote command on `homeserver`, write down exact planned changes (`/tmp/vscodium-deep-test-<uuid>` creation) and exact undo (`rm -rf /tmp/vscodium-deep-test-<uuid>`). Never touch any path outside `/tmp/vscodium-deep-test-<uuid>`.
- **Commit parity gate:** Remote-SSH tiles fail to connect if `homeserver`'s `~/.vscodium-server-insiders/bin/<commit>/` does not match the exact `commit` SHA in the tested build's `product.json` (and note: if `vscode/out` is run raw in dev mode without packaged `product.json` commit, or if `patches/90` edits touched `remoteTerminalChannel.ts` on the server side, verify server commit parity!).
- **Open Remote SSH extension in isolated `--extensions-dir`:** Copy the installed Open Remote SSH extension (read-only copy from existing VSCodium extensions into the isolated run directory) and pass explicit isolated SSH config/known_hosts read access without mutating `~/.ssh/known_hosts`.
- **Network/timeout resilience:** Remote-SSH resolver startup is slower than local folders (5–20s). Use explicit readiness waits (`tile.isReady` + remote `IRemoteAgentService` connection ready + remote PTY PID) with bounded 60s timeouts and clean Job/SSH teardown on timeout.
- **No lingering remote processes:** Ensure fixture remote terminals exit cleanly on disposal/close so no background test processes remain running on `homeserver` after the test completes.

## Potential Gaps & Pitfalls (with Recommendations)

1. **Pitfall: Server-side code drift if Phase 04/05 fixes touch `remoteTerminalChannel.ts` or `ptyService.ts`.**
   - `remoteTerminalChannel.ts` runs inside the Linux x64 remote server on `homeserver`, not just the Windows desktop client. A client-only compile won't update server-side code!
   - **Recommendation:** Check during pre-flight whether `homeserver` already has the exact matching server commit (`e6468682...`). If any Phase 04/05 fix requires changing server-side files (`src/vs/server/` or shared `ptyService.ts`), flag explicitly that a Linux x64 server rebuild/sync is needed before remote-side re-verification can pass.
2. **Pitfall: `guard.cjs` blocking `ssh.exe` subprocesses spawned by Open Remote SSH.**
   - `_review/working-area-integration-smoke/child-guard.cjs` blocks shell execution (`shell: true`) and forces `windowsHide: true` on Node spawns; verify Open Remote SSH's `ssh.exe` launch works cleanly under `child-guard.cjs` (hidden window, `shell: false`, no popup console).
   - **Recommendation:** Run a quick 1-tile Remote-SSH smoke first inside `_review/deep-working-area-testing/` to confirm `ssh.exe` connects cleanly headlessly before running the full remote matrix.
3. **Pitfall: `homeserver` unreachable or missing server binary for current commit.**
   - Per honest verification rules, never fake a pass if SSH or server binary parity is unavailable.
   - **Recommendation:** Fail fast in pre-flight with exact diagnostics (`ssh` exit status, local vs. remote `product.json` commit SHAs) and pause to ask the owner if remote server sync is required.

## Ordered Implementation Steps

1. Run `live-system-safety` pre-flight check (read-only): verify `ssh -o BatchMode=yes homeserver 'uname -a; ls ~/.vscodium-server-insiders/bin/'`, check local `product.json` `commit` SHA, and locate the local Open Remote SSH extension to copy read-only into the isolated test `--extensions-dir`.
2. Record the live-system change & undo entry (creating/deleting `/tmp/vscodium-deep-test-<uuid>` only), then create `/tmp/vscodium-deep-test-<uuid>/{proj-a,proj-b}` with synthetic test files on `homeserver`.
3. Run Scenario Group D — **Live Remote-SSH same-window opening:**
   - Open `proj-a` and `proj-b` over `ssh-remote+homeserver` in Working Area (Multiplexer default + standard open under `multiplexer.openFoldersInWorkingArea = 'whenInWorkingArea'` + mixed local+remote tiles);
   - Verify same-host SSH restore serialization and Project Hub `0.16.0` (`sshAliases`) + Hub Notifier remote launch URL opens.
4. Run Scenario Group E — **Live Remote-SSH terminal & project dragging / combine / detach:**
   - Remote terminal nest, 48px edge tile, return to remote project (verifying exact remote PTY PID retained);
   - Cross-project center drop rejection (Remote A → Local, Remote A → Remote B);
   - Remote-SSH standalone → Working Area combine and Working Area → standalone detach (verifying dirty remote buffers + exact remote PTY PID preserved, zero substitute shell).
5. Fix any confirmed Remote-SSH defects, add Tier-1 regression tests, and re-verify.
6. Clean up `/tmp/vscodium-deep-test-<uuid>` on `homeserver` and confirm zero residual test folders or orphan test processes (`ls` + `ps` check), logging exact cleanup verification for Phase 06's report.

## Verification Checks

- Pre-flight confirms SSH reachability and exact client/server `commit` parity on `homeserver`.
- Phase 05 private-desktop receipts pass with `0` safety violations, `0` visible windows, and `protocolCommandUnchanged: true`.
- Cleanup check on `homeserver` confirms `/tmp/vscodium-deep-test-<uuid>` is absent and no test processes remain.
