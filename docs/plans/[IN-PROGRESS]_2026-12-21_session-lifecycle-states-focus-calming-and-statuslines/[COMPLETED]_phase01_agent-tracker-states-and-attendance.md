# Phase 01 — Agent Tracker 13-State Model, `stop_outcome`, `attended_at` & UI/Atlas Sync

## Goal & Scope

Extend `agent-tracker` to persist turn stop outcomes (`completed`, `aborted`, `error`, `limit`), server-side terminal attendance timestamps (`attended_at`), and explicit async-wait signals (`awaiting_async`); derive the canonical 13-state `detail_state` (preserving backward-compatible `attention` buckets); remove the 300s `done` auto-expiry; expose `/api/app/sessions/{id}/attended` and lightweight agent attendance reads; and surface the richer states across Web UI, Atlas, and `/api/app/bootstrap` `STATES`.

## Target Repo & Codebase Anchors

- **Project:** `agent-tracker` (`phub path agent-tracker`)
- **Files touched:**
  - `app/pg_migrations/0021_session_outcome_and_attended.sql` *(new)* — additive columns on `sessions`: `stop_outcome TEXT NOT NULL DEFAULT ''`, `attended_at INTEGER NOT NULL DEFAULT 0`, `awaiting_async BOOLEAN NOT NULL DEFAULT FALSE`, `awaiting_async_summary TEXT NOT NULL DEFAULT ''`
  - `app/migrations.py` — mirror additive columns in SQLite/test schema bootstrap if applicable
  - `app/sessions.py` — handle `stop_outcome` on `kind == "stop"`, `awaiting_async` + `awaiting_async_summary` on `kind == "waiting_async"` (or `stop` with `awaiting_async=True`), clear `awaiting_async` and `stop_outcome` on `kind == "prompt"` / `kind == "resume"`, and record `attended_at` helper
  - `app/state.py` — update `STATES` (published via `/api/app/bootstrap`) with additive entries for `completed`, `aborted`, `limit`, `starting`; keep `session_state()` returning `waiting | working | background | background? | stalled? | completed | aborted | limit | idle | ended` (or keep `session_state` + `session_detail_state` cleanly layered so existing callers never break)
  - `app/session_attention.py` — remove `RECENT_STOP_DONE_S = 300` auto-expiry for unseen `done`/`fail`/`limit`; split `waiting` by `waiting_reason` (`permission` → `approval`, `question` → `question`, `plan_ready` → `review`), emit `waiting_bg` for `background`/`awaiting_async`, emit `aborted`/`limit`/`starting`/`ended`, include `detail_state`, `stop_outcome`, `attended_at`, `attention_since`, `wait_summary` in `SessionAttentionRow` and `attention_signature()`
  - `app/appapi.py` — add `POST /api/app/sessions/{session_id}/attended` (device-key owner-scoped), advance `sessions.attended_at` inside `POST /api/app/read` for `session:<uuid>` thread keys, include new `STATES` in bootstrap
  - `app/api.py` (or `app/web_sessions_routes.py`) — add lightweight agent-authenticated read `GET /api/sessions/{session_id}/attendance` returning `{"attended_at", "last_stop_at", "detail_state", "stop_outcome"}` (and/or include `attended_at` in existing `/api/inbox` / poll response)
  - `app/views.py` & `app/atlas.py` — render `completed` (unseen), `aborted`, `limit`, and `background`/`waiting_bg` cleanly in session cards, sort order, and Atlas node status
  - `tests/test_session_attention.py` & `tests/test_app_ws_session_states.py` — automated regression tests
  - `CHANGELOG.md`, `README.md`

## Ordered Implementation Steps

1. **Additive schema migration (`0021_session_outcome_and_attended.sql` + `migrations.py`):**
   - Add `stop_outcome`, `attended_at`, `awaiting_async`, and `awaiting_async_summary` to `sessions` with safe non-null defaults (`''`, `0`, `FALSE`, `''`).
