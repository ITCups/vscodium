# Security Findings

### F-001 — `workbench.action.workingArea.open` exposes unconfirmed cross-workspace opening and `omp`/`agy` execution to any extension
- **Domain:** security
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** open *(partial: main-process confirmation for `agent` (`omp`/`agy`) execution and `outsideResource` launches resolved in `c19feb0`; unconfirmed cross-workspace `workspaceUri` opening intentionally left open pending owner decision on trusted-caller allowlist vs recurring prompt for Project Hub)*
- **Location:** `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.contribution.ts:91-96,195-225`; `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts:104-127,144-211,230-233` (`patches/90-project-multiplexer.patch:11990-11995,12094-12124,2724-2747,2764-2831,2850-2853`)
- **Promoted-to:** *(none)*
- **Evidence:** `registerAction2` registers `workbench.action.workingArea.open` with no `precondition`, caller allowlist, workspace-trust check, or confirmation prompt, forwarding arbitrary `value` via `sendMultiplexerCommand({ type: 'launch', request: parseWorkingAreaLaunch(value) })`. `MultiplexerMainService.execute()` handles `'launch'` at `multiplexerMainService.ts:230-233` before the multiplexer-owner check (`:269`), bypassing the `shouldBlockOpenable` and `workingAreaExternalAgent` confirmation dialogs enforced for external protocol URLs in `vscode/src/vs/code/electron-main/app.ts:877-885`. `launch()` opens/reuses up to 128 local `file://` or `vscode-remote://ssh-remote+...` workspaces (optionally silently via `focus: 'preserve'`) and sends `vscode:workingAreaLaunchContent`, causing the target workbench (`multiplexer.contribution.ts:210-222`) to spawn a terminal and execute `await instance.sendText(value.agent.provider, true)` (`omp` or `agy`).
- **Impact:** Any malicious or compromised OpenVSX extension (or trusted Markdown command URI) running in an untrusted or separate workspace can silently open arbitrary local/SSH projects and spawn `omp`/`agy` agent CLI sessions inside already-trusted workspaces without user consent, bypassing workspace isolation and the external launch confirmation gate.
- **Recommendation:** Enforce explicit main-process user confirmation inside `MultiplexerMainService.launch()` for `agent` launches and cross-workspace launches originating from untrusted workspaces (or restrict `workbench.action.workingArea.open` to an explicit trusted-caller/user-confirmation boundary), and require `resourceUri` to remain within `workspaceUri` unless explicitly confirmed.

### F-014 — Plaintext unsaved editor contents and live `TerminalTransferSnapshot.token` secrets persist indefinitely in `ProjectCombinationJournal`
- **Domain:** security
- **Severity:** medium
- **Confidence:** confirmed
- **Urgency:** normal
- **Status:** resolved (`860770b` nested `terminal.transfer.token` scrubbing + 7dd1702 `ProjectCombinationJournal.pruneSettled(maxSettled = 20)` bounded retention on `'closed'`/`'rolledBack'`, verified by `projectCombinationJournal.test.ts`)
- **Location:** `vscode/src/vs/platform/multiplexer/electron-main/projectCombinationJournal.ts:20-35`; `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts:478-527,579-583` (`patches/90-project-multiplexer.patch:3824-3839,3098-3147,3227-3230`)
- **Promoted-to:** *(none)*
- **Evidence:** `multiplexerMainService.ts:478-525,579-581` writes `operation.backup`—containing full plaintext unsaved editor text (`state`) and `TerminalTransferSnapshot.token` capability secrets—to `<userDataPath>/Backups/project-combinations/<operationId>.json` and re-persists the full payload on `phase: 'closed'` and `phase: 'rolledBack'` with no cleanup, TTL, or token scrubbing. `projectCombinationJournal.ts:23-25` sets POSIX `0o700`/`0o600` modes, which Windows NTFS ignores (inheriting parent directory ACLs, notably in portable `data/` installs).
- **Impact:** Unsaved sensitive files (e.g., `.env`, keys, tokens) edited in combined/detached projects remain in plaintext on disk indefinitely alongside terminal transfer capability tokens.
- **Recommendation:** Scrub `TerminalTransferSnapshot.token` from journal records on settlement (`closed`/`rolledBack`), and add explicit cleanup or bounded retention for settled plaintext editor backups.

