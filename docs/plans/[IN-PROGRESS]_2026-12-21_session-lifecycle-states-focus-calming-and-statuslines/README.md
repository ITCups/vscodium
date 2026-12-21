# Session Lifecycle States, Focus Calming & Statusline Sync

- **Urgency:** normal
- **Detail:** detailed

## Summary

Upgrade the end-to-end agent session state pipeline across `agent-tracker`, `hub-notifier`, `ai-agents` (`agy` and `omp`), `vscodium`, and `project-hub` so every surface accurately distinguishes **13 first-class session states** (including unseen `Completed` vs. seen `Idle`, `Waiting for processes` vs. actively `Working`, split `Approval` / `Question` / `Review`, `Failed`, `Limit`, `Aborted`, `Stalled`, `Starting/Auth`, and sticky `Ended`), transitions unseen outcomes (`Completed` / `Failed` / `Limit`) to `Idle` in both VSCodium and `agy`/`omp` statuslines after terminal focus, and **latches pulsing off per prompt** across all VSCodium surfaces (including Working Area tile outer borders) once the user focuses a `Needs Input` terminal.

## Scope & Explicit Non-Goals (YAGNI)

**In scope:**
- **Canonical 13-state two-tier model:** All 13 fine-grained states flow end-to-end (`agent-tracker` → `hub-notifier` → `vscodium` + `agy`/`omp` statuslines + `agent-tracker` Web/Atlas + `project-hub` side panel). Statuslines, hover tooltips, and VSCodium pills display the exact sub-state glyph & label; VSCodium tab/pane/tile color washes stay within ~6–7 unmistakable color families so `multiplexer.machineTint` remains readable (with **Violet/Indigo `#a78bfa`** for `Waiting for processes` to avoid Teal Remote-SSH tint overlap, and subtle muted top strips for `Aborted`/`Ended`).
- **Persistent `Completed` / `Failed` / `Limit` → `Idle` transitions:** Remove `agent-tracker`'s 300s `RECENT_STOP_DONE_S` auto-expiry; clear to `Idle` on ~1.5s focused dwell or keypress in VSCodium (with an already-focused guard so outcomes finishing while focused stay visible until next keypress or blur→refocus).
- **Sticky `Aborted` and `Ended`:** `Aborted` remains visible until next prompt or keypress; clean CLI exit enters sticky `Ended` until an agent restarts in that terminal or the tab closes (distinct from detaching a persistent `agy-bg`/`omp-bg` broker).
- **Latched pulse-off for `Needs Input`:** Focusing a `Question`/`Approval`/`Review` terminal permanently silences pulsing for that specific prompt across tab icons, split panes, Working Area tile outer borders, promoted tiles, and standalone terminal lists — even if the user clicks away — stepping the amber border, pill, and right-edge wash down to **softened amber (`~50%` opacity)** so unseen pulsing prompts stand out sharply while owed answers remain visible, and also dismisses Hub Notifier's floating desktop popup.
- **Hybrid attendance propagation to `agy` & `omp` statuslines (local Windows + Remote-SSH Linux):** Server-persisted `sessions.attended_at` in `agent-tracker` + bounded ~3–5s poll *only while* a session is in unseen `Completed`/`Failed`/`Limit` (zero idle polling once `Idle`), paired with Hub Notifier's local read-only `attended-sessions.json` watermark beside `editor-bridge.json` for instant offline-safe local updates.
- **Accurate `Waiting for processes` across `agy` and `omp`:** Single `Waiting` state covering all active async waits (`agy` `Stop(fullyIdle=false)` + background `run_command` / `invoke_subagent` / `schedule`, `omp` `awaitingAsyncWork` / bash & eval jobs, wrapped processes) with active-waiter breakdown in tooltips and statuslines; background daemons excluded once a turn finishes.

**Explicit non-goals (YAGNI):**
- `claude` and `codex` statusline updates or OSC 6337 emitters (wire contracts remain provider-agnostic).
- Modifying the closed-source `antigravity-cli` binary to forward PTY focus (`CSI I`) to `statusline.py`.
- Splitting `Waiting for processes` into separate top-level VSCodium states per waiter type.
- OS taskbar icon flashing or new global jump-to-next hotkeys.

## Canonical 13-State Taxonomy & Two-Tier Visual Mapping

