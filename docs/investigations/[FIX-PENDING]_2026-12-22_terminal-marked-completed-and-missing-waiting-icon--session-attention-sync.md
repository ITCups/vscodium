# Investigation: Terminal Marked Completed While Waiting & Missing Terminal-Tab Waiting Icon

- **Opened:** 2026-12-22
- **Area:** `session-attention-sync` (`vscodium`, `ai-agents`, `agent-tracker`)
- **Related Plan:** `docs/plans/[IN-PROGRESS]_2026-12-21_session-lifecycle-states-focus-calming-and-statuslines/`
- **Deep Testing Audit:** `docs/audits/2026-12-22_project-testing/README.md`

## Symptom

In VSCodium Project Multiplexer (`v1.143.17974`/`v1.143.17975`) with `AI-Agents` (`1.39.3`/`1.40.2`), `Hub Notifier` (`0.14.1+21`), and `agent-tracker` (`3.5.0` + migration `0021`):

1. **False `completed` while `Waiting`:** A terminal running `agy` whose statusline displays `Waiting | 1 cmd` (waiting on a background command such as `blender.exe`) flips ~10–25 seconds later to green `✓ 1 completed` on the tile header, green `Terminal [✓ 1]` on the utility bar, and a green `✓` badge on the terminal tab.
2. **Missing waiting icon on terminal tab:** Another terminal running `agy` whose statusline displays `Waiting | 1 cmd` (waiting on `node.exe tools/check.js`) shows no tile pill, no `Terminal` utility badge, and only a 7px muted grey idle dot (`• bash`) on the terminal tab. In addition, the `Waiting` glyph `◷` (`U+25F7`) renders as a missing-glyph tofu box (`▯`) in Windows terminal fonts and is font-fragile at `9.5px` inside VSCodium's `14px` tab circle.

## Live Reproduction & Evidence

Observed and reproduced live on `itcupsws` across both sessions visible in the user's screenshot:

- **Left tile (`CryptRaider`, session `59139d1d-78ac-4a24-a89b-ce77b1d0ac40`, terminal `28b744f4-b8a0-4237-84ec-9d064f6562e2`, zero subagents):**
  - At `seq=10320` (`obs=1797906655`), `seq=10327` (`obs=1797907167`), and `seq=10351` (`obs=1797907648`, `fin=1797907677`), `hooks.py` fired `Stop(fullyIdle=False, waitSummary='1 cmd')`.
  - Local `59139d1d.json` stayed `awaiting_async: true, last_stop_at: 0`, and `lifecycle.py` posted `POST /api/sessions/event` (`kind='waiting_async', wait_summary='1 cmd'`).
  - **10–21 seconds later** (`received_at=1797907698` in `history.events`), `exporter.maintenance()` ran `telemetry.structural_flush()`, posting `POST /api/telemetry` (`series='telemetry_events', kind='stop', obs=1797907677`). Server `app/telemetry.py:_presence()` immediately overwrote `sessions` to `last_stop_at=1797907698, stop_outcome='completed', awaiting_async=False`, flipping `detail_state` from `waiting_bg` to `done` (`✓ 1 completed`).
  - Independently, at `1797907192` (`+25s` after `seq=10327`), `59139d1d`'s 30-second `ordinary_unmanaged` `native_hosts` lease expired between slow `exporter.maintenance()` ticks; `check_idle_watchdog()` executed `UPDATE sessions SET ended_at=1797907192`, projecting `raw_state='ended'` → `detail_state='done'` and bricking subsequent `atlas_collector` renewals with HTTP `403` (`rejected_status: 403` in `atlas-collector.json`).
- **Right tile (`aai_vehicle_ltn`, session `35f57bef-a0b3-4f5c-97b1-44e26b81432a`, terminal `562ac92d-fc10-4191-8616-ec63caf30e70`):**
  - Main session `35f57bef` spawned `completion_validator` subagent `fb71d148-9a61-47b1-912f-a2939ebb8a84` (`parentConversationId=35f57bef`).
  - `fb71d148` inherited `VSCODIUM_TERMINAL_ID=562ac92d` and emitted `OSC 6337;session=fb71d148...;agent=agy;state=attach;writable=1` to `CONOUT$`, overwriting VSCodium `TerminalInstance._agentSessionBinding` from `35f57bef` to `fb71d148`.
  - `fb71d148` completed at `1797904529` and was dwell-acknowledged at `1797905347` (`detail_state='idle'`). When `35f57bef` entered `Stop(fullyIdle=False, wait='1 cmd')` on `invocationNum >= 1`, `hooks.py` did not re-emit `OSC 6337`, leaving terminal `562ac92d` bound to idle subagent `fb71d148` (`• bash` grey dot, zero waiting badge).

