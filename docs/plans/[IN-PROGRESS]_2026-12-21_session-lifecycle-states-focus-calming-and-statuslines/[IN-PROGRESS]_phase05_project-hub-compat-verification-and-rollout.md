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