| Priority | `detail_state` | Legacy `attention` Bucket | Color Family | Glyph / Pill | Focus / Clear Semantics |
|---|---|---|---|---|---|
| 12 | `approval` | `input` | Amber (Needs You) | `! Approval` | Latches pulse-off on focus (static amber stays until resolved); dismisses Hub Notifier popup |
| 11 | `question` | `input` | Amber (Needs You) | `? Question` | Same as `approval` |
| 10 | `review` | `input` | Amber (Needs You) | `◎ Review` | Same as `approval` |
| 9 | `fail` | `fail` | Red (Problem) | `✗ Failed` | Clears to `idle` on ~1.5s focused dwell or keypress (already-focused guard) |
| 8 | `limit` | `fail` | Red / Crimson | `⊘ Limit` | Clears to `idle` on ~1.5s focused dwell or keypress (already-focused guard) |
| 7 | `done` | `done` | Green (Unseen Done) | `✓ Completed` | No 300s expiry; clears to `idle` on ~1.5s focused dwell or keypress (already-focused guard) |
| 6 | `stall` | `stall` | Ochre (Stale) | `⏳ Stalled` | Clears when session resumes, completes, or ends |
| 5 | `work` | `work` | Blue (Active) | spinner `Working` | Active LLM generation / foreground tool execution |
| 4 | `waiting_bg` | `work` *(legacy)* | Violet / Indigo (`#a78bfa`) | `◷ Waiting` | Yielded waiting on subagents, background commands, timers, or wrapped runs; tooltips/statuslines show waiter breakdown |
| 3 | `starting` | `work` *(legacy)* | Blue-muted | `◷ Starting` | CLI initializing / authenticating |
| 2 | `aborted` | `idle` *(legacy)* | Muted Amber / Slate | `■ Aborted` | Stays visible until next prompt or keypress (never auto-cleared by focus alone) |
| 1 | `idle` | `idle` | Muted Gray | `○ Idle` | Seen/quiet live session waiting for next prompt |
| 0 | `ended` | `idle` *(legacy)* | Dimmed Gray | `⏹ Ended` | Clean CLI exit; sticky on open terminal tab until agent restarts or tab closes |

*Tie-breaking for tile/pane roll-up:* Within the Needs You tier (`approval` / `question` / `review`), any **unseen/pulsing** terminal takes visual pulsing precedence over a **calmed** terminal so the tile outer border stops pulsing only when every Needs You terminal in that tile has been focused.

## Shared Wire Contracts (Additive & Backward-Compatible)

1. **`agent-tracker` `WS /api/app/ws` `SessionAttentionRow` (additive fields):**
   - Retains existing `attention` (`input | fail | done | stall | work | idle`) for older clients, plus adds:
     - `detail_state`: `"approval" | "question" | "review" | "fail" | "limit" | "done" | "stall" | "work" | "waiting_bg" | "starting" | "aborted" | "idle" | "ended"`
     - `stop_outcome`: `"" | "completed" | "aborted" | "error" | "limit"`
     - `attended_at`: `int` (Unix epoch seconds, `0` when unattended)
     - `attention_since`: `int` (stable epoch seconds of the active prompt/outcome — `waiting_at`/`latest_at` for `Needs Input`, `last_stop_at` for `done`/`fail`/`limit`/`aborted`, `ended_at` for `ended` — so benign heartbeats bumping `updated_at` never re-trigger pulsing on a calmed prompt)
     - `wait_summary`: `str` (bounded single-line breakdown, e.g. `"2 workers, 1 cmd"`, redacted when `metadata-only`/`no-logs`)
2. **`agent-tracker` Attendance Endpoint (`POST /api/app/sessions/{session_id}/attended`):**
   - Device-authenticated (`/api/app/*`), owner-scoped; body `{"attended_at": <epoch>, "trigger": "dwell|input|focus|read", "observed_state": "<detail_state>"}`.
   - Advances `sessions.attended_at = GREATEST(COALESCE(attended_at, 0), %s)` monotonically (never moves backward).
   - Existing `POST /api/app/read` also advances `sessions.attended_at` for any `session:<uuid>` thread key so mobile/desktop feed reads stay symmetric with VSCodium focus.
   - Lightweight read endpoint for `agy`/`omp` agents (`GET /api/sessions/{session_id}/attendance` or piggybacked on existing session status/poll endpoint): returns `{"attended_at": <int>, "last_stop_at": <int|null>, "detail_state": "<str>"}` so bounded 3–5s unseen-outcome polls stay tiny and read-only.
3. **Hub Notifier ↔ VSCodium Loopback Bridge (`editor_bridge.dart` ↔ `hubNotifierBridgeClient.ts`):**
   - `terminal_attended` adds `"trigger": "focus"` (in addition to `"dwell" | "input"`) and carries `"detail_state"`.
   - On `trigger: "focus"` for `approval`/`question`/`review`, Hub Notifier dismisses any floating desktop popup for that session without clearing `open_ask` or `needs`.
   - On `trigger: "dwell" | "input"` for `done`/`fail`/`limit`, Hub Notifier updates its in-memory store, writes `%LOCALAPPDATA%\hub_notifier\attended-sessions.json` (Windows) / `$XDG_RUNTIME_DIR/hub-notifier/attended-sessions.json` (Linux) atomically (`0600`), marks non-ask unread threads read, and posts `/api/app/sessions/{id}/attended` to `agent-tracker` (queued via outbox when offline).
