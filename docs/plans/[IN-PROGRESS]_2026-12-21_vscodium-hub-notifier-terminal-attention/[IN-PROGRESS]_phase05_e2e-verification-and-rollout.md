# Phase 05 — End-to-End Verification, Documentation & VSCodium Release Publish

## Goal & Scope

Verify the full end-to-end flow across all 4 repos (`agent-tracker`, `hub-notifier`, `ai-agents`, `vscodium`) in live conditions, update user documentation and changelogs, and publish the rebuilt VSCodium desktop build to Project Hub (`slug: vscodium`) per the repository's standard rollout rule.

## Target Repos & Codebase Anchors

- **`vscodium`:**
  - `docs/usage.md` — document Hub Notifier terminal attention indicators, click-to-jump behavior, Smart Split clearing, and `multiplexer.terminalAttention.enabled`
  - `scripts/publish_hub_release.py` — package `VSCode-win32-x64` and publish to Project Hub (`--package-win32-zip --auto-bump-patch`)
  - `patches/90-project-multiplexer.patch` (if maintained in sync with `vscode/` changes)
- **`agent-tracker` (`phub path agent-tracker`):** deploy updated `/api/app/ws` only after passing tests and consulting `live-system-safety` + `docs/targets/home-server.md`
- **`hub-notifier` (`phub path hub-notifier`):** build/install updated Windows desktop build per `.agents/COMMANDS.md`
- **`ai-agents` (`phub path ai-agents`):** verify updated `agy`/`omp` hooks & `terminal-broker` installed on both local Windows workstation and Remote-SSH Linux server

## Ordered Implementation Steps

1. **Cross-repo E2E live smoke verification:**
   - Start updated `hub-notifier` desktop (connected to updated `agent-tracker` `/api/app/ws`) and verify `editor-bridge.json` is written cleanly.
   - Launch rebuilt VSCodium Working Area with:
     - 2+ parallel `agy` and `omp` terminals in a local Windows project tile (split panes + stacked tabs)
     - 2+ parallel `agy` and `omp` terminals in a Remote-SSH Linux project tile (`itcupsserver`)
     - 1 promoted standalone terminal tile in Working Area
     - 1 ordinary standalone VSCodium window with bottom-panel terminals
   - Verify all 6 core scenarios end-to-end:
     1. Live `Working` spinner appears within ~1–2s of starting a turn (even with no notifications yet).
     2. `Needs input` (`ask_question` / permission) lights up the exact tab (`semantic-pills-glow`), pane border pulse, `Terminal` utility tab badge (tested while viewing `Files`), and tile border + right-edge header wash (`header-wash-edge-glow`).
     3. Clicking the Hub Notifier desktop toast or feed row brings VSCodium to foreground (`allowForeground`) and focuses that exact tile → `Terminal` → pane → tab in <200ms.
     4. Focusing a `Needs input` terminal calms its pulse without clearing the badge until answered; answering transitions smoothly to `Working`.
     5. Completing a turn (`Done`) lights up emerald; focusing the terminal for ~1.5s (or pressing a key) clears the badge locally, dismisses Hub Notifier's toast, and marks the `Done` thread read.
     6. Closing a terminal and clicking an older Hub Notifier thread cleanly falls back to focusing/opening the project tile without spawning unsolicited terminals.
   - Verify resilience: stop and restart `hub-notifier` while VSCodium stays open (badges clear on disconnect, restore automatically on reconnect with zero error popups); reload a Working Area window and verify persisted/re-emitted terminal bindings recover cleanly.
2. **Documentation & Changelog updates:**
   - Update `docs/usage.md` in `vscodium` (and `CHANGELOG.md` / `README.md` in each touched repo per its `AGENTS.md` checklist).
3. **Rebuild & publish VSCodium desktop release to Project Hub:**
   - Run `python -m unittest discover -s scripts -v` in `vscodium`.
   - Rebuild `VSCode-win32-x64`, verify dry-run (`python scripts/publish_hub_release.py --package-win32-zip --auto-bump-patch --dry-run --skip-git-fetch`), and publish (`python scripts/publish_hub_release.py --package-win32-zip --auto-bump-patch`) so installed VSCodium instances receive the update via the Project Hub auto-updater extension.
   - Check `product.json` commit parity if a Remote-SSH server rebuild is required.

## Caveats & Edge Cases