## Root Causes

1. **Delayed `/api/telemetry` `_presence()` clobbers 13-state `/api/sessions/event` state (`agent-tracker/app/telemetry.py:1136-1185`, `ai-agents/shared_runtime/tracker_core/telemetry.py:129-132`, `ai-agents/oh-my-pi/tracker_bridge.py:826-830`):**
   - `ANTIGRAVITY_HARNESS.event_source` is `"antigravity_native_event"` and `OMP_HARNESS.event_source` is `"omp_native_event"`. Both harnesses already emit authoritative 13-state transitions via `POST /api/sessions/event`.
   - `telemetry.capture()` mapped `agent_end` to `kind="stop"` even when `awaiting_async_work=True` or `will_continue=True` (and dropped `stop_outcome`).
   - When `structural_flush` delivered `/api/telemetry` 5–20s later, `app/telemetry.py:_presence()` called `sessions.record_event(conn, body, owner)` **without `observed_at`** (defaulting to `db.now()`, bypassing `session_presence.accept_event()` ordering!) and **without `awaiting_async` or `stop_outcome`**, resetting `waiting_bg`, `aborted`, `error`, and `limit` to `stop_outcome='completed', awaiting_async=False` (`done`) and double-incrementing `turn_n` on `prompt`.
2. **`ordinary_unmanaged` Atlas lease expiry marks live sessions `ended` (`agent-tracker/app/native_controls.py:677-697`, `agent-tracker/app/sessions.py:590-591`, `ai-agents/antigravity/exporter.py:539-625`, `ai-agents/shared_runtime/tracker_core/atlas_collector.py`):**
   - `check_idle_watchdog()` stamped `sessions.ended_at = now` whenever any 30s `native_hosts` lease expired — even for passive read-only `ordinary_unmanaged` `atlas_collector` enrollments delayed by multi-session `exporter.maintenance()` loops.
   - `exporter.py` also polled 40+ stopped child subagents sequentially and hit an undefined `machine` `NameError` in `native_host.tick(...)` (swallowed by `except Exception: pass`), causing >30s maintenance cycles and bricking subsequent `atlas_collector` renewals with HTTP `403`.
3. **Subagents hijack parent terminal `OSC 6337` & `VSCODIUM_TERMINAL_ID` and pollute `session_attention_rows` (`ai-agents/antigravity/hooks.py:1175-1211`, `ai-agents/shared_runtime/tracker_core/lifecycle.py:72-88`, `ai-agents/oh-my-pi/extensions/tracker-runtime.ts`, `agent-tracker/app/session_attention.py:310`, `vscodium/.../terminalAttention.ts` & `terminalAttentionService.ts`):**
   - `hooks.py:queue_tracker()` emitted `OSC 6337` and stamped `terminalId` *before* resolving `conversation_api` subagent lineage (`parentConversationId`), and main sessions did not re-emit `OSC 6337` on `invocationNum >= 1` or `Stop` to self-heal hijacked bindings.
   - `tracker-runtime.ts` lacked subagent guards on `emitVscodiumOsc` (`attach` and `exit` / `session_shutdown` parent transport ownership) and omitted `wait_summary` derived from running async `ctx.getAsyncJobSnapshot()` jobs.
   - `session_attention_rows()` emitted in-process child subagents (`parent_session_id IS NOT NULL AND initiated_by IS DISTINCT FROM 'session'`) as standalone 24-hour unseen `done` rows.