4. **Private `OSC 6337` Extension (`terminal_osc.py` ↔ `terminalAttention.ts`):**
   - Existing attach: `ESC ] 6337 ; session=<uuid> ; agent=<agy|omp> ; state=attach ; writable=<0|1> BEL`
   - Broker detach (session keeps running elsewhere): `ESC ] 6337 ; session= ; state=detach BEL` → clears terminal binding back to plain shell.
   - Clean CLI exit (agent process ended in this terminal): `ESC ] 6337 ; session=<uuid> ; agent=<agy|omp> ; state=exit BEL` → retains sticky `ended` badge on that terminal tab until a new `attach` arrives or the tab closes.

## Look Pages

- **Round 1 baseline (approved `semantic-pills-glow` + `header-wash-edge-glow`):** [VSCodium × Hub Notifier — Terminal Attention Visual Design (v1)](https://pages.itcups-forge.ru/p/42ejEXoltPxmKOdSm2l6tA/vscodium-x-hub-notifier-terminal-attention-visual-design/) · source: `_review/terminal-attention-ui/` · expiry: `never`.
- **13-State & Focus-Calming interactive preview:** [Session Lifecycle States, Latched Focus Calming & Statusline Parity (v1)](https://pages.itcups-forge.ru/p/YzQ7s_Kre3rmsmjqEDTnAA/session-lifecycle-states-latched-focus-calming-statusline-pa/) · source: `_review/session-lifecycle-states/` · expiry: `never`.
- **Picked treatments (`LOOK REPORT v1`, 2026-12-21):**
  1. **13-state color family & Waiting-for-processes accent (`state-palette-and-async`):** `violet-async-distinct` (**Violet/Indigo Waiting `#a78bfa`**, avoiding Teal Remote-SSH machine-tint overlap, with subtle top accents on `Aborted`/`Ended` tabs).
  2. **Focused / calmed Needs Input treatment (`calmed-needs-input`):** `softened-amber` (**Softened Amber Border & Wash After Focus** — pulse stops and border/pill/right-edge wash step down to ~50% amber opacity so unseen pulsing prompts stand out sharply).
  3. **AGY & OMP statusline parity (`statusline-parity`):** Approved as shown (unified glyphs/labels, waiter breakdown, hybrid attendance sync; `Waiting` aligned to violet/indigo styling).

## Related Plans & Cross-References

- Builds directly on [VSCodium × Hub Notifier — Terminal Attention Integration]([IN-PROGRESS]_2026-12-21_vscodium-hub-notifier-terminal-attention/README.md).
- Touches 5 projects (use `phub path <slug>`): `agent-tracker`, `hub-notifier`, `ai-agents`, `vscodium` (this repo), and `project-hub`.

## Cross-Phase Invariants & Caveats

- **Strict backward compatibility during staged rollout:** Roll out in order `agent-tracker` → `hub-notifier` → `ai-agents` → `vscodium` → `project-hub`. Every new JSON field, DB column, and OSC verb must be additive so mixed client/server versions degrade cleanly without breaking existing attention badges or WebSockets.
- **Privacy flags (`metadata-only`, `no-logs`):** Never leak command text, prompt text, or file names in `wait_summary` or `summary` for restricted projects; emit only generic counts/labels (e.g. `"2 helpers"` / `"Waiting for processes"`).
- **Zero idle polling in statuslines:** `agy/statusline.py` stays 100% network-free; `agy`'s host service and `omp`'s tracker bridge poll `attended_at` only while a session is in an unseen clearable outcome (`done` / `fail` / `limit`), stopping immediately once `attended_at >= last_stop_at`, a new turn begins, or a bounded ceiling (e.g. 24h) is reached.
- **Live system safety:** `agent-tracker` runs live on the home server — consult `live-system-safety` and `agent-tracker`'s `docs/targets/` before any migration or deployment, and keep migrations strictly additive (`ALTER TABLE ... ADD COLUMN IF NOT EXISTS`).
- **Machine-tint separation & High Contrast:** Preserve `multiplexer.machineTint` on left rail + `[machine | project]` capsule; pair every color family with a distinct glyph/label and preserve High Contrast legibility without background washes.

## Phases

| # | Phase | Status |
|---|---|---|
| 01 | [Agent Tracker 13-state model, `stop_outcome`, `attended_at` & UI/Atlas sync]([COMPLETED]_phase01_agent-tracker-states-and-attendance.md) | done |
| 02 | [Hub Notifier attendance persistence, local watermark & focus popup dismiss]([COMPLETED]_phase02_hub-notifier-attendance-and-popup-calm.md) | done |
| 03 | [AI-Agents `agy` & `omp` outcomes, async waits, OSC `exit` & statuslines]([COMPLETED]_phase03_ai-agents-outcomes-waiting-and-statuslines.md) | done |
| 04 | [VSCodium 13-state two-tier UI, latched pulse-off & already-focused guards]([COMPLETED]_phase04_vscodium-13-state-ui-and-latched-pulse-calm.md) | done |
| 05 | [Project Hub fallback parity, E2E verification & staged multi-repo rollout]([IN-PROGRESS]_phase05_project-hub-compat-verification-and-rollout.md) | in progress |
