# Phase 04 — Agent Tracker Universal Session Editor-Open & Closed-Editor Relay

- **Target Repository:** `agent-tracker` (resolve checkout via `phub path agent-tracker`)
- **Detail:** exhaustive
- **Prerequisites:** Phase 01 (`asess recover` contract). Coordinate `app/appapi.py` edits with peer session `fdc65d22-c1aa-46e4-852c-aaaeb25f7353` (`coord-41a7d1ed782c`).

---

## Goal and Scope

Upgrade Agent Tracker's editor-open pipeline (`app/editor_open.py`, `app/editor_routes.py`, `app/appapi.py`, and React Session View / Atlas Inspector) so **every** owner-authorized `omp` and `agy` session — whether live in `asess` (`broker_alive`), live in an OMP `native_hosts` host, or exited/foreground (`process_ended` / `!broker_alive`) — can be focused, reattached, or restarted-and-resumed in VSCodium, **even when VSCodium is completely closed**:

1. **Universal `agy` + `omp` recovery in `app/editor_open.py`:**
   - Remove the OMP `native_hosts`-only restriction. Support three explicit `recovery_mode`s: `attach_asess`, `attach_native_host`, and `resume_exited`.
   - Expose `harness` (`'omp' | 'agy'`), `broker_alive` (`bool`), `broker_session_id` (`str | None`), `surface` (`'background' | 'interactive'`), `process_ended` (`bool`), and `recovery_mode` in `/api/editor/requests` and `/atlas/editor-open*`.
2. **Closed-VSCodium Cold-Start Relay over Hub Notifier Desktop WebSocket (`/api/app/ws`):**
   - When `/atlas/editor-open` is requested for `desktop` and `editor_windows` has `0` active leases on `desktop` (VSCodium is closed!) — or no registered window claims the request within `2s` — push an authenticated `{ "t": "editor_recover", ... }` message over `desktop`'s connected Hub Notifier `/api/app/ws` socket so Hub Notifier (Phase 06) cold-boots VSCodium and completes recovery over `EditorBridge` v2 with zero browser URL popups.
3. **Mobile "Open on PC" Session Relay (`POST /api/app/open`):**
   - Extend `/api/app/open` in `app/appapi.py` to accept and validate `session_id`, `harness`, `broker_session_id`, `broker_alive`, and `recovery_mode`, relaying exact session recovery to the target desktop's Hub Notifier socket.
4. **Agent Tracker Web UI (`frontend/src/atlas/runtime/editor.ts` & `frontend/src/pages/sessions/index.tsx`):**
   - Render context-accurate primary action buttons on Sessions rows, Session Detail pages, and Atlas Inspector for both `omp` and `agy`:
     - `Reattach in VSCodium` (when `broker_alive` or live `native_hosts` lease),
     - `Resume in VSCodium` (when `process_ended` / exited),
     - `Focus in VSCodium` (when `editor_windows` reports `session_id` already attached in an open window),
     - `Take over input` (when attached read-only because another terminal holds input).
   - Provide a signed-intent / schema-validated `vscodium-insiders://working-area/open?request=...` fallback button **only** when both `editor_windows` and Hub Notifier desktop `/api/app/ws` are offline for that desktop.

---

## Codebase Anchors (`phub path agent-tracker`)

- `app/migrations.py` & `app/editor_open.py`:
  - `editor_open_requests` table (`migrate` / additive migration `0023_*` adding `harness`, `broker_alive`, `broker_session_id`, `surface`, `recovery_mode`), `_target(conn, owner_id, sid)`, `_attachment(conn, owner_id, row)`, `enqueue(...)`, `get(...)`.
- `app/editor_routes.py`:
  - `/atlas/editor-desktops`, `POST /atlas/editor-open`, `GET /atlas/editor-open/{request_id}`, `POST /atlas/editor-open/{request_id}/takeover`, `/api/editor/windows`, `/api/editor/requests*`, and `/api/app/editor/*` Device-key endpoints.
- `app/appapi.py` & `app/device_service.py`:
  - `POST /api/app/open` (phone -> desktop WebSocket `{t: "open", ...}` relay) and connected desktop socket registry (`desktop` device presence).
- `frontend/src/atlas/runtime/editor.ts` & `frontend/src/pages/sessions/index.tsx`:
  - `EditorOpenIntent`, `EditorOpenReceipt`, `resumeControl(...)`, Atlas Inspector action bar, and Sessions table/detail editor action controls.
- `docs/capabilities/atlas/exact-session-editor-recovery.md`:
  - Capability catalog record (must be updated in lockstep with preserved invariants).

---

## Explicit Contracts & Data Shapes

