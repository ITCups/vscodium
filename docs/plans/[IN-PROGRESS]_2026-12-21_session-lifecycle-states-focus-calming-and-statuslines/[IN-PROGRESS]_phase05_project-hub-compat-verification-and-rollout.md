# Phase 05 — Project Hub Fallback Parity, E2E Verification & Staged Multi-Repo Rollout

## Goal & Scope

Update `project-hub`'s fallback state table for full offline/older-server parity with the 13-state taxonomy, execute staged rollout across all 5 repositories in safe dependency order, run end-to-end verification across both local Windows and Remote-SSH Linux sessions, and publish the updated VSCodium build to Project Hub.

## Target Repos & Codebase Anchors

- **`project-hub`** (`phub path project-hub`):
  - `web/src/trackerLook.ts` — add `completed`, `aborted`, and `limit` entries to `FALLBACK_STATES` (matching `agent-tracker`'s `STATES`), keep `isBackground()` and dynamic `vocabOf()` tests passing
  - `web/src/trackerLook.test.ts` — extend unit tests covering the new fallback states
  - `CHANGELOG.md`
- **`vscodium`** (this repo):
  - `docs/usage.md` — document the 13-state indicators, latched focus calming, `Completed → Idle` dwell/keypress rules, and `Waiting for processes` breakdown
  - `CHANGELOG.md` (if present) / `scripts/publish_hub_release.py` — package and publish updated `VSCode-win32-x64` to Project Hub (`python scripts/publish_hub_release.py --package-win32-zip --auto-bump-patch`)
- **Staged rollout order:**
  1. `agent-tracker` (live server deployment — consult `live-system-safety` and `docs/targets/` first; additive migration `0021` + service restart + smoke check on `/api/app/bootstrap`, `/api/app/ws`, and `/api/app/sessions/{id}/attended`)
  2. `hub-notifier` (rebuild/install desktop client, verify `editor-bridge.json` + `attended-sessions.json` creation and upstream `attended` sync)
  3. `ai-agents` (commit, refresh local Windows `agy`/`omp` install and Remote-SSH Linux install)
  4. `vscodium` (refresh `patches/90-project-multiplexer.patch`, rebuild `VSCode-win32-x64`, publish to Project Hub via `scripts/publish_hub_release.py --package-win32-zip --auto-bump-patch`)
  5. `project-hub` (update `trackerLook.ts` fallback table + tests, deploy/release per `project-hub`'s `AGENTS.md`)

## Ordered Implementation Steps

1. **Update `project-hub` fallback state vocab (`web/src/trackerLook.ts` & `trackerLook.test.ts`):**
   - Add `completed` (`ok`, `check_circle`), `aborted` (`muted`, `cancel`), and `limit` (`warn`, `data_usage` / `warning`) to `FALLBACK_STATES`.
   - Verify `SidePanel.tsx` renders dynamic states from `agent-tracker` without clipping or unstyled badges.
2. **Stage 1–3 backend, notifier, and harness rollout:**
   - Deploy `agent-tracker` migration `0021` and server update (following `live-system-safety` and `docs/targets/`).
   - Deploy updated `hub-notifier` desktop app and confirm loopback bridge handshake + `attended-sessions.json` writes.
   - Refresh `ai-agents` on local Windows and Remote-SSH Linux so both `agy` and `omp` emit `stop_outcome`, `waiting_async`, `OSC 6337 state=exit`, and render the updated statuslines.
3. **Stage 4 VSCodium build & Project Hub release publish:**
   - Sync `patches/90-project-multiplexer.patch`, update `docs/usage.md`, rebuild `VSCode-win32-x64`, and publish via `python scripts/publish_hub_release.py --package-win32-zip --auto-bump-patch` (per `vscodium` `AGENTS.md` standard rollout rule).
4. **End-to-end changed-path smoke (local Windows + Remote-SSH Linux):**
   - Verify all 6 critical user journeys across both `agy` and `omp`:
     1. Unseen `Completed` persists past 5 min, then flips to `Idle` in VSCodium + statusline after ~1.5s focused dwell (locally <3s via `attended-sessions.json`, over Remote-SSH within ~4–5s via bounded poll).
     2. Turn completing while terminal is *already focused* stays `Completed` until keypress or blur→refocus.
     3. `Approval` / `Question` / `Review` pulses until focused, then latches calm across tab icon, split pane, and Working Area tile outer border even after clicking away (and dismisses Hub Notifier's floating popup), while keeping the static amber highlight until answered; a second `Needs Input` terminal in the same tile keeps the tile border pulsing until also focused.
     4. Background build / subagent / `schedule` timer shows `Waiting for processes` (teal `◷` + waiter breakdown in tooltip/statusline), distinct from `Working` (blue spinner), and does not false-alarm as `Stalled?` at 11 minutes.
     5. `Ctrl+C` abort shows `■ Aborted` until next prompt/keypress; clean CLI exit shows sticky `⏹ Ended` while persistent broker detach clears the tab back to plain shell.
     6. Marking a `Done` thread read in Hub Notifier clears `Completed` → `Idle` in VSCodium and statuslines.

## Caveats & Edge Cases

- **Never use manual directory swap as default rollout:** Follow `vscodium/AGENTS.md` and publish to Project Hub so installed VSCodium instances auto-update cleanly.
- **Check Remote-SSH server commit parity:** If `product.json` commit changes during the VSCodium rebuild, verify whether Linux Remote-SSH server packaging is needed (usually unchanged for pure workbench/renderer patch updates, but always verify `product.json` commit parity before publishing).
- **Avoid double-deploying while another session holds a lock/clash:** Check active `agent-tracker` locks and `git status` across touched repos before committing/deploying.

## Potential Gaps & Pitfalls

- **Pitfall: Remote-SSH Linux checkout still runs old `ai-agents` install while local Windows runs the new one.**
  - *Recommendation:* Explicitly refresh `ai-agents` on the Remote-SSH host as part of Stage 3 and verify `agy/statusline.py` + `omp/extensions/statusline.ts` versions on both machines during E2E smoke.
- **Pitfall: `agent-tracker` live deployment requires `live-system-safety` pre-flight.**
  - *Recommendation:* Read `live-system-safety` and `agent-tracker`'s `docs/targets/` immediately before Stage 1, and verify backup/additive migration safety before running any remote command.

## Automated Regression Tests

- `project-hub`: `web/src/trackerLook.test.ts` (new fallback states + dynamic vocab precedence).
- Re-run all new regression tests across `agent-tracker`, `hub-notifier`, `ai-agents`, and `vscodium` before tagging/publishing.

## Verification Checks

- `project-hub` web unit tests pass (`trackerLook.test.ts` and `SidePanel.test.ts`).
- `vscodium` `python -m unittest discover -s scripts -v` passes and `publish_hub_release.py --dry-run` succeeds before live publish.
- Record concrete E2E smoke receipts (local Windows + Remote-SSH Linux, `agy` + `omp`) in this phase file before marking completed.

## Rollout & Verification Status (2026-12-21)

- **All 5 repositories committed, verified, pushed (`0 ahead / 0 behind`), and independently validated (`completion_validator`: PASS after repairing all 6 initial findings):**
  1. **`agent-tracker`** (`main` @ `b24a542`, code `9bd2510` + `94d59e8`):
     - Verified: `ruff check` + `ruff format --check` clean; `pytest tests/test_app_ws_session_states.py -v` **9/9 passed**.
     - Live deployed on `itcupsserver`: 6-file exact-base overlay `agent-tracker:latest` (`sha256:1d1c95289e73...`, rollback tag `agent-tracker:pre-session-lifecycle-20261221`, receipt in `docs/targets/home-server.md`); `tracker` `(healthy)`, live PG `schema_migrations` row `21` (`0021_session_outcome_and_attended.sql`) with all 4 additive columns, live `/api/app/bootstrap` includes `completed`/`aborted`/`limit`, and live `/api/app/ws` streams `48` sessions with `detail_state`, `stop_outcome`, `attended_at`, `attention_since`, and `wait_summary` (`keys_ok=True`).
  2. **`hub-notifier`** (`main` @ `5457f57`, `0.14.1+21`):
     - Verified: `flutter analyze` 0 issues; `flutter test test/editor_bridge_test.dart test/store_session_states_test.dart` **3/3 passed**.
     - Built Windows release & published `hub-notifier-0.14.1-setup.exe` (`13.16 MB`) to Project Hub (`phub release publish hub-notifier`). Running desktop instance (`0.14.0`) left uninterrupted for owner update.
  3. **`ai-agents`** (`main` @ `8e42ab5`, `v1.39.3`):
     - Verified: `tests/test_terminal_osc.py`, `antigravity/tests/test_statusline_lifecycle.py`, and `antigravity/tests/test_exporter.py` **27/27 passed** (native Python).
     - Published `ai-agents-1.39.3-bundle.tar.gz` (`sha256:9975f5c417b7...`) to Project Hub and installed cleanly (`agy` + `omp`) on **both** Windows workstation (`itcupsws`) and Linux home server (`itcupsserver`).
  4. **`vscodium`** (`master` @ `d34db24`, published `v1.143.17974`, vscode commit parity `e646868227c3`):
     - Verified: `npm run transpile-client` + `npm run typecheck-client` exit 0; **8/8** Node mocha tests, **12/12** (+ **17/17** initial + **10/10** multiplexer UI) Electron renderer tests, and **19/19** `scripts/` tests (including Linux & Windows patch layering and custom `vscode/` byte parity).
     - Rebuilt `VSCode-win32-x64` (`e646868227c3`) and published `vscodium-1.143.17974-win32-x64.zip` (`288.6 MiB`, `sha256:147e79ede244...`) to Project Hub for automatic desktop rollout.
  5. **`project-hub`** (`main` @ `4ac69f5`):
     - Verified: `vitest run src/trackerLook.test.ts src/components/SidePanel.test.ts` **9/9 passed**.
- **Remaining before marking Phase 05 `[COMPLETED]_`:**
  - Owner installs/restarts `hub-notifier` (`0.14.1`) and clicks **Restart to Update** in VSCodium (`v1.143.17974`) via Project Hub, then visually spot-checks the live terminal lifecycle states & latched pulse-off across local Windows and Remote-SSH Linux sessions.
