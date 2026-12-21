# Phase 03 — AI-Agents `agy` & `omp` Outcomes, Async Waits, OSC `exit` & Statuslines

## Goal & Scope

Align both `agy` and `omp` harnesses in `ai-agents` with the canonical 13-state model: emit `stop_outcome` (`completed | aborted | error | limit`) and `agy` async-wait transitions to `agent-tracker`; distinguish clean CLI exit (`OSC 6337 state=exit`) from persistent broker detach (`state=detach`); add the missing states (`Completed`, `Waiting`, `Question`, `Aborted`, `Limit`) to `antigravity/statusline.py`; and wire the hybrid attendance mechanism (local `attended-sessions.json` watermark + bounded ~3–5s poll while in unseen `Completed`/`Failed`/`Limit`) into both `agy` and `omp` statuslines.

## Target Repo & Codebase Anchors

- **Project:** `ai-agents` (`phub path ai-agents`)
- **Files touched:**
  - `shared_runtime/terminal_osc.py` — add `format_exit(session_id, agent)` emitting `OSC 6337;session=<uuid>;agent=<agy|omp>;state=exit`, keeping `format_detach()` for broker detach (`terminal-broker` / `omp-atlas-attach`)
  - `shared_runtime/tracker_core/lifecycle.py` — pass `stop_outcome` (`completed | aborted | error | limit`) on `post("stop", ...)`; handle `awaiting_async_work == True` on `agent_end` by posting `waiting_async` (with active waiter summary/counts, respecting privacy flags) instead of silently leaving `agent-tracker` in `working`
  - `antigravity/hooks.py` & `antigravity/exporter.py` — record local turn-outcome & async-wait metadata (`last_outcome`, `last_stop_at`, `awaiting_async`, `active_waiters`, `question_pending`) in `state_dir/<session_id>.json`; track non-daemon background `run_command` and `schedule` invocations alongside `invoke_subagent`; emit `OSC 6337 state=exit` on clean session shutdown; map `terminationReason` (`NO_TOOL_CALL` → `completed`, `USER_CANCELED` → `aborted`, token/quota limit → `limit`, other → `error`)
  - `antigravity/service.py` / `antigravity/monitor_delivery.py` — add bounded ~3–5s attendance check (`GET /api/sessions/{id}/attendance`) ONLY for sessions whose local state is unseen `completed`/`error`/`limit` (`attended_at < last_stop_at`), writing updated `attended_at` into `state_dir/<session_id>.json` and stopping immediately once `attended_at >= last_stop_at` or a new turn begins
  - `antigravity/statusline.py` — extend `STATES` with `completed` (`✓ Completed`), `waiting_bg` (`◷ Waiting`, magenta/violet accent matching VSCodium `violet-async-distinct`), `question` (`? Question`), `aborted` (`■ Aborted`), `limit` (`⊘ Limit`), `ended` (`⏹ Ended`); read local `attended-sessions.json` watermark (read-only, zero network calls) + `state_dir/<session_id>.json` `attended_at` to transition unseen `Completed`/`Failed`/`Limit` → `○ Idle`; render active-waiter breakdown (`workers / cmds / timers`) when in `Waiting`
  - `oh-my-pi/extensions/statusline.ts` — align glyphs/labels with canonical 13-state model (`⊘ Limit`, `■ Aborted`, `✓ Completed`, `◷ Waiting`); read local `attended-sessions.json` watermark and `tracker:local-health` `attended_at` so unseen `completed`/`error`/`limit` transition to `○ Idle` (guarding already-focused turns via `lastStopAt` timestamp comparison); keep `aborted` until next prompt or keypress
  - `oh-my-pi/extensions/tracker-runtime.ts` & `oh-my-pi/tracker_bridge.py` — pass `stop_outcome` on `agent_end`; while session is in unseen `completed`/`error`/`limit`, schedule a bounded ~4s `attendance` check through `tracker_bridge.py` (`GET /api/sessions/{id}/attendance`), emitting updated `attended_at` on `tracker:local-health` and cancelling the timer immediately once attended or on `before_agent_start`
  - Unit tests: `antigravity/tests/test_exporter.py`, `antigravity/tests/test_statusline.py` *(new or extend)*, `oh-my-pi/tests/test_statusline.py`, `shared_runtime/tests/test_tracker_core.py`, `shared_runtime/tests/test_terminal_osc.py`

## Ordered Implementation Steps