### 1. Additive Schema Migration & `OpenRequest` Payload (`editor_open.py`)
Add nullable/defaulted columns to `editor_open_requests` via additive PostgreSQL/SQLite migration (no destructive table drop):
- `harness TEXT NOT NULL DEFAULT ''` (`'omp' | 'agy'`)
- `broker_alive BOOLEAN NOT NULL DEFAULT FALSE`
- `broker_session_id TEXT`
- `surface TEXT NOT NULL DEFAULT 'interactive'`
- `recovery_mode TEXT NOT NULL DEFAULT 'attach_native_host'` (`'attach_native_host' | 'attach_asess' | 'resume_exited'`)

Resolution rule in `_target(conn, owner_id, sid)`:
1. Keep existing `owner_account_id == owner_id` and `{"no-logs", "metadata-only"}` privacy checks unchanged (raise `PermissionError` if restricted!).
2. Determine `harness` from `row["harness"]` / `row["client"]` normalized to `'omp'` or `'agy'` (reject unsupported legacy `codex`-only transcripts cleanly with `ValueError("editor terminal recovery supports omp and agy sessions")`).
3. Check active `native_hosts` lease (`generation`):
   - If active `native_hosts` row exists AND `not row.get("broker_session_id")`: `recovery_mode = "attach_native_host"`.
   - Else if `row.get("broker_alive")` is truthy: `recovery_mode = "attach_asess"`.
   - Else: `recovery_mode = "resume_exited"`.

### 2. `/atlas/editor-desktops` Presence Union
Currently `editor_open.desktops(...)` only lists desktops with an active `editor_windows` row (`expires_at > now`), which makes `desktop` **disappear from the picker whenever VSCodium is closed**!
- Update `editor_open.desktops(...)` to union:
  1. Active `editor_windows` rows (`vscodium_online: true`), **and**
  2. Connected Hub Notifier desktop devices on `/api/app/ws` (`notifier_online: true`, advertising `editor_recovery_v2` capability or configured default editor `codium-insiders`).

### 3. Desktop WebSocket Relay Event (`/api/app/ws`)
```json
{
  "t": "editor_recover",
  "schema_version": 1,
  "request_id": "<uuid>",
  "session_id": "<uuid>",
  "slug": "<project-slug>",
  "machine": "itcupsws | itcupsserver",
  "cwd": "<exact-checkout-or-worktree-path>",
  "harness": "omp | agy",
  "broker_alive": true,
  "broker_session_id": "a1b2c3d4e5f6",
  "surface": "background | interactive",
  "recovery_mode": "attach_asess | attach_native_host | resume_exited",
  "editor": "codium-insiders",
  "profile": "<profile-or-empty>",
  "takeover_view": null
}
```
And extend `POST /api/app/open` (`app/appapi.py`):
- Allow optional `session_id: Uuid | None = None`, `takeover: bool = False`. When `session_id` is supplied, resolve `_target(conn, owner_id, session_id)` on the server (so the phone never has to guess `cwd`, `machine`, `harness`, `broker_session_id`, or `recovery_mode` — authoritative server lookup prevents path spoofing!) and forward the enriched `{t: "open", ..., session_id, harness, broker_alive, broker_session_id, surface, recovery_mode, cwd, machine}` payload to `target_device`'s socket!

---

## Ordered Implementation Steps

1. **Pre-flight sync with `fdc65d22` & DB migration inspection:**
   - Check latest `app/migrations.py` number and `app/appapi.py` state in `agent-tracker` (`phub path agent-tracker`). Add the next sequential additive migration for `editor_open_requests` columns.
2. **Generalize `app/editor_open.py` & `app/editor_routes.py` (including `attach_asess` takeover):**
   - Update `_target`, `_public`, `get`, `enqueue`, `takeover`, and `desktops` to support `attach_asess` and `resume_exited` alongside `attach_native_host`.
   - In `editor_open.takeover(conn, owner_id, original_request_id, new_request_id)`: allow `POST /atlas/editor-open/{request_id}/takeover` when the original request has `recovery_mode == "attach_asess"` and `broker_alive == True` (even when `generation` is `None`!), recording `takeover_view = original_request_id` and `takeover_supported = True` for `attach_asess` requests alongside `attach_native_host`.
   - Keep `"terminal_attached"` as the canonical success terminal stage in `STAGES` (adding optional `attachment_writable: bool | None` / `terminal_id: str | None` on `receipt(...)` so `attach_asess` read-only attachments report `attachment: {"writable": False, "request_id": request_id}` without requiring an OMP `native_hosts` snapshot!).
   - Allow Hub Notifier's device key (`/api/app/editor/requests/{id}/{claim,receipt}`) as well as machine agent key (`/api/editor/requests/{id}/{claim,receipt}`) to post cold-start claim and completion receipts when Hub Notifier dispatches over `EditorBridge` v2!
