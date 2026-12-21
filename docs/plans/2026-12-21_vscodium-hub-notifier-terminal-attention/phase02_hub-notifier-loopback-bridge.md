# Phase 02 — Hub Notifier Authenticated Loopback Editor Bridge & Click-to-Jump

## Goal & Scope

Make **Hub Notifier desktop** (`hub-notifier`) the single local real-time attention hub for VSCodium:
1. Ingest `session_states` frames from `agent-tracker` `WS /api/app/ws` (merged with local optimistic read/dismiss/snooze state).
2. Host an authenticated loopback WebSocket server (`127.0.0.1:<ephemeral-port>`) advertised via user-private `editor-bridge.json`.
3. Route Hub Notifier click-to-jump (desktop toast click + feed **Open**) directly to the VSCodium instance owning that `session_id` (with `DesktopNative.allowForeground()` and graceful fallback to existing project-tile open).
4. Handle `terminal_attended` write-back from VSCodium (dismiss desktop toast immediately; mark non-ask `Done` threads read via `Store`).

## Target Repo & Codebase Anchors

- **Project:** `hub-notifier` (`phub path hub-notifier`)
- **Files touched:**
  - `app/lib/api/models.dart` — add `SessionAttentionRow` model
  - `app/lib/data/store.dart` — store `Map<String, SessionAttentionRow> sessionStates`, handle `t == 'session_states'` WS messages, merge local optimistic dismiss/read/snooze updates, emit stream for bridge fan-out
  - `app/lib/desktop/editor_bridge.dart` *(new)* — loopback `HttpServer` + `WebSocketTransformer` bound strictly to `InternetAddress.loopbackIPv4`, random 32-byte hex token, atomic `editor-bridge.json` lifecycle, connected VSCodium instance registry (`instanceId -> bound sessions`), `focusSession(sessionId)` RPC with timeout, and `terminal_attended` handler
  - `app/lib/notify/note_service.dart` & `app/lib/notify/desktop_notifier.dart` — cancel matching desktop toast on `terminal_attended`; pass `sessionId` into `onOpenHere` so toast/notification Open attempts exact-terminal jump first
  - `app/lib/open/opener.dart` & `app/lib/open/actions.dart` — wire `editorBridge.focusSession(sessionId)` ahead of `focusRegisteredEditor` / `vscodium-insiders://` fallback inside `DesktopOpener.openIntent`, calling `DesktopNative.allowForeground()` before sending `focus_session`
  - `app/lib/app.dart` / `app/lib/desktop/desktop.dart` — start/stop `EditorBridge` only on desktop platforms (Windows/Linux; never Android)
  - `app/test/editor_bridge_test.dart` *(new)* & `app/test/store_session_states_test.dart` *(new)*
  - `CHANGELOG.md`, `README.md`

## Ordered Implementation Steps

1. **Ingest `session_states` in `Store`:**
   - Add `SessionAttentionRow.fromJson` / `toJson` in `app/lib/api/models.dart`.
   - Update `Store`'s WebSocket frame dispatcher to apply `session_states` (`full: true` replaces map; `full: false` merges `sessions` and removes `removed`).
   - Recompute effective attention locally when `Store` performs optimistic `markRead`, `dismiss`, or `snooze` on `session:<id>` so VSCodium badges clear immediately without waiting for the 1s server round-trip.
2. **Implement `EditorBridge` (`app/lib/desktop/editor_bridge.dart`):**
   - Bind `HttpServer.bind(InternetAddress.loopbackIPv4, 0)` on desktop startup; generate 32-byte cryptographically random token (`Random.secure()`).
   - Write `editor-bridge.json` atomically (`*.tmp` + rename) to `%LOCALAPPDATA%\hub_notifier\editor-bridge.json` (Windows) or `$XDG_RUNTIME_DIR/hub-notifier/editor-bridge.json` (Linux, `chmod 0600`). Delete cleanly on app exit.
   - Require `Authorization: Bearer <token>` on WebSocket upgrade (`/v1/editor`); reject invalid auth (`401`) and non-GET/non-upgrade requests (`404`/`405`).
   - On client `hello`, immediately push full `attention_snapshot`. On subsequent `Store` changes, push debounced (50–100ms coalesce) `attention_snapshot` deltas to all connected VSCodium instances.
   - Maintain `Map<String, ConnectedEditor>` storing each instance's latest `bindings` (`session_id`, `writable`, `focused`, `last_active_at`, `surface`).