1. **OSC 6337 `state=exit` vs. `state=detach` (`shared_runtime/terminal_osc.py` + callers):**
   - Add `format_exit(session_id, agent)` and `emit_exit(...)` for clean CLI exit (`SessionEnd` / `session_shutdown`), keeping `emit_detach()` strictly for broker client detach (`terminal-broker/client.cjs` / `omp-atlas-attach`) where the agent keeps running in the background.
2. **Outcome & async-wait lifecycle events (`shared_runtime/tracker_core/lifecycle.py`):**
   - On `agent_end`:
     - Map `completion_status` (`stop` → `completed`, `aborted` → `aborted`, `length`/`limit` → `limit`, `error` → `error`) and include `stop_outcome` in `post("stop", text="", stop_outcome=...)`.
     - When `awaiting_async_work is True` and `will_continue is True` (or `agy` `Stop(fullyIdle=False)`): post `waiting_async` with bounded `wait_summary` (e.g., `"2 workers, 1 cmd"`, redacted when private) so `agent-tracker` immediately shows `waiting_bg` instead of `working` → `stalled?`.
     - When `is_main` and `completion_status == "error"` or `"limit"`: emit appropriate outcome without falsely sending `session_complete` ("Finished responding").
3. **AGY hooks, exporter, bounded attendance poll, and `statusline.py`:**
   - In `antigravity/hooks.py`:
     - On `PreInvocation`: clear `last_outcome`, `awaiting_async`, `question_pending`, `active_waiters` stale state, and update `turn_started_at`.
     - On `PreToolUse` / `PostToolUse`: track `ask_question` (`question_pending`), `ask_permission`, `invoke_subagent`, non-daemon background `run_command` (when `IsDaemon` is not true and async/background), and `schedule` timers (`active_waiters` counts, never storing raw commands/secrets).
     - On `Stop`: if `fullyIdle is False`, set `awaiting_async = True` (preserving waiter counts); if `fullyIdle is True` (or `USER_CANCELED`), set `awaiting_async = False`, `last_outcome = <completed|aborted|error|limit>`, `last_stop_at = now`.
   - In `antigravity/service.py` / `monitor_delivery.py`:
     - Maintain a small in-memory set of local sessions with `last_outcome in ("completed", "error", "limit")` and `attended_at < last_stop_at` (within 24h); poll `GET /api/sessions/{id}/attendance` every ~4s (batched or per active unseen session, max 10) and write `attended_at` back to `state_dir/<session_id>.json` once updated, then remove from the poll set.
   - In `antigravity/statusline.py`:
     - Add read-only helper `_read_local_attended(ident)` reading `%LOCALAPPDATA%\hub_notifier\attended-sessions.json` (Windows) / `$XDG_RUNTIME_DIR/hub-notifier/attended-sessions.json` (Linux) with strict size cap (64 KiB) and symlink refusal (`os.lstat`).
     - Compute `effective_attended = max(session_state.get('attended_at', 0), local_attended)`.
     - Resolve Row 2 state in priority order: `approval` → `question` → `reviewing` → `working`/`tool_use` → `waiting_bg` (if `awaiting_async` or running subagents while idle) → `authenticating`/`initializing` → unseen `error`/`limit`/`completed` (when `last_stop_at > effective_attended`) → `aborted` (when `last_outcome == 'aborted'`) → `idle`.
     - Render active waiter breakdown beside `◷ Waiting` (e.g., `◷ Waiting (2 workers, 1 cmd)`).
4. **OMP statusline & tracker bridge (`oh-my-pi/extensions/statusline.ts`, `tracker-runtime.ts`, `tracker_bridge.py`):**
   - Record `outcomeAt` (Unix epoch seconds) when `agent_end` sets `outcome` to `completed | error | limit | aborted`.
   - Read local `attended-sessions.json` watermark (cached by `mtime` so 200ms/3s renders do zero unnecessary disk reads) + `collector.attended_at` from `tracker:local-health`.
   - When `outcome` is `completed | error | limit` and `max(localAttendedAt, collectorAttendedAt) >= outcomeAt`, render `○ Idle` instead of the unseen outcome. Keep `aborted` visible until `before_agent_start` (or user input/prompt).
   - In `tracker-runtime.ts` + `tracker_bridge.py`: start a bounded ~4s `attendance` timer on `agent_end` ONLY when `outcome` is `completed | error | limit`; cancel immediately on `before_agent_start`, `session_shutdown`, or once `attended_at >= outcomeAt` (or after 24h ceiling).
   - Align `statusline.ts` waiter breakdown (`◷ Waiting (2 jobs: bash 1 / eval 1)` or subagents) and canonical glyphs.

