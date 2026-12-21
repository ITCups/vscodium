# VSCodium × Hub Notifier — Terminal Attention Integration

- **Urgency:** normal
- **Detail:** detailed

## Summary

Integrate VSCodium (Working Area Project Multiplexer, Project Area nested terminals, promoted terminal tiles, and ordinary standalone windows) with **Hub Notifier** (`hub-notifier`), **Agent Tracker** (`agent-tracker`), and **AI-Agents** (`ai-agents`) so parallel `agy` and `omp` terminals continuously display live state (`Needs input`, `Failed`, `Done`, `Stalled?`, `Working`, `Idle`), clearly draw attention to the exact terminal needing action, support instant click-to-jump from Hub Notifier straight into that terminal, and sync local attention back to Hub Notifier.

## Scope & Explicit Non-Goals (YAGNI for v1)

**In scope:**
- Continuous live per-terminal status and attention highlights across all 4 VSCodium terminal environments:
  1. Working Area nested Terminal tabs & split panes (local Windows projects)
  2. Working Area nested Terminal tabs & split panes over Remote-SSH (e.g. Linux home server)
  3. Promoted standalone terminal tiles in Working Area
  4. Ordinary standalone VSCodium windows (bottom-panel terminal list, `TERMINAL` panel header, and status bar)
- Exact terminal-to-session correlation via private `OSC 6337` escape sequence + `VSCODIUM_TERMINAL_ID` fallback for `agy` and `omp` (including `terminal-broker` and `omp-atlas-attach` reattach).
- Click-to-jump from Hub Notifier desktop toasts and feed threads to the exact VSCodium window → Working Area tile → `Terminal` tab → split pane → terminal tab, with graceful fallback to existing project-tile open when no matching terminal is open.
- Smart Split clearing (`Needs input` stays until answered/resumed, calming pulse while focused; `Done` and `Failed` clear on ~1.5s dwell or keypress) with bidirectional sync to Hub Notifier (auto-dismiss toast + mark non-ask `Done` threads read).

**Explicit non-goals for v1:**
- In-editor "jump to next needing-attention terminal" hotkey or Working Area header attention queue bar.
- OS taskbar icon flashing / window badge pulsing.
- `claude` and `codex` OSC emitters (v1 covers `agy` and `omp` only; protocol remains provider-agnostic).
- Direct VSCodium → `agent-tracker` fallback when Hub Notifier desktop is closed.
- Auto-spawning or auto-reattaching a detached terminal when clicking a Hub Notifier notification with no open terminal.

## Architecture & Key Decisions

```text
agy / omp (local Windows or Remote-SSH Linux)
  ├─► PTY stdout: OSC 6337 (session_id, agent, state=attach|detach) ──► VSCodium xterm parser
  └─► hooks / exporter ──► agent-tracker (/api/events, sessions table)
                                │
                                ▼  WS /api/app/ws (threads + lightweight session_states deltas)
                       Hub Notifier Desktop (owner device key; single server WS)
                                │  ▲
         Loopback WS (127.0.0.1)│  │ editor-bridge.json (user-private 0600, random token)
         state pushes +         │  │ session bindings + terminalAttended (dismiss toast / mark Done read)
         focusSession jumps     ▼  │
                       VSCodium Electron Main Process (1 client per VSCodium install)
                                │  IPC fan-out (MultiplexerMainService + standalone windows)
                                ▼
             Working Area tile headers · Project Area Terminal tabs & split panes · Promoted tiles · Standalone bottom panel
```

- **Single local desktop bridge:** Preserves `agent-tracker`'s strict auth split (`/api/app/*` owner device key stays inside `hub-notifier`; VSCodium adds zero server WebSockets or new credentials), delivers <50ms click-to-jump and badge updates, and guarantees exact parity with Hub Notifier rules/dismissals/snoozes.
- **OSC 6337 + `VSCODIUM_TERMINAL_ID`:** Solves the `terminal-broker` / `persistent_host` reattach and manual-SSH gap where env-var-only or PID heuristics fail.
- **Multi-attach rule:** If 2+ terminals attach to the same `session_id`, all show live status; click-to-jump prefers the `writable` terminal, then most recently focused window/tile.
- **No-terminal fallback:** If no connected VSCodium instance holds `session_id`, Hub Notifier immediately falls back to its existing project opener (`focusRegisteredEditor` / `vscodium-insiders://`).

## Shared Wire Contracts

### 1. Private Terminal Escape Sequence (`OSC 6337`)
Emitted by `agy`, `omp`, `terminal-broker/client.cjs`, and `omp-atlas-attach` to the terminal PTY:
- Bind/update: `ESC ] 6337 ; session=<uuid> ; agent=<agy|omp> ; state=attach ; writable=<0|1> BEL` (or `ST` = `ESC \`)
- Unbind/exit: `ESC ] 6337 ; session= ; state=detach BEL`
- Safe no-op in terminals that do not register OSC 6337; strictly validated by VSCodium (UUID regex, allowed agent enum, max payload 512 bytes, control chars rejected).

### 2. `agent-tracker` `WS /api/app/ws` `session_states` Messages
Added alongside existing `{"t": "thread", "row": ...}` messages (backward-compatible for older Hub Notifier clients):
- Initial sync on connect: `{"t": "session_states", "full": true, "sessions": [SessionAttentionRow, ...]}`
- Incremental delta (1s loop / change-triggered): `{"t": "session_states", "full": false, "sessions": [...], "removed": ["<session_id>", ...]}`
- `SessionAttentionRow`:
  ```json
  {
    "session_id": "<uuid>",
    "agent": "agy | omp | claude | codex | unknown",
    "attention": "input | fail | done | stall | work | idle",
    "raw_state": "waiting | working | stalled? | idle | background | background? | ended",
    "needs": true,
    "unread": 1,
    "open_ask": true,
    "thread_key": "session:<uuid>",
    "latest_kind": "question | permission | stop | failed | clash | ...",
    "summary": "Short single-line status or question text (<=240 chars)",
    "machine": "itcupsws",
    "slug": "vscodium",
    "updated_at": 1797828000
  }
  ```

### 3. Hub Notifier ↔ VSCodium Loopback Bridge (`ws://127.0.0.1:<port>/v1/editor`)
- Discovery file: `%LOCALAPPDATA%\hub_notifier\editor-bridge.json` (Windows, user ACL) / `$XDG_RUNTIME_DIR/hub-notifier/editor-bridge.json` (Linux, `0600`), written atomically on startup and removed on clean shutdown:
  `{"protocol_version": 1, "port": 54321, "token": "<32-byte-hex>", "pid": 12345, "started_at": 1797828000}`