- **Client/Server commit parity (`vscodium` `AGENTS.md`):** If rebuilding VSCodium changes the embedded VS Code `commit` SHA in `product.json`, verify matching `server_linux_x64` parity on Project Hub before switching Remote-SSH sessions; if only patched JS/CSS is recompiled without bumping the commit SHA, existing Remote-SSH servers stay compatible.
- **No manual local swap recommendation:** Follow `vscodium`'s standard rollout rule — publish to Project Hub so the auto-updater applies the build cleanly.
- **Independent validation:** Before closing out implementation, run native `completion_validator` against the original user request, look-page picks, and observed checks across all phases.

## Potential Gaps & Pitfalls

- **Pitfall: Remote-SSH `ai-agents` install out of sync with local Windows workstation.**
  - *Recommendation:* Verify both local Windows and `itcupsserver` have Phase 03's `OSC 6337` hooks installed before declaring Remote-SSH verification complete.
- **Pitfall: Windows `AllowSetForegroundWindow` fails if Hub Notifier and VSCodium run at different elevation levels (e.g. one as Administrator).**
  - *Recommendation:* Document matching user-elevation expectation in `docs/usage.md` and verify both run unelevated in normal desktop usage.

## Automated Regression Tests

- Run `python -m unittest discover -s scripts -v` in `vscodium` (publisher guards).
- Re-run each repo's targeted regression suite from Phases 01–04 after final integration tweaks.

## Verification Checks

- All 6 live E2E scenarios observed passing across local Windows, Remote-SSH Linux, promoted tile, and standalone window.
- `publish_hub_release.py --package-win32-zip --auto-bump-patch` succeeds and `phub release info vscodium --json` confirms the published version + SHA-256.

## Rollout Status (2026-12-21)

- **All 4 repos merged, verified, and pushed to `origin` (`0 ahead / 0 behind`):**
  - `agent-tracker` (`main` @ `7f6abdd`) — rebased cleanly onto `v3.4.0`, verified on isolated PG17 (`timescale/timescaledb:latest-pg17`, migrations `1..20`, `pytest tests/test_app_ws_session_states.py -v` **7/7 passed**), rollback pin saved (`agent-tracker:pre-terminal-attention-20261221`, `sha256:807a415f...`), deployed 5-file exact-base overlay to `itcupsserver` (`tracker` recreated `(healthy)`, live PG `schema_migrations` row `20`, live `/api/app/ws` `session_states` `full=True` with 30 sessions, rollout receipt recorded in `docs/targets/home-server.md`).
  - `hub-notifier` (`main` @ `9076abf`, `0.14.0+20`) — rebased cleanly onto `0.13.0`, fixed clean-build `runner/updater/CMakeLists.txt` install destination (`$<TARGET_FILE_DIR:${BINARY_NAME}>`), passed all **354** `flutter test` cases, built & uploaded `hub-notifier-0.14.0-setup.exe` (`13.2 MB`) to Project Hub (`200`), installed locally on Windows, and running (`editor-bridge.json` active on `127.0.0.1`).
  - `ai-agents` (`main` @ `fb34ff1`, includes `v1.38.0` @ `0cd4b24`) — published `v1.38.0` bundle to Project Hub and reinstalled both Antigravity (`install-antigravity`) and OMP (`install-omp`) hooks/runtime on **both** Windows workstation (`itcupsws`) and Linux home server (`itcupsserver`).
  - `vscodium` (`master` @ `e83bbf8`, includes terminal-attention merge `5eaa42a` + published build `v1.143.17967`, commit parity `e646868227c3`).
- **Live E2E transport probe verified (2026-12-21):**
  - Compiled VSCodium `HubNotifierBridgeClient` (`LoopbackWebSocket`) connected live to running Hub Notifier `0.14.0` (`editor-bridge.json`, unauth rejected with `401`) and received live `attention_snapshot` directly from live `agent-tracker` (`28` active sessions: `done: 5, idle: 18, work: 4, input: 1`, including active session `c942f618-ed13-4427-aab6-797ba5d7f97e`).
- **Remaining before marking plan `[COMPLETED]_`:**
  - Restart/update the user's running VSCodium desktop instance via Project Hub's **Restart to Update** prompt (to apply `v1.143.17967`+) and visually confirm the live terminal badges & click-to-jump across open `agy`/`omp` terminals.