2. **Ingest turn outcomes and async-wait transitions (`app/sessions.py`):**
   - On `kind == "stop"`: store sanitized `stop_outcome` (`completed | aborted | error | limit`, defaulting to `completed` for legacy callers), clear `awaiting_async = FALSE` and `awaiting_async_summary = ''`.
   - On `kind == "waiting_async"` (or `kind == "stop"` with `awaiting_async: true`): set `awaiting_async = TRUE`, store bounded/masked `awaiting_async_summary` (blank when `no-logs`/`metadata-only`), preserve active locks, and clear `waiting_at` if resolved.
   - On `kind == "prompt"` or `kind == "resume"` (non-idle): clear `stop_outcome = ''`, `awaiting_async = FALSE`, `awaiting_async_summary = ''`.
   - On `kind == "end"`: clear `awaiting_async = FALSE`, keep `ended_at` set.
   - Add `mark_attended(conn, owner_id, session_id, attended_at)` updating `sessions.attended_at = GREATEST(COALESCE(attended_at, 0), %s)` only for sessions owned by `owner_id`.
3. **Derive canonical 13-state `detail_state` (`app/session_attention.py` & `app/state.py`):**
   - Determine `unseen_outcome`: `last_stop_at is not None and int(attended_at or 0) < int(last_stop_at)` (plus `unread > 0` for non-ask threads when `not dismissed and not snoozed`).
   - Map deterministically in priority order:
     - Needs You (`input`): `approval` (`waiting_reason == "permission"` or `latest_kind == "permission"`), `review` (`plan_ready`), `question` (default `waiting`/`open_ask`).
     - Problem (`fail`): `fail` (unread `FAIL_KINDS`, crashed `ended`, or `unseen_outcome` with `stop_outcome == "error"`), `limit` (`unseen_outcome` with `stop_outcome == "limit"`).
     - Unseen Done (`done`): `unseen_outcome` with `stop_outcome in ("", "completed")` (no 300s expiry!).
     - Stale (`stall`): `raw_state in ("stalled?", "background?")`.
     - Active: `work` (`raw_state == "working"` and not `awaiting_async`), `waiting_bg` (`raw_state == "background"` or `awaiting_async`), `starting` (new session before first prompt/tool when explicitly flagged).
     - Stopped/Quiet: `aborted` (`last_stop_at` present and `stop_outcome == "aborted"` and not yet resumed), `ended` (`raw_state == "ended"`), `idle` (everything else, including attended `done`/`fail`/`limit`).
   - Compute `attention_since` (for `input`: `max(waiting_at, latest_at)`; for `done`/`fail`/`limit`/`aborted`: `last_stop_at`; for `ended`: `ended_at`; else `0`) so VSCodium keys latched pulse-off and already-focused guards on the prompt/outcome timestamp rather than heartbeat `updated_at`.
   - Compute `wait_summary` from `background_reason(counted, live, now)` or `awaiting_async_summary`, redacting detail to generic `"N active helpers"` / `"Waiting for processes"` under `metadata-only` / `no-logs`.
   - Keep legacy `attention` bucket mapped cleanly (`approval|question|review` → `input`, `fail|limit` → `fail`, `done` → `done`, `stall` → `stall`, `work|waiting_bg|starting` → `work`, `aborted|idle|ended` → `idle`) so older clients never break.
   - Update `attention_signature()` to include `detail_state`, `stop_outcome`, `attended_at`, `attention_since`, and `wait_summary`.
4. **Expose attendance APIs (`app/appapi.py` & `app/api.py`):**
   - Add `POST /api/app/sessions/{session_id}/attended`: validates owner, calls `sessions.mark_attended`, marks non-ask unread thread read when `observed_state in ("done", "fail", "limit")`, returns `{"ok": true, "attended_at": ...}`.
   - Inside `POST /api/app/read`: for each `session:<uuid>` key marked read (when not an open ask), also call `sessions.mark_attended` with `now` so mobile/desktop feed reads clear `Completed` → `Idle` everywhere.
   - Add `GET /api/sessions/{session_id}/attendance` (agent API key auth) returning compact JSON `{"attended_at", "last_stop_at", "detail_state", "stop_outcome"}`.
