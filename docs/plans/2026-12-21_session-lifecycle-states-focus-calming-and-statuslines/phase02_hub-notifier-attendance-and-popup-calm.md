# Phase 02 — Hub Notifier Attendance Persistence, Local Watermark & Focus Popup Dismiss

## Goal & Scope

Update `hub-notifier` so the desktop bridge and store carry the full 13-state `SessionAttentionRow` fields (`detail_state`, `stop_outcome`, `attended_at`, `wait_summary`), forward `terminal_attended` upstream to `agent-tracker` (surviving restarts and syncing to remote statuslines), maintain an atomic local read-only `attended-sessions.json` watermark file beside `editor-bridge.json` for instant offline-safe local statusline updates, and dismiss floating desktop popups when the user focuses a `Needs Input` terminal in VSCodium.

## Target Repo & Codebase Anchors

- **Project:** `hub-notifier` (`phub path hub-notifier`)
- **Files touched:**
  - `app/lib/api/models.dart` — extend `SessionAttentionRow` with additive `detailState`, `stopOutcome`, `attendedAt`, `attentionSince`, `waitSummary` (defaulting safely for older `agent-tracker` servers) and update `fallbackStates`
  - `app/lib/api/client.dart` & `app/lib/data/backend.dart` — add `markSessionAttended(String sessionId, {required int attendedAt, required String trigger, required String observedState})` calling `POST /api/app/sessions/{id}/attended`
  - `app/lib/data/store.dart` — persist `attended` mutations through the existing offline outbox (`_outbox`), update `acknowledgeSessionAttention` to handle `done | fail | limit`, update `_applyAckSuppression` so server `attended_at` and local watermarks reconcile cleanly, and write/prune local `attended-sessions.json`
  - `app/lib/desktop/editor_bridge.dart` — accept `trigger: "focus" | "dwell" | "input"` and `detail_state` on `terminal_attended`; on `focus` for `approval`/`question`/`review`/`input`, dismiss floating desktop toast (`onDismissToast(threadKey)`) without clearing `openAsk`/`needs`; on `dwell`/`input` for `done`/`fail`/`limit`, call `store.acknowledgeSessionAttention` (which persists locally, writes `attended-sessions.json`, and syncs to `agent-tracker`)
  - `app/lib/notify/desktop_notification_controller.dart` — verify `onDismissToast` closes active floating popups immediately and does not re-toast the same prompt while the terminal is focused
  - `app/test/desktop/editor_bridge_test.dart` & `app/test/data/store_test.dart` — automated unit tests
  - `CHANGELOG.md`, `README.md`

## Ordered Implementation Steps

1. **Extend `SessionAttentionRow` and `fallbackStates` (`app/lib/api/models.dart`):**
   - Add `detailState` (fallback: map legacy `attention` when absent from older servers), `stopOutcome`, `attendedAt`, `attentionSince`, and `waitSummary` to `SessionAttentionRow.fromJson`, `toJson`, and `copyWith`.
   - Add `completed`, `aborted`, and `limit` fallback `StateWord` entries matching `agent-tracker`'s `STATES`.