3. **Wire Closed-VSCodium Desktop Socket Relay & Phone `POST /api/app/open`:**
   - In `editor_open.enqueue` (or route handler after commit): if no live `editor_windows` row on `body["desktop"]` already owns `session_id` (especially when `0` `editor_windows` rows exist because VSCodium is closed), emit `{t: "editor_recover", ...}` to any connected Hub Notifier desktop socket for `desktop`.
   - In `app/appapi.py` (`POST /api/app/open`), resolve `session_id` via `editor_open._target` when provided and include the authoritative session fields in the desktop relay message.
4. **Update Web UI (`frontend/src/atlas/runtime/editor.ts` & `frontend/src/pages/sessions/index.tsx`):**
   - Enable the editor action button on `agy` sessions and exited `omp`/`agy` sessions (removing any frontend filter that hid `Open in editor` when `!native_host` or `ended`).
   - Label button dynamically: `Focus in VSCodium` / `Reattach in VSCodium` / `Resume in VSCodium`.
   - Retain full 36-char UUID copy chip (`createSessionIdCopy`) and explicit `Take over input` flow unchanged.
5. **Update Capability Doc, README & CHANGELOG:**
   - Update `docs/capabilities/atlas/exact-session-editor-recovery.md`, `README.md` API table, and `CHANGELOG.md`.

---

## Caveats, Pitfalls & Per-Case Escalation Branches

- **Pitfall 1 — Race between `itcups.project-hub` extension polling and Hub Notifier `EditorBridge` when VSCodium *is* already open:**
  - *Problem:* If both `itcups.project-hub` (`/api/editor/requests` poll) and Hub Notifier (`editor_recover` WS push -> `EditorBridge`) act on the same `request_id`, both could try to open a terminal!
  - *Decision branch:* Use `editor_open_requests` atomic `/claim` fencing! Before Hub Notifier dispatches `editor_recover` over `EditorBridge` (or before `EditorRouting` executes), the handler **must** atomically `POST .../claim` on `request_id`. The single winner gets `claim_token` and executes; the loser gets `409` / empty claim and does nothing!
- **Pitfall 2 — Preserving `exact-session-editor-recovery` privacy & takeover promises:**
  - *Guardrail:* Never return `cwd` in `/atlas/editor-open/{id}` after request expiry or for `no-logs` / `metadata-only` projects, and never auto-set `takeover_view` unless the user explicitly clicked `Take over input`.
- **Escalation branch:** Remember `live-system-safety` and `docs/targets/home-server.md`: source edits and local `pytest` runs in `agent-tracker` are routine, **but** deploying a new `agent-tracker` container image or running live PostgreSQL migrations on `itcupsserver` must follow `home-server.md`'s backup/undo rules and authorized rollout scope.

### Explicit Anti-Patterns ("Do Not…")
- **Do NOT** route `/api/editor/*` through asynchronous NATS/JetStream queues — `editor_open` requires synchronous mutual-exclusion `/claim` semantics on the backend (`phase06_lockstep-client-cutover` invariant).
- **Do NOT** trust client-supplied `cwd` or `machine` on `POST /api/app/open` when `session_id` is given — always look up the session's authoritative `machine` and `current_path || cwd || start_path` server-side.

---

## Automated Regression Tests & Verification Cues

1. **Backend & Frontend Tests (`agent-tracker`):**
   - `tests/test_editor_open.py` & `tests/test_mutation_contracts.py`:
     - Live `agy` background session (`broker_alive=True`, `broker_session_id="a1b2c3d4e5f6"`, no `native_hosts` row) -> `recovery_mode == "attach_asess"`, claim & receipt roundtrip succeeds.
     - Exited `omp` and `agy` sessions (`process_ended=True`, `broker_alive=False`) -> `recovery_mode == "resume_exited"`.
     - Closed VSCodium (`0` `editor_windows` rows) + connected Hub Notifier desktop socket -> `desktops()` lists desktop (`notifier_online: True`) and `enqueue` emits `editor_recover` WS event; atomic claim prevents double execution.
     - `no-logs` / `metadata-only` project session -> still rejected with `403`.
     - `POST /api/app/open` with `session_id` -> validates ownership and relays enriched session recovery fields.
   - `frontend/src/pages/sessions/session.test.tsx` (and `tests/browser/test_editor_recovery.py`):
     - Renders `Reattach in VSCodium` for `broker_alive` `agy`/`omp` and `Resume in VSCodium` for exited sessions; keeps 36-char UUID copy intact.
2. **Verification commands:**
   - Run `.venv/bin/pytest tests/test_editor_open.py tests/test_mutation_contracts.py -q` (or Windows `.venv\Scripts\pytest.exe`) and `npm --prefix frontend test`.
   - **Failure cue:** If `liveBus.test.ts` or `verification_suites.json` contract checks fail when adding a new test file or WS message type, register any new test file in `verification_suites.json` and check WS schema allow-lists.