5. **Update `STATES`, Web UI, and Atlas (`app/state.py`, `app/views.py`, `app/atlas.py`):**
   - Add `completed`, `aborted`, and `limit` entries to `STATES` with Material Symbols glyphs and kit color tokens (`ok` / `muted` / `warn` / `prob`).
   - Update `views.py` session cards & `atlas.py` node state projection so unseen `completed`, `aborted`, `limit`, and `background` render consistently with VSCodium and `project-hub`.
   - Ensure `session_attention_rows()` keeps recently ended sessions (`RECENT_ENDED_S`) AND unseen-outcome sessions (`last_stop_at IS NOT NULL AND attended_at < last_stop_at`) within the 24h window.

## Caveats & Edge Cases

- **Monotonic `attended_at` clock skew:** Clients on Windows/Linux may have slight clock drift relative to the `agent-tracker` server. Server should clamp incoming `attended_at` or compute `max(int(now), int(sess["last_stop_at"] or 0))` when acknowledging an observed stop so minor client clock skew never leaves `attended_at < last_stop_at`!
- **`awaiting_async` vs. `stalled?`:** A session with `awaiting_async = TRUE` must NOT flip to `stalled?` after `STALLED_S` (10 min); instead treat it like `background` (`HELPER_FRESH_S` = 15 min → `background?` / `stall` only if completely silent with no helper heartbeat or live run).
- **Dismissing vs. attending `Needs Input`:** Focusing a `Needs Input` terminal (`trigger: "focus"`) must NOT mark `open_ask` resolved or flip `approval`/`question`/`review` to `idle`; `attended_at` only clears `done`/`fail`/`limit` outcomes.
- **Privacy flags:** Always check `views.project_flags()` before populating `wait_summary` or `summary`.

## Potential Gaps & Pitfalls

- **Pitfall: Existing sessions in PostgreSQL have `attended_at = 0` and historical `last_stop_at` from hours ago.**
  - *Recommendation:* In migration `0021`, backfill `UPDATE sessions SET attended_at = COALESCE(last_stop_at, 0) WHERE last_stop_at IS NOT NULL AND last_stop_at < EXTRACT(EPOCH FROM NOW())::INTEGER - 300;` so deploying the migration does not suddenly light up 50 old idle sessions from yesterday as unseen `Completed`!
- **Pitfall: Changing `session_state()` return values breaks existing callers expecting only the original 7 strings.**
  - *Recommendation:* Check every caller of `session_state()` (`views.py`, `atlas.py`, `clashes.py`, `handoffs.py`, `tests/`) before expanding its return enum, or keep `session_state()` stable for lifecycle invariants and drive UI/WS display from `derive_attention()` / `detail_state`.
- **Pitfall: Live home-server rollout.**
  - *Recommendation:* Test migration and full pytest suite locally first; consult `live-system-safety` and `agent-tracker`'s `docs/targets/` before touching the live PostgreSQL instance.

## Automated Regression Tests

- `tests/test_session_attention.py`:
  - All 13 `detail_state` derivations (`approval`, `question`, `review`, `fail`, `limit`, `done`, `stall`, `work`, `waiting_bg`, `starting`, `aborted`, `idle`, `ended`) and legacy `attention` compatibility mapping.
  - `done` / `fail` / `limit` persist past 300s (e.g. +3600s) when `attended_at < last_stop_at`, and flip immediately to `idle` once `POST /api/app/sessions/{id}/attended` or `POST /api/app/read` advances `attended_at`.
  - Clock-skew guard ensures server-side `attended_at` always clears the acknowledged `last_stop_at`.
  - `awaiting_async = True` emits `detail_state: "waiting_bg"` (not `work` and not `stall` at +11m) and redacts `wait_summary` on `metadata-only` / `no-logs` projects.
  - Backfill check: pre-existing historical stopped sessions do not spuriously appear as unseen `done`.
- `tests/test_app_ws_session_states.py`:
  - WS delta fires immediately when `POST /api/app/sessions/{id}/attended` flips `done` → `idle`.
  - `GET /api/sessions/{id}/attendance` returns owner-scoped attendance watermark and rejects unauthorized access.

## Verification Checks

- Run targeted tests via project `.venv`: `pytest tests/test_session_attention.py tests/test_app_ws_session_states.py tests/test_appapi.py tests/test_views.py tests/test_atlas.py`.
- Verify `/api/app/bootstrap` returns valid `STATES` JSON and no existing schema/parity tests regress.
