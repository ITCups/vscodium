# Phase 06 — Hub Notifier Cold-Start Bridge v2, Session-Aware Open & Mobile Relay

- **Target Repository:** `hub-notifier` (resolve checkout via `phub path hub-notifier`)
- **Detail:** exhaustive
- **Prerequisites:** Phase 01 (`asess recover` + `--exact-cwd`), Phase 03 (VSCodium `HubNotifierBridgeClient` v2), and Phase 04 (`agent-tracker` `editor_recover` WS push + `POST /api/app/open` session fields).

---

## Goal and Scope

Complete the desktop and mobile loop in **Hub Notifier** so clicking any notification toast, feed row, **Open Project** button, or mobile **Open on PC** action seamlessly focuses, reattaches (`asess`), or restarts-and-resumes (`omp`/`agy`) the target terminal in VSCodium — including cold-starting VSCodium with **zero modal security popups** when VSCodium is completely closed:

1. **`EditorBridge` v2 + Authenticated Cold-Start VSCodium Boot Queue (`app/lib/desktop/editor_bridge.dart`):**
   - Extend `EditorBridge` (`protocol_version: 2`, backwards-compatible with v1) with `recoverSession(...)` and `openProject(...)` RPCs over `127.0.0.1` WebSocket.
   - When `clientCount == 0` (no VSCodium window is open), cold-boot the discovered VSCodium GUI binary directly with **empty `argv`** (`Process.start(exe, const [], mode: ProcessStartMode.detached)` — never passing a bare `vscodium-insiders://working-area/open` URL without `?request=`, which throws in `parseWorkingAreaLaunchUri` and would suppress Phase 02's last-window auto-restore!), wait up to `20s` for VSCodium's `EditorBridge` `hello` handshake, and immediately dispatch the queued authenticated session/project recovery request!
2. **Toast & Feed Session Clicks (`app/lib/open/opener.dart`, `app/lib/app.dart`, `app/lib/notify/`):**
   - Clicking a desktop notification popup or feed item for `session:<uuid>` tries fast `EditorBridge.focusSession(sessionId)` first; if no open terminal owns `sessionId` (window/tile was closed or VSCodium wasn't running), calls `EditorBridge.recoverSession(...)` targeting the session's exact `machine` + `cwd`/worktree into VSCodium's Working Area + **Project Terminal**!
3. **Session-Aware "Open Project" (Local + Remote-SSH) & Worktree/Exited Dropdown (`launch_intent.dart`, `open_button.dart`, `bg_sessions.dart`):**
   - Default **Open Project** sends `autoAttachDetached: true` (working identically for local Windows checkouts AND Remote-SSH `itcupsserver` checkouts because VSCodium executes `asess` on the tile's target machine!).
   - Expose split-menu items on `open_button.dart` for live sessions in sibling `.worktrees/<topic>` or remote machines, recent exited sessions (`Resume <agent>…`), and recently closed VSCodium windows/tiles.
4. **Tracker WebSocket `editor_recover` & Mobile "Open on PC" Session Relay (`tracker_socket.dart` + mobile UI):**
   - Consume Agent Tracker's `{t: "editor_recover", ...}` (solving browser clicks from Agent Tracker Session View / Atlas Inspector when VSCodium is closed!) and enriched `{t: "open", session_id: ..., ...}` from mobile **Open on PC**, posting atomic `/claim` and `/receipt` back to Agent Tracker.
   - Wire mobile session thread / notification **Open on PC** button to pass `session_id` to `POST /api/app/open`.

---

## Codebase Anchors (`phub path hub-notifier`)

- `app/lib/desktop/editor_bridge.dart`:
  - `EditorBridge`, `EditorSessionBinding`, `_writeDiscoveryFile` (`protocol_version: 2`), `_onClientMessage` (`hello`, `bindings`, `focus_ack`, `recover_ack`, `open_project_ack`, `terminal_attended`).
- `app/lib/open/opener.dart` & `app/lib/open/launch_intent.dart` & `app/lib/open/actions.dart`:
  - `DesktopOpener.openIntent(...)`, `_launchLink(...)`, `LaunchIntent` (`version: 1 | 2`, `session`, `autoAttachDetached`), `openChoices`.
- `app/lib/desktop/bg_sessions.dart`:
  - `BgSession`, `BgSessionService` (extend JSON parser for `fdc65d22`'s `attachedViews`, `processStatus`, `projectSlug`, `worktree`, `harness`, and `--exact-cwd`).
- `app/lib/api/tracker_socket.dart`, `app/lib/api/client.dart`, & `app/lib/data/editor_requests.dart`:
  - Desktop `/api/app/ws` listener (`case 'open':`, new `case 'editor_recover':`), `/api/app/open` POST client, and `/api/app/editor/requests/{id}/{claim,receipt}` reporting.
- `app/lib/app.dart`, `app/lib/ui/widgets/open_button.dart`, & `app/lib/notify/note_service.dart`:
  - `_openProject(...)`, notification click handler, desktop & mobile session thread action buttons.

---

## Explicit Contracts & State Machines

### 1. `EditorBridge` Cold-Start & Recovery Flow (`editor_bridge.dart`)
```text
recoverSession(SessionRecoverySpec spec):
  1. If any connected _EditorClient already binds spec.sessionId (prefer writable, else most recent):
       send `focus_session` (unless spec.takeover == true, in which case send `open_or_recover_session` with takeover: true)
       if focus_ack ok == true -> return FocusedExisting
  2. If _clients.isEmpty:
       await _coldBootVscodium(spec.editor)   // spawns VSCodium GUI binary directly with empty argv (detached, zero console flash)
       await _waitForFirstClient(timeout: 20s) // resolves as soon as `hello` arrives on loopback WS
       if executable missing or timeout -> fall back to full valid `vscodium-insiders://working-area/open?request=<LaunchIntent v2>`
  3. Pick target _EditorClient matching spec.editor (e.g. 'codium-insiders')
  4. Send `open_or_recover_session` JSON and await `recover_ack` (timeout: 30s)
```

Cold-boot executable discovery on Windows & Linux (`windows-headless-launch-safety` compliant!):
- **Windows:** Resolve configured VSCodium installation (`%LOCALAPPDATA%/Programs/VSCodium Insiders - Working Area/VSCodium - Insiders.exe`, `%LOCALAPPDATA%/Programs/VSCodium Insiders - Multiplexer/VSCodium - Insiders.exe`, or registered `vscodium-insiders` URL command binary parsed from `HKCU\Software\Classes\vscodium-insiders\shell\open\command`) and launch strictly via `Process.start(exe, const [], mode: ProcessStartMode.detached)` (GUI subsystem `.exe` with empty arguments — never spawns a console window, allows Phase 02's last-window auto-restore to run normally, and immediately connects `HubNotifierBridgeClient` to `editor-bridge.json`!). Reserve `launchUrl` with a full valid `vscodium-insiders://working-area/open?request=<LaunchIntent v2>` strictly as the fallback if binary discovery fails or `hello` times out after `20s`.
- **Linux:** Launch `codium-insiders` / `vscodium-insiders` via detached `Process.start(..., mode: ProcessStartMode.detached)`.

### 2. Atomic Claim Fencing on `editor_recover` WS Relay
When `tracker_socket.dart` receives `{ "t": "editor_recover", "request_id": R, ... }`:
1. Call `POST /api/app/editor/requests/$R/claim` (`desktop: deviceDesktopId`).
   - If `409 Conflict` (an already-open VSCodium window's `itcups.project-hub` extension already claimed `R`!): abort silently — VSCodium is already handling it!
2. Call `allowForeground?.call()` and `editorBridge.recoverSession(...)`.
3. Report `POST /api/app/editor/requests/$R/receipt` (`status: "terminal_attached"` on `ok`, `"failed"` or `"uncertain"` on error/timeout).

---

## Ordered Implementation Steps

1. **Upgrade `EditorBridge` (`app/lib/desktop/editor_bridge.dart`):**
   - Bump `editor-bridge.json` `protocol_version` to `2` (keeping all v1 fields so older VSCodium builds still connect cleanly; record `client.capabilities` from `hello` so Hub Notifier knows whether a connected VSCodium supports `open_or_recover_session`).
   - Implement `recoverSession(...)`, `openProject(...)`, cold-boot queue (`_coldBootVscodium` + `_waitForFirstClient` coalesced across concurrent clicks so double-clicking a toast never spawns two VSCodium processes!), and `recover_ack` / `open_project_ack` handlers.
2. **Wire Toast, Popup, and Feed Session Clicks (`opener.dart`, `app.dart`, `note_service.dart`):**
   - Pass full session context (`sessionId`, `agent`, `brokerAlive`, `brokerId`, `surface`, `machine`, `cwd` / worktree path) from `SessionAttentionRow` / notification payload into `DesktopOpener.openIntent(...)`.
   - When `bridgeFocusSession` returns `false` (terminal not currently open in VSCodium), invoke `bridgeRecoverSession` (instead of falling through to agent-less folder open!).
   - Keep `LaunchIntent` v2 URI fallback (`vscodium-insiders://working-area/open?request=...`) only when `EditorBridge` cold-boot or v2 capability is unavailable (e.g. older VSCodium binary).
3. **Upgrade Project-Level "Open Project" & Dropdown (`launch_intent.dart`, `open_button.dart`, `bg_sessions.dart`):**
   - Update `BgSession.fromJson` in `bg_sessions.dart` to read `fdc65d22`'s `attachedViews`, `processStatus`, `projectSlug`, `worktree`, and `harness` fields, and pass `--exact-cwd` when querying exact checkout sessions.
   - Route default VSCodium Working Area **Open Project** through `EditorBridge.openProject(..., autoAttachDetached: true)` — enabling seamless Remote-SSH (`itcupsserver`) session attachment inside VSCodium's remote tile (fixing `opener.dart` line 552's local-only error for VSCodium targets while keeping `BgSessionService` local guard only for non-VSCodium standalone OS terminal launches!).
   - Populate `open_button.dart` split menu with sibling `.worktrees/<topic>` / remote live sessions and recent exited sessions (`Resume…`).
4. **Wire `tracker_socket.dart` (`editor_recover` + Enriched `open`) & Mobile "Open on PC":**
   - Handle `case 'editor_recover':` in `tracker_socket.dart` with `/claim` + `EditorBridge.recoverSession` + `/receipt`.
   - Extend `case 'open':` in `tracker_socket.dart` and `client.openOnPc(...)` on mobile session threads / push notifications to carry `session_id` (and optional `takeover`) so tapping **Open on PC** on Android recovers the exact session terminal on desktop VSCodium!
5. **Update `CHANGELOG.md` & `README.md`:**
   - Document cold-start VSCodium session recovery, Remote-SSH Working Area attachment, and mobile exact-session **Open on PC** in `hub-notifier`.

---

## Caveats, Pitfalls & Per-Case Escalation Branches

- **Pitfall 1 — Windows foreground focus lock (`SetForegroundWindow`) on cold-start or background click:**
  - *Recommendation:* Always invoke `await allowForeground?.call()` *immediately* inside the user click / toast callback (or before spawning VSCodium on cold boot) while Hub Notifier holds the foreground activation token on Windows.
- **Pitfall 2 — Elevation mismatch between Hub Notifier and VSCodium:**
  - *Problem:* If a user ever ran VSCodium elevated and Hub Notifier unelevated, Windows UIPI blocks foreground activation or discovery paths diverge.
  - *Decision branch:* Never auto-elevate VSCodium (`windows-headless-launch-safety` & global rules); launch unelevated as the standard desktop user and report a clear toast diagnostic if `EditorBridge` handshake does not arrive within `20s`.
- **Pitfall 3 — Coalescing rapid double-clicks during cold boot:**
  - *Guardrail:* Gate `_coldBootVscodium` behind a single in-flight `_bootingFuture` (`Future<bool>?`) so clicking 2 notifications while VSCodium is starting awaits the same boot and dispatches both tabs into the single newly opened Working Area window!
- **Escalation branch:** If testing reveals VSCodium's cold-start restores a heavy 8-tile Remote-SSH Working Area (Phase 02) that takes `> 10s` before renderer readiness, ensure `HubNotifierBridgeClient` in VSCodium's **Electron main process** connects to `EditorBridge` immediately during `MultiplexerMainService` construction (before SSH tiles finish connecting!) and queues the target tile's terminal action until that specific tile's `TileWorkbenchView` signals ready.

### Explicit Anti-Patterns ("Do Not…")
- **Do NOT** spawn `cmd.exe` or `powershell.exe` on Windows to cold-launch VSCodium (causes a console window flash — violates `windows-headless-launch-safety`!), and **do NOT** launch a bare `vscodium-insiders://working-area/open` URL without `?request=` (which throws in `parseWorkingAreaLaunchUri` and suppresses last-window startup restore). Always launch the GUI `.exe` directly with `const []` empty arguments via `ProcessStartMode.detached`, falling back to a full valid `?request=<LaunchIntent v2>` URL only if binary discovery fails or `hello` times out.
- **Do NOT** silently drop a queued `editor_recover` request if VSCodium is mid-update (`editorSwap.ts` running): retain it in `EditorRequests` (`editor-requests.json`) and surface honest failure/retry status if VSCodium does not connect within `20s`.

---

## Automated Regression Tests & Verification Cues

1. **Flutter / Dart Unit & Widget Tests (`hub-notifier/app`):**
   - `app/test/editor_bridge_test.dart`:
     - v2 `hello` capability negotiation; `recoverSession` focusing existing writable binding vs dispatching `open_or_recover_session` when unbound; cold-start boot queue coalescing 2 concurrent `recoverSession` calls into 1 VSCodium launch and delivering both upon `hello`; timeout fallback when no client connects.
   - `app/test/opener_test.dart` (or `launch_intent_test.dart`):
     - Session toast click -> `focusSession` miss -> `recoverSession` hit (local Windows & Remote-SSH `itcupsserver` worktree paths).
     - Project-level `open` -> `autoAttachDetached: true`.
     - Mobile `openOnPc` with `session_id` -> desktop `tracker_socket` executes `recoverSession`.
     - `editor_recover` WS push -> `/claim` `200` executes recovery + `/receipt`; `/claim` `409` aborts without duplicate terminal.
2. **Verification commands:**
   - Run `flutter test test/editor_bridge_test.dart` and `flutter test` inside `<hub-notifier>/app`.
   - **Failure cue:** If `FakeAsync` tests hang on `_waitForFirstClient`, ensure cold-boot timers are cancellable on `EditorBridge.dispose()` and avoid real disk watermark writes for `Cache(null)` in-memory stores.