- Auth: `Authorization: Bearer <token>` header on loopback WebSocket upgrade; bind strictly to `127.0.0.1` only; reject non-loopback peers and mismatched tokens (`401`).
- **VSCodium → Hub Notifier:**
  - `hello`: `{"t": "hello", "instance_id": "<uuid>", "editor": "codium-insiders", "pid": 9999}`
  - `bindings`: `{"t": "bindings", "sessions": [{"session_id": "<uuid>", "agent": "agy", "writable": true, "focused": false, "last_active_at": 1797828000, "surface": "workingArea | promotedTile | standalone"}]}`
  - `terminal_attended`: `{"t": "terminal_attended", "session_id": "<uuid>", "trigger": "dwell | input", "observed_state": "done | fail | input"}`
  - `focus_ack`: `{"t": "focus_ack", "request_id": "<uuid>", "ok": true, "reason": ""}`
- **Hub Notifier → VSCodium:**
  - `attention_snapshot`: `{"t": "attention_snapshot", "full": true, "sessions": { "<session_id>": SessionAttentionRow }, "removed": []}`
  - `focus_session`: `{"t": "focus_session", "request_id": "<uuid>", "session_id": "<uuid>"}`

## Look Pages & Visual Design Picks

- **Visual review page:** [VSCodium × Hub Notifier — Terminal Attention Visual Design (v1)](https://pages.itcups-forge.ru/p/42ejEXoltPxmKOdSm2l6tA/vscodium-x-hub-notifier-terminal-attention-visual-design/) · source: `_review/terminal-attention-ui/` · expiry: `never`.
- **Picked treatments (`LOOK REPORT v1`, 2026-12-21):**
  1. **Terminal tab & split-pane:** `semantic-pills-glow` (**Semantic Icon + Top Accent & Pane Glow**) — shaped semantic icons (`?` / `✓` / `!` / spinner / `⏳`), 2px colored top accent strip + subtle tinted tab fill, split-pane top rail & breathing border pulse on unfocused `Needs input` panes, rich hover tooltip with latest Hub Notifier summary.
  2. **Tile header, utility tab & standalone window:** `header-wash-edge-glow` (**Tile Border Accent + Right-Edge Header Glow**) — full 2px tile border accent + right-side semantic header wash + compact priority badge (`? 1 input`, `✓ 1 done`, `! failed`, `↻ N`) while keeping the left `[machine | project]` capsule and left rail strictly machine-tinted.
  - *Harmonization note:* For the Project Area `Terminal` utility tab (visible when editing in `Files`), render the compact semantic badge (`? 1` / `✓ 1` / `! 1`) from `semantic-pills-glow` (configurable/easy CSS switch to bare dot if desired).

## Cross-Phase Invariants & Caveats

- **Machine-tint separation:** `multiplexer.machineTint` owns the left 2px rail, left capsule segment, and subtle left-to-base header wash; attention indicators own shaped icons, top hairline/perimeter border, and right-edge semantic wash. Never rely on color alone (always pair icon/shape + tooltip, and preserve High Contrast theme legibility without background washes).
- **Privacy & minimal data across boundaries:** VSCodium never sends terminal scrollback, commands, or file contents over the loopback bridge — only bound `session_id` UUIDs, surface metadata, and focus/attend acknowledgements.
- **No silent breakage on version skew:** Older `hub-notifier` clients ignore unknown `session_states` frames from `agent-tracker`; VSCodium degrades cleanly to zero badges when Hub Notifier is not running or `editor-bridge.json` is stale/missing.
- **Multi-repo coordination:** Follow each repo's `AGENTS.md` (tests, `CHANGELOG.md`, `README.md`, `project-capabilities` where active) in its own phase; `agent-tracker` is live on the home server — consult `live-system-safety` and `docs/targets/` before any deployment.

## Phases

| # | Phase | Status |
|---|---|---|
| 01 | [Agent Tracker live session-state deltas on `/api/app/ws`]([COMPLETED]_phase01_agent-tracker-session-deltas.md) | done |
| 02 | [Hub Notifier authenticated loopback editor bridge & click-to-jump]([COMPLETED]_phase02_hub-notifier-loopback-bridge.md) | done |
| 03 | [AI-Agents `agy` & `omp` OSC 6337 emitter and `VSCODIUM_TERMINAL_ID` fallback]([COMPLETED]_phase03_ai-agents-osc-emitter.md) | done |
| 04 | [VSCodium bridge client, OSC parser, focus routing & attention UI]([COMPLETED]_phase04_vscodium-bridge-osc-and-ui.md) | done |
| 05 | [End-to-end verification, documentation & VSCodium release publish]([IN-PROGRESS]_phase05_e2e-verification-and-rollout.md) | in progress |