### F-015 — `scripts/publish_hub_release.py` guard gaps: `--verify-only` fails open on missing `sha256`, prefix SHA check, silent `git fetch` failure, missing `git_commit` parity & timeouts
- **Domain:** security
- **Severity:** medium
- **Confidence:** confirmed
- **Urgency:** normal
- **Status:** resolved (`c19feb0`; items 1–5 fixed, item 6 multi-host metadata fallback intentionally retained for server-only build hosts)
- **Location:** `scripts/publish_hub_release.py:48,126-163,194-250,358-371,397-411,632`
- **Promoted-to:** *(none)*
- **Evidence:**
  1. In `check_server_version_guard(..., verify_only=True)` (`:365-371`), `if srv_sha and srv_sha != art.sha256.lower():` silently succeeds with exit `0` when the server manifest omits `sha256` or sets it to `""`/`None`.
  2. `HEX_COMMIT_RE` (`:48`) accepts 7-char SHAs, and `stage_artifacts()` (`:399-407`) never validates `srv_commit` format/length and checks `expected_commit_lc.startswith(srv_commit_lc)`, allowing a truncated or 1-char commit string in server `product.json` to pass even though Remote-SSH `bin/<commit>/` requires exact 40-char SHA parity (`AGENTS.md:73`).
  3. `check_server_version_guard()` (`:358-365`) does not validate `manifest.get("git_commit") == commit` on same-version multi-machine publishes.
  4. `check_git_upstream()` (`:135-149`) runs `git fetch --quiet` with `check=False` and discards errors, and treats non-zero `git rev-list --count HEAD..@{u}` exits as `behind = 0` without warning.
  5. `fetch_server_manifest()` (`:160`) matches substring `"404"` loosely in `r.stderr`, and none of the subprocess invocations (`:136`, `:153`, `:632`) specify a `timeout`.
  6. `resolve_commit_and_version()` (`:205-238`) mixes fallback reads across unrelated files (`VSCode-*/product.json`, `dev/custom-server-support/package.json`, `vscode/package.json`, `upstream/insider.json`).
- **Impact:** Schema drift or missing digests can cause `--verify-only` to falsely confirm integrity; truncated/mismatched commits can be published under a shared `X.Y.Z`; offline/auth `git fetch` errors silently disable the stale-branch guard; hung `git`/`phub` calls block release automation indefinitely.
- **Recommendation:** Fail closed in `--verify-only` unless `srv_sha` is a valid 64-char hex SHA-256 matching local; require exact 40-char commit equality and verify `manifest["git_commit"] == commit` on same-version multi-machine publishes; fail closed on `git fetch`/`@{u}` errors unless `--skip-git-fetch` is set; resolve `(commit, version)` from a single authoritative source; add explicit subprocess timeouts and stricter 404 detection.

### F-024 — Private Project Hub hostname, tokenized `<redacted-pages-host>/p/...` review links, internal SSH alias, and personal paths committed in fork docs
- **Domain:** security
- **Severity:** low
- **Confidence:** confirmed
- **Urgency:** low
- **Status:** resolved (redacted private Project Hub hostname, tokenized `<redacted-pages-host>/p/...` review links, internal SSH alias, and personal paths across all committed investigation, plan, and troubleshooting docs; verified 0 remaining hits across `docs/`)
- **Location:** `docs/investigations/[RESOLVED]_2026-12-03_remote-ssh-bootstrap--custom-server-distribution.md:6,23,39,41-42,44,55`; `docs/investigations/[RESOLVED]_2026-11-30_remote-ssh-install-404--unpublished-custom-build.md:4,35,54`; `docs/troubleshooting.md:106`; `docs/plans/[COMPLETED]_2026-11-29_project-multiplexer-nested-tabs/README.md:78-80`; `docs/plans/[COMPLETED]_2026-11-30_working-area-workflow-integration/README.md:95`
- **Promoted-to:** *(none)*
- **Evidence:** Investigation docs embed a private Project Hub release URL (`https://<redacted>/downloads/vscodium/vscodium-1.143.17954.vsix`), remote account home/build paths (`/home/<redacted>/...`, `<redacted-remote-storage>/...`), workstation MSYS SSH config path (`<redacted-msys-home>/.ssh/config`), and internal SSH alias (`<redacted-ssh-host>`). Plan READMEs also contain four private hosted look-page URLs (`https://<redacted-pages-host>/p/<redacted>/...`, expiring 2026-12-28..30). No credentials, API keys, passwords, or private keys were found.
- **Impact:** Discloses private hosting domains, private review URL tokens (until expiry), account usernames, and machine directory layout if the fork is public or shared.
- **Recommendation:** Redact private domains, review URL tokens, usernames, and machine-specific paths from committed docs if `ITCups/vscodium` is public (or keep machine-specific operational receipts solely under ignored `_review/`).