## Caveats & Edge Cases

- **Never block `statusline.py` on network or locks:** `antigravity/statusline.py` is invoked synchronously by `antigravity-cli` on every TUI redraw. Keep `_read_local_attended()` strictly local, read-only, non-locking, capped at 64 KiB, and fail-open (`0` on any `OSError`/`JSONDecodeError`).
- **`agy` daemon commands vs. async waits:** `run_command` with `IsDaemon: true` (dev servers, file watchers) does NOT block turn completion (`fullyIdle: true`). Always clear `awaiting_async` on `Stop(fullyIdle=True)` so an idle session with a running dev server cleanly shows `Completed` → `Idle`, never stuck in `Waiting`.
- **Clock granularity between `outcomeAt` and `attended_at`:** `attended_at` in `agent-tracker` and `attended-sessions.json` uses integer Unix seconds, while JS `Date.now()` is milliseconds. Use integer seconds (`Math.floor(Date.now() / 1000)`) and compare `attendedAt >= outcomeAt` (noting VSCodium's 1.5s dwell naturally guarantees `attendedAt >= outcomeAt` even across second boundaries).
- **Windows headless safety:** Any background helper or bridge call in `ai-agents` must preserve `windowsHide: true` / `CREATE_NO_WINDOW` per user lesson `shell/windows-headless-launch-safety`.

## Potential Gaps & Pitfalls

- **Pitfall: `antigravity-cli` does not re-invoke `statusline.py` while sitting completely idle, delaying visual flip from `✓ Completed` to `○ Idle`.**
  - *Recommendation:* Verify how frequently `antigravity-cli` refreshes its statusline while idle during Phase 03 implementation (it already refreshes on focus/resize/keystroke and periodically). Confirm whether any additional redraw trigger is needed, and document observed refresh cadence in verification notes.
- **Pitfall: Subagent sessions writing `state=exit` or `last_outcome` into parent session state.**
  - *Recommendation:* Keep existing `isSubagent` / `nestingDepth > 0` / `TRACKER_PARENT_SESSION_ID` guards on OSC emission and parent-vs-child state files so subagent completions never overwrite the main terminal's state.
- **Pitfall: Stale `active_waiters` if `PostToolUse` is missed after a crash or cancel.**
  - *Recommendation:* Clear `active_waiters` on `PreInvocation(invocationNum == 0)` and `Stop(fullyIdle=True)` / `USER_CANCELED`, and expire individual waiter entries if older than `HELPER_GONE_S` (3600s).

## Automated Regression Tests

- `shared_runtime/tests/test_terminal_osc.py`: `format_exit` produces valid `state=exit` payload and rejects invalid UUIDs/agents.
- `shared_runtime/tests/test_tracker_core.py`: `agent_end` forwards `stop_outcome` (`completed`, `aborted`, `error`, `limit`) and `awaiting_async_work=True` emits `waiting_async` with privacy-redacted summary when flagged.
- `antigravity/tests/test_statusline.py`:
  - Renders `✓ Completed`, `◷ Waiting` (with breakdown), `? Question`, `! Approval`, `? Review`, `✗ Error`, `⊘ Limit`, `■ Aborted`, `○ Idle`.
  - Flips unseen `Completed`/`Error`/`Limit` → `○ Idle` when `attended_at >= last_stop_at` (from either `session_state` or local `attended-sessions.json`), while keeping `Aborted` until next prompt.
  - Ignores symlinked or oversized `attended-sessions.json` safely.
- `oh-my-pi/tests/test_statusline.py` & `test_tracker_bridge.py`:
  - `completed`/`error`/`limit` flip to `idle` when local watermark or `tracker:local-health` `attended_at >= outcomeAt`; `aborted` stays until next prompt.
  - Bounded attendance poll starts only for unseen `completed`/`error`/`limit` and cancels immediately once attended or on new prompt.

## Verification Checks

- Run targeted Python & Bun test suites in `ai-agents` (`pytest antigravity/tests/ shared_runtime/tests/test_tracker_core.py` and `oh-my-pi` statusline/tracker tests).
- Update `ai-agents` local install (`install-antigravity` / OMP extension sync) when rolling out in Phase 05.