2. **Add upstream `POST /api/app/sessions/{id}/attended` API call (`client.dart`, `backend.dart`, `store.dart`):**
   - Implement `markSessionAttended(...)` on `ApiClient` / `Backend`, treating `404` from an older `agent-tracker` server gracefully (drop/don't spin forever in outbox).
   - Queue `session_attended` action in `AppStore`'s offline outbox (`cache.saveOutbox`) when offline and flush on reconnect alongside existing `read`/`dismiss` actions.
3. **Atomic local watermark file (`attended-sessions.json`):**
   - Alongside `editor-bridge.json` (`%LOCALAPPDATA%\hub_notifier\attended-sessions.json` on Windows, `$XDG_RUNTIME_DIR/hub-notifier/attended-sessions.json` on Linux with `0600`), write `{ "version": 1, "sessions": { "<uuid>": <epoch_int>, ... } }` atomically (temp file + rename).
   - Update this file whenever:
     - VSCodium sends `terminal_attended` (`dwell` / `input` for `done` / `fail` / `limit`),
     - the user marks a `session:<uuid>` thread read in Hub Notifier, OR
     - `agent-tracker` pushes a `session_states` update with a newer `attended_at > 0`.
   - Cap/prune entries older than 7 days (or beyond 500 most recent) so the file stays tiny (<20 KB).
4. **Update `EditorBridge._handleTerminalAttended` (`app/lib/desktop/editor_bridge.dart`):**
   - Always dismiss any active desktop popup (`onDismissToast(threadKey)`) for `focus`, `dwell`, and `input` triggers (including when focusing an `approval`/`question`/`review` terminal!).
   - For `observedState` in `{'done', 'fail', 'limit'}` (or legacy `'done'`, `'fail'`): mark non-ask unread thread read, call `store.acknowledgeSessionAttention(sessionId, trigger: trigger, observedState: observedState)` to update local state, update `attended-sessions.json`, and POST to `agent-tracker`.
   - For `approval`/`question`/`review`/`input`: never clear `needs`/`openAsk` or `attention` on focus — only dismiss the floating desktop popup.
5. **Verify Hub Notifier feed/detail rendering:**
   - Ensure session detail/feed badges use `stateWord('session', ...)` cleanly for `completed`, `aborted`, `limit`, and `background`.

## Caveats & Edge Cases

- **Windows atomic rename contention:** On Windows, `File.rename()` can fail if a statusline Python process briefly has `attended-sessions.json` open for reading. Retry rename 2–3 times with a short backoff (10–30ms) and swallow non-fatal write errors so the bridge never crashes.
- **Older `agent-tracker` server (`404` on `/api/app/sessions/{id}/attended`):** Treat HTTP `404`/`405` as non-retryable capability absence rather than poisoning the offline outbox.
- **No accidental `Needs Input` auto-clear:** Double-check that a `session:<uuid>` thread with `openAsk == true` or `lane == 'needs'` is NEVER marked read or flipped to `idle` by `terminal_attended`, even if `observed_state` was stale during a race!
- **File permissions on Linux:** Mirror `editor-bridge.json`'s `chmod 600` on `attended-sessions.json` so session UUIDs stay user-private.

## Potential Gaps & Pitfalls

- **Pitfall: Hub Notifier restarts while a `done` session was locally attended, before the server flush completed.**
  - *Recommendation:* Load `attended-sessions.json` into `_ackedSessionUpdatedAt` on `AppStore.start()` AND persist the outbox item, so local suppression survives restarts even while offline.
- **Pitfall: `terminal_attended` fires on focus for `input`, dismissing the popup, and then a 1s WS refresh re-emits the same thread and re-shows the popup.**
  - *Recommendation:* Check `desktop_notification_controller.dart`'s deduplication key (`threadKey + latest.at`) so dismissing a popup marks that notification timestamp shown/dismissed and does not pop it back up until a genuinely newer event arrives.

## Automated Regression Tests

- `app/test/desktop/editor_bridge_test.dart`:
  - `terminal_attended` with `trigger: "focus"` and `observed_state: "approval"` invokes `onDismissToast`, keeps `openAsk`/`attention == "input"` intact, and does NOT call `markRead`.
  - `terminal_attended` with `trigger: "dwell"` and `observed_state: "limit"` marks non-ask thread read, updates `attended-sessions.json`, emits `idle` snapshot to connected VSCodium clients, and posts `markSessionAttended` to backend.
  - Full `detail_state`, `stop_outcome`, `attended_at`, and `wait_summary` round-trip through `SessionAttentionRow` JSON and loopback bridge frames.
- `app/test/data/store_test.dart`:
  - Offline `acknowledgeSessionAttention` queues in outbox, writes `attended-sessions.json`, reloads cleanly after restart, and flushes on reconnect.
  - `404` from older tracker drops outbox item cleanly without blocking subsequent items.

## Verification Checks

- Run Flutter unit tests (`flutter test test/desktop/editor_bridge_test.dart test/data/store_test.dart` in `hub-notifier/app`).
- Build/check Windows desktop target compilation (`flutter analyze` / Windows build smoke when ready for rollout).