3. **Implement `focusSession(sessionId)` routing & fallback:**
   - Given a `sessionId`, find all connected VSCodium instances reporting `sessionId` in their bindings.
   - Rank candidates: `writable == true` first, then `focused == false`? No — `writable == true` first, then highest `last_active_at`.
   - Call `DesktopNative.allowForeground()` right before sending `{"t": "focus_session", "request_id": uuid, "session_id": sessionId}`.
   - Await `focus_ack` with a tight timeout (e.g., `600ms`). If `ok == true`, record diagnostic (`editor_bridge_focus_ok`) and return `true`; if no instance owns `sessionId`, `ok == false`, or timeout expires, return `false` so `DesktopOpener` seamlessly falls back to existing project-tile open (`focusRegisteredEditor` / `vscodium-insiders://`).
4. **Implement `terminal_attended` write-back:**
   - When VSCodium sends `{"t": "terminal_attended", "session_id": sid, "trigger": "dwell|input", "observed_state": state}`:
     - Always dismiss any active desktop popup toast matching `key == 'session:$sid'` (`DesktopNotificationController.cancel(noteId('session:$sid'))`).
     - If the thread exists in `Store` and is NOT an open ask (`!thread.openAsk && thread.lane != 'needs'`), mark `session:$sid` read via `Store` (`markRead`) when `observed_state` is `done` or `fail`. Never auto-dismiss or resolve an open `Needs input` ask on dwell/focus alone.
5. **Update docs & changelog** per `hub-notifier`'s `AGENTS.md` checklist.

## Caveats & Edge Cases

- **Windows discovery file permissions & stale files:** If Hub Notifier crashes without running shutdown hooks, a stale `editor-bridge.json` remains on disk. VSCodium must treat connection refusal gracefully and watch/poll for file replacement when Hub Notifier restarts (and Hub Notifier overwrites atomically on next start).
- **Android build safety:** `EditorBridge` must be guarded behind desktop platform checks (`Platform.isWindows || Platform.isLinux`) so Android builds never bind sockets or write desktop files.
- **Re-entrant feedback loops:** When VSCodium sends `terminal_attended` and Hub Notifier marks the thread read, Hub Notifier pushes the updated `idle` state back to VSCodium — ensure both sides treat `idle` updates idempotently without re-firing `terminal_attended`.
- **Notification click plumbing:** Currently `NoteService.onOpenHere` takes `(slug, machine, path)` without `sessionId` (it has `t.key` right there in `note_service.dart`!). Pass `sessionId` derived from `t.key.startsWith('session:') ? t.key.substring(8) : null` through `onOpenHere` so desktop toast clicks also get instant exact-terminal jump!

## Potential Gaps & Pitfalls

- **Pitfall: Local Windows firewall prompt if binding `0.0.0.0` or IPv6 unspecified.**
  - *Recommendation:* Bind strictly to `InternetAddress.loopbackIPv4` (`127.0.0.1`), which never triggers Windows Defender Firewall prompts and matches existing `atlas.dart` loopback callback behavior.
- **Pitfall: `allowForeground()` called after async network calls loses foreground transfer window.**
  - *Recommendation:* Call `DesktopNative.allowForeground()` synchronously right before writing `focus_session` onto the loopback socket (zero remote network round-trip in between!).
- **Pitfall: Multiple VSCodium instances connected (e.g. Working Area + standalone window) both report the same `session_id` after a reload race.**
  - *Recommendation:* If the first-ranked instance returns `focus_ack { ok: false }` (stale binding), try the next candidate before falling back to URI open.

## Automated Regression Tests

- `app/test/editor_bridge_test.dart`:
  - Rejects unauthenticated/wrong-token WebSocket upgrades with 401; accepts valid Bearer token.
  - Pushes initial `attention_snapshot` on `hello` and incremental deltas on `Store` updates.
  - `focusSession` selects `writable` over read-only instance, falls over to second candidate on `ok: false`, and returns `false` cleanly on missing session or timeout (triggering fallback).
  - `terminal_attended` cancels desktop toast and marks non-ask `Done` thread read, while refusing to clear/mark-read an open `Needs input` (`openAsk == true`) thread.
- `app/test/store_session_states_test.dart`:
  - Verifies `session_states` full/delta/removed ingestion and optimistic local read/dismiss reconciliation.

## Verification Checks

- Run `flutter test` and `dart analyze` in `hub-notifier/app` (per `.agents/COMMANDS.md`).
- Smoke-test local loopback discovery file creation/cleanup and WebSocket handshake on Windows desktop run.