4. **Fragile `◷` (`U+25F7`) glyph in Windows terminal fonts & `14px` VSCodium tab icon (`ai-agents/antigravity/statusline.py`, `ai-agents/oh-my-pi/extensions/statusline.ts`, `ai-agents/oh-my-pi/README.md`, `vscodium/.../terminalAttention.ts`, `projectArea.css`, `terminal.css`):**
   - Binary TTF `cmap` scan proved `U+25F7` (`◷`) is absent from `consola.ttf`, `segoeui.ttf`, and `lucon.ttf` (rendering as tofu `▯`), whereas single-cell `◌` (`U+25CC`) is present across `consola.ttf`, `CascadiaMono.ttf`, `CascadiaCode.ttf`, `segoeui.ttf`, and `seguisym.ttf` (updated across both activity and Row-7 peer coordination statuslines), and pure-CSS `::before`/`::after` 12:15 clock hands (`#160c2e` on `#a78bfa`) inside VSCodium's `14px` `.waiting_bg` circles remove font dependency completely.
5. **Additional defects caught and fixed during `Depth: deep` `project-testing` (`docs/audits/2026-12-22_project-testing/`):**
   - **Runtime `state_dir` `destination_lock` `wait=0` contention drops (`F-005`):** `antigravity/{hooks,exporter,monitor,native_host,wrap}.py` had 10 runtime `safety.destination_lock(state_dir)` acquisitions with default `wait=0`, silently dropping parallel `PreToolUse` (`active_waiters`, `question_pending`), `PostToolUse`, and `Stop` hook updates under brief lock contention (`wait=2.0` added).
   - **Light-theme WCAG contrast & `prefers-reduced-motion` gaps (`F-006`):** `projectArea.css`, `terminal.css`, and `multiplexer.css` now define dark-on-light foregrounds (≥ 6.8:1 contrast) for `.monaco-workbench.vs` and `.monaco-workbench.hc-light` attention pills/badges/ended icons and halt infinite pulse/spin animations under `@media (prefers-reduced-motion: reduce)`.

## Fix & Deep Verification Summary

- `agent-tracker` (`a8134c3`, `d1a664b`): `ruff check` + `ruff format --check` clean; `56/56` PG17/TimescaleDB integration + unit tests passed on `homeserver`.
- `ai-agents` (`v1.40.4`): `289` pytest cases + OMP Bun probe passed + 8-worker × 40-event concurrent lock-contention sweep (`320/320` monotonic sequences `1..320`).
- `vscodium` (`v1.143.17976`, `vscode` commit `e646868227c3`): `npm run transpile-client` + `npm run typecheck-client` (`0` errors); `10/10` mocha tests; `19/19` `scripts` tests (`test_patch_layering.py` byte parity + `test_publish_hub_release.py`); `325/325` 3-way Matrix A rows, `64/64` 3-way Matrix B Playwright Chrome rows (`0` `ui_invariant_probe.js` errors, `0` `low_contrast` warnings), `1,000` seeded fuzz cases (`seed=20261222`), and rebuilt `VSCode-win32-x64` bundle verified (`is_subagent`, `U+25CC`, `waiting_bg::before`, zero `U+25F7`).

## Rollout

| Target | Affected? | Fix Deployed | Verified | Date |
| --- | --- | --- | --- | --- |
| `homeserver` (`agent-tracker` `agent_tracker_v3_prep`) | Yes | Yes (`a8134c3` overlay `sha256:708c6ab04f8e...` on `tracker`, `ingest-worker`, `background-worker`) | Yes (`/healthz` 200, 56/56 PG17 tests, 30+ stale subagent rows vanished from live Hub Notifier bridge) | 2026-12-22 |
| `itcupsws` (`ai-agents` `agy` + `omp`) | Yes | Yes (`v1.40.4` via Project Hub bundle + scheduled exporter) | Yes (`59139d1d` `atlas-collector` `403` cleared & re-enrolled; 289 pytest + Bun probe PASS) | 2026-12-22 |
| `homeserver` (`ai-agents` `agy` + `omp`) | Yes | Yes (`v1.40.4` checkout + `ai-agents-antigravity-tracker.service` restarted) | Yes (`systemctl --user is-active` `active`, OMP & AGY integrations applied) | 2026-12-22 |
| `itcupsws` (`vscodium` Project Multiplexer desktop) | Yes | Published to Project Hub (`vscodium-1.143.17976-win32-x64.zip`) | Pending owner **Restart to Update** in running VSCodium instance (keep `[FIX-PENDING]_` until live desktop restart check) | 2026-12-22 |
