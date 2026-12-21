# Phase 01 — Agent Tracker Live Session-State Deltas on `/api/app/ws`

## Goal & Scope

Extend `agent-tracker`'s existing device-authenticated WebSocket (`WS /api/app/ws`) so Hub Notifier receives real-time (~1s) live session attention states (`input`, `fail`, `done`, `stall`, `work`, `idle`) for every active session — including sessions currently `working` that have not yet emitted any notification thread.

## Target Repo & Codebase Anchors

- **Project:** `agent-tracker` (`phub path agent-tracker`)
- **Files touched:**
  - `app/appapi.py` — `app_ws` (`@router.websocket("/ws")`), `thread_rows`, `session_block`, `SESSIONS_S`, `POLL_S`
  - `app/state.py` — canonical session state derivation (`waiting`, `working`, `stalled?`, `idle`, `background`, `background?`, `ended`) and `NEEDS_KINDS`
  - `app/api.py` — optional `terminal_id` metadata field acceptance on session heartbeat/activity payloads (for `VSCODIUM_TERMINAL_ID` fallback)
  - `tests/test_appapi.py` (or new `tests/test_app_ws_session_states.py`) — automated unit & WebSocket tests
  - `CHANGELOG.md`, `README.md` (and `docs/capabilities/` if supported capability promises change)

## Ordered Implementation Steps

1. **Define canonical attention projection helper** in `app/appapi.py` (reusing `app/state.py` session state derivation and `thread_rows` lane/open-ask/unread logic):
   - Query active owner-scoped sessions (`ended_at IS NULL` OR `ended_at >= now - 300`, `last_seen >= now - SESSIONS_S`), joined with their latest non-dropped notification thread (`thread_key = 'session:' || s.id`) and project slug/machine.
   - Map `(derived_session_state, thread_lane, latest_kind, open_ask, unread, dismissed)` deterministically to `attention`:
     - `input`: `derived == 'waiting'` OR (`thread_lane == 'needs'` AND not dismissed AND `latest_kind` in ask/permission/clash kinds)
     - `fail`: `latest_kind` in failure/interrupted kinds AND unread/unresolved
     - `done`: `derived == 'idle'` AND (`thread_lane == 'unread'` OR recent unacknowledged `stop` event)
     - `stall`: `derived in ('stalled?', 'background?')`
     - `work`: `derived in ('working', 'background')`
     - `idle`: otherwise (including dismissed/read idle sessions and ended sessions)
   - Respect project privacy flags (`no-logs`, `metadata-only`): redact/omit `summary` text when restricted, emitting only generic state labels.
2. **Add `session_states` frames to `app_ws`:**
   - Immediately after `websocket.accept()`, emit `{"t": "session_states", "full": true, "sessions": [...]}` for the authenticated owner's active sessions.
   - Maintain a per-connection fingerprint map `{session_id: tuple_of_emitted_fields}` inside `app_ws`'s 1s loop; compute only changed/new entries and disappeared `removed` session IDs, sending `{"t": "session_states", "full": false, "sessions": [...], "removed": [...]}` only when non-empty.
3. **Add lightweight `terminal_id` fallback field (optional metadata):**
   - Accept optional bounded `terminal_id` (UUID string, max 64 chars) on session start/activity ingestion in `app/api.py` / `sessions` metadata (non-breaking additive column or JSON metadata), and include `terminal_id` in `SessionAttentionRow` when present so VSCodium can fall back to `VSCODIUM_TERMINAL_ID` if OSC hasn't fired yet.
4. **Update docs & changelog** per `agent-tracker`'s `AGENTS.md` checklist.

## Caveats & Edge Cases

- **Backward compatibility:** Existing Hub Notifier versions ignore unknown `t` message types on `/api/app/ws` — verify in `hub-notifier` (`store.dart`) that unknown `t` values are silently ignored before deploying.
- **Dismissed / snoozed parity:** If the owner dismisses or snoozes a `needs` thread in Hub Notifier, `attention` must drop out of `input` immediately on the next delta so VSCodium doesn't stay lit after dismissal.
- **No thundering queries:** Keep the 1s `app_ws` query indexed and single-shot per owner (no N+1 per session); limit `sessions` snapshot to recent active sessions (`last_seen >= now - 86400`, capped e.g. at 200 most recent).
- **Time-based transitions (`working` → `stalled?` → `idle`):** Because state derivation depends on `now - last_seen`, evaluating the fingerprint inside the 1s poll loop naturally emits transitions even when no new DB write occurred.

## Potential Gaps & Pitfalls

- **Pitfall: Session ends cleanly (`ended_at` set) while unread `stop` notification exists.**
  - *Recommendation:* Keep recently ended sessions (e.g. `ended_at >= now - 300` or with unread thread) in `session_states` as `done`/`fail` until read or aged out, then emit them in `removed`.
- **Pitfall: Duplicate/conflicting status when a session resumes (`PreInvocation` / tool call) before its previous `stop` notification is marked read.**
  - *Recommendation:* Active `working` state MUST take precedence over an older unread `stop` (`done`), while an open unanswered `question`/`permission` (`waiting`) still takes precedence over `working`.
- **Pitfall: Live home-server deployment safety.**
  - *Recommendation:* Consult `live-system-safety` and `agent-tracker`'s `docs/targets/home-server.md` before deploying; test migrations/queries locally against the repo's test DB first.

## Automated Regression Tests

- `tests/test_app_ws_session_states.py`:
  - Initial `session_states` full snapshot delivered on `/api/app/ws` connect (owner-scoped; foreign owner sessions excluded).
  - Silent `working` session (zero notification rows) appears as `attention: "work"` and transitions to `done` on `stop`, `input` on `question`/`permission`, `fail` on failure, and `idle` when marked read or dismissed.
  - Delta emission only sends changed sessions and emits `removed` when a session ages out/ends cleanly.
  - Project privacy flags (`metadata-only` / `no-logs`) redact `summary` in `session_states`.

## Verification Checks

- Run `agent-tracker`'s test suite for `appapi` and the new WebSocket tests (`pytest tests/test_app_ws_session_states.py tests/test_appapi.py` via project `.venv`).
- Verify zero regressions on existing `/api/app/ws` thread delivery tests.
