# Domain Findings — Reliability & Multi-Process Lifecycle Sync

### F-001 — Delayed `/api/telemetry` `structural_flush` overwrote `waiting_bg`/`aborted`/`limit`/`error` with `completed` (`done`)

- **Domain:** reliability
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved
- **Evidence:** Live reproduction on `CryptRaider` session `59139d1d-78ac-4a24-a89b-ce77b1d0ac40` (`seq=10320`, `10327`, `10351`) and TimescaleDB `history.events`: 10–21s after `Stop(fullyIdle=False, waitSummary='1 cmd')` transitioned the session to `waiting_bg`, `exporter.maintenance()` flushed a spooled `agent_end` (`kind='stop'`, `source='antigravity_native_event'`) to `POST /api/telemetry`, where `app/telemetry.py:_presence()` invoked `sessions.record_event(kind='stop')` without `observed_at` (using `db.now()`), resetting `awaiting_async=False, stop_outcome='completed'`.
- **Impact:** Active `agy` and `omp` sessions waiting on background builds, subagents, or timers falsely flipped to green `✓ 1 completed` on tile headers, utility badges, and terminal tabs, and double-incremented `turn_n` on prompts.
- **Recommendation:** Skip redundant `sessions.record_event()` calls in `app/telemetry.py:_presence()` for native event sources (`antigravity_native_event`, `antigravity_native_hook`, `omp_native_event`), stop spooling `kind='stop'` telemetry envelopes when `agent_end` has `awaiting_async_work`/`will_continue` in `shared_runtime/tracker_core/telemetry.py` and `oh-my-pi/tracker_bridge.py`, and forward `observed_at`/`awaiting_async`/`stop_outcome` for telemetry-only harnesses. (Resolved with unit + PG17 integration + 325-row Matrix A coverage.)

### F-002 — `ordinary_unmanaged` Atlas 30s lease expiry marked live sessions `ended` (`done`) and bricked renewals with HTTP `403`

- **Domain:** reliability
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved
- **Evidence:** Live `history.events` on `59139d1d` at `1797907192` (`+25s` after `seq=10327`) and local `atlas-collector.json` (`rejected_status: 403`): `exporter.maintenance()` polled 40+ stopped child subagents sequentially (>30s) and hit an undefined `machine` `NameError` in `native_host.tick`; when the 30s passive `ordinary_unmanaged` `native_hosts` lease expired, `app/native_controls.py:check_idle_watchdog()` stamped `sessions.ended_at`, flipping the session to `done` and rejecting subsequent renewals with `403`.
- **Impact:** Any `exporter.maintenance()` delay >30s prematurely marked live `agy`/`omp` sessions `ended` (`done` in VSCodium) and permanently wedged local Atlas process-tree telemetry for that session.
- **Recommendation:** Retire expired `ordinary_unmanaged` `native_hosts` rows in `check_idle_watchdog()` without stamping `sessions.ended_at` (preserving session-end enforcement for `managed_host`), clear `ended_at = NULL` on `waiting_async` in `app/sessions.py`, fix `machine` in `antigravity/exporter.py` while skipping stopped child subagents, and back off/re-enroll transient `403`/`409`/`422` statuses in `atlas_collector.py`. (Resolved and verified.)

### F-003 — In-process child subagents hijacked parent `OSC 6337` & `VSCODIUM_TERMINAL_ID` and polluted `session_states`

- **Domain:** reliability
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved
- **Evidence:** Live reproduction on `aai_vehicle_ltn` (`35f57bef-a0b3-4f5c-97b1-44e26b81432a`, terminal `562ac92d`): spawned `completion_validator` subagent `fb71d148` inherited `VSCODIUM_TERMINAL_ID` and emitted `OSC 6337 state=attach` to `CONOUT$`, rebinding VSCodium's tab from `35f57bef` to idle subagent `fb71d148` (`• bash` grey dot while `35f57bef` was `Waiting | 1 cmd`) and adding 30+ stale subagent `done` rows to `/api/app/ws`.
- **Impact:** Spawning any subagent in `agy` or `omp` detached the terminal tab from the parent session's lifecycle state, hiding `Waiting`, `Working`, and `Needs Input` indicators on subsequent turns.
- **Recommendation:** Block `OSC 6337` emission and `VSCODIUM_TERMINAL_ID` stamping for in-process subagents across `antigravity/hooks.py`, `shared_runtime/tracker_core/lifecycle.py`, and `oh-my-pi/extensions/tracker-runtime.ts` (allowing `initiated_by == 'session'`), re-assert main-session `OSC 6337` on `PreInvocation`/`before_agent_start`/`Stop`, exclude in-process subagents in `app/session_attention.py:session_attention_rows()`, and prefer non-subagent/non-ended sessions with `pushBindings` self-healing in VSCodium `terminalAttention.ts` & `terminalAttentionService.ts`. (Resolved and verified.)

### F-005 — Runtime `state_dir` `destination_lock` calls omitted `wait=2.0`, silently dropping parallel `PreToolUse`/`PostToolUse`/`Stop` hook updates

- **Domain:** reliability
- **Severity:** medium
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved
- **Evidence:** Caught during `Depth: deep` 8-worker × 40-event concurrent `hooks.queue_tracker` stress probe (`PermissionError` -> `ValueError: Another ecosystem install/removal holds this destination lock` at `shared_runtime/safety.py:84` via `antigravity/hooks.py:1229, 1362, 1408, 1585`, swallowed by `except (..., ValueError): pass` at `hooks.py:1380, 1391`). `exporter.py`, `monitor.py`, `native_host.py`, and `wrap.py` also had un-waited `destination_lock(state_dir)` calls alongside `wait=2.0` sites.
- **Impact:** Parallel tool calls in a single turn or brief overlap with 5s `exporter.py` outbox archiving silently dropped `active_waiters` (`invoke_subagent`/`run_command`/`schedule`), `question_pending`, or `Stop`/`PreInvocation` outbox records.
- **Recommendation:** Pass `wait=2.0` on all 10 runtime `state_dir` `safety.destination_lock(..., wait=2.0)` acquisitions across `hooks.py`, `exporter.py`, `monitor.py`, `native_host.py`, and `wrap.py` (keeping `wait=0` only in `install.py`), and retain `test_concurrent_queue_tracker_waits_for_lock_without_dropping_events` in `antigravity/tests/test_statusline_lifecycle.py`. (Resolved; `320 / 320` concurrent events pass with monotonic sequences `1..320`.)
