# Session-Aware Window, Tile, and Cross-Surface Terminal Recovery

- **Urgency:** high
- **Detail:** exhaustive

## Context and Goal

Closing a VSCodium window (`X`) or individual Working Area project tile (`×`) currently loses critical session and workspace continuity, and clicking **Open Project**, a notification, or a session row in **Hub Notifier**, **Project Hub**, or **Agent Tracker** cannot seamlessly reattach live `asess` background sessions or restart and resume exited `omp` and `agy` sessions inside VSCodium's Working Area:

1. **VSCodium closed-window & closed-tile gaps:**
   - `ClosedShell` (`src/vs/platform/multiplexer/common/closedTerminalState.ts`) strips `OSC 6337` agent bindings and terminal scrollback; once the 6s/60s PTY orphan grace expires (or the app exits when the last window closes), `ClosedProjectRestore` spawns blank shells and never invokes `TerminalAgentResumeCoordinator`.
   - `allocateClosedWindowDestination` (`src/vs/platform/multiplexer/common/closedWindows.ts`) mints fresh tile UUIDs (`multiplexer-<uuid>`), orphaning workspace-scoped terminal bindings (`vscodium.terminalAttention.bindings.v1`).
   - `ClosedProjectRestore.openFile` (`src/vs/workbench/electron-browser/multiplexer/closedProjectRestore.ts`) throws and aborts restoring the **entire window** if even a single previously open file was deleted or moved on disk, and omits cursor/scroll view-state, untitled buffers, and diff inputs.
   - Closing an individual project tile (`×`) discards its open files, terminal split tree, and agent bindings completely (no per-project snapshot and no `Reopen Closed Tile` action), while unsaved edits trigger blocking `Save / Don't Save` prompts on non-last window or tile close instead of silent hot-exit backup.
2. **`OSC 6337` & `asess` recovery gaps:**
   - `OSC 6337` (`shared_runtime/terminal_osc.py` and `reusable/terminal/terminal-broker/client.cjs` in `ai-agents`) omits `broker=<brokerId>` and `origin=<bg|fg>`.
   - `buildAgentResumeCommand` (`src/vs/workbench/contrib/terminal/browser/terminalAgentResume.ts`) hardcodes `agy --resume <id>` and `omp --resume=<id>` with zero awareness of `asess attach`, risking duplicate processes when a background broker is still alive or failing to preserve `*-bg` origin after `asess stop-idle` / reboot.
3. **Hub Notifier, Project Hub & Agent Tracker gaps:**
   - **Hub Notifier** (`phub path hub-notifier`): Toast/feed clicks fall back to opening the project folder without `sessionId` when no open terminal owns the session or VSCodium is closed; **Open Project** does not auto-reattach live detached `asess` sessions or work over Remote-SSH; mobile **Open on PC** (`POST /api/app/open`) lacks session recovery fields.
   - **Project Hub** (`phub path project-hub`): `EditorRouting` (`vscode/src/editorRouting.ts`) supports only live OMP `native_hosts` via `omp-atlas-attach`, hard-fails on `agy`/`asess` and exited/foreground sessions, forces standalone windows (`forceNewWindow: true`) instead of Working Area tiles, and opens bottom-panel terminals instead of the nested **Project Terminal**. Start Page lacks **Recently Closed** recovery and session-aware **Open Project** menus, and `phub open` lacks `--session` / `--attach` / `--resume`.
   - **Agent Tracker** (`phub path agent-tracker`): `app/editor_open.py` requires a live OMP `native_hosts` lease (blocking `agy`/`asess` `broker_alive` sessions and exited `--resume` sessions) and cannot cold-boot VSCodium when `0` `editor_windows` leases are active on the target desktop.

This plan delivers end-to-end, liveness-first session, terminal, and file continuity across **VSCodium**, **`ai-agents` (`asess`)**, **`agent-tracker`**, **`project-hub`**, and **`hub-notifier`**.

---

## Scope and Explicit Non-Goals

### In Scope
- **Window, tile & per-project workspace persistence in `vscodium`:** Auto-restore last Working Area/window on app relaunch; full restore on `Recently Closed Working Areas / Standalone Windows`; new `Working Area: Reopen Closed Tile` command/menu/shortcut; per-project workspace snapshot persistence when reopening any previously closed project folder; silent hot-exit dirty/untitled buffer backup on both window `X` and tile `×` close; editor cursor/scroll view-state; bounded terminal scrollback; and resilient missing-file skipping.
- **Liveness-first `asess` reattach vs restart-and-resume (`ai-agents` + `vscodium`):** Additive `OSC 6337` `broker` + `origin` fields; preserving active bindings across window/PTY close while keeping explicit `/exit` (`state=exit`) and `Ctrl-\ d` (`state=detach`) tabs as plain shells; deterministic `asess recover` CLI helper handling live `asess attach`, live OMP `persistent_host` attach, fail-closed `uncertain` fencing, and positive-exit `--resume` (preserving `bg` vs `fg` origin).
- **Cross-surface actions (`agent-tracker`, `project-hub`, `hub-notifier`, `phub` CLI):**
  - Session-specific clicks (Hub Notifier toast/feed, mobile **Open on PC**, Agent Tracker Session View & Atlas Inspector, `phub open --session`) focus the open terminal or open/restore the exact `machine` + `cwd`/worktree tile in VSCodium's **Working Area** and recover the session in its nested **Project Terminal**.
  - Zero-popup authenticated cold-start boot of VSCodium via Hub Notifier desktop + `EditorBridge` v2 when VSCodium is closed (`vscodium-insiders://working-area/open` trust-dialog fallback only when Hub Notifier desktop is offline).
  - Project-level **Open Project** restores the saved project snapshot and auto-reattaches live detached `asess` sessions (`attachedViews == 0`) in that **exact checkout**, surfacing sibling `.worktrees/<topic>`, other machines, and historical exited sessions in badges and explicit dropdown actions.
  - Project Hub Start Page **Recently Closed Working Areas & Tiles** strip.

### Explicit Non-Goals (YAGNI / Deferred)
- **Telegram Bot (`agent-notifier-telegram-bot`) inline deep-link buttons:** Explicitly excluded from this plan (deferred to backlog if wanted later).
- **Auto-opening sibling worktree or cross-machine tiles on plain "Open Project":** Sibling `.worktrees/<topic>` and remote checkouts with live `asess` sessions appear in badges/dropdowns rather than spawning unrequested extra tiles.
- **Auto-resuming agents that were explicitly exited or manually detached prior to window close:** Tabs where the user ran `/exit` (`⏹ Ended`) or `Ctrl-\ d` before closing the window revive as plain shells.
- **Implicit input theft on contested live sessions:** When another live terminal actively holds writable input (`attachedViews > 0` with active writer), attachment joins read-only first and exposes explicit 1-click **Take over input**.

---

## Locked-In Design Decisions

1. **Dual Window + Per-Project Persistence:** Relaunching VSCodium after last-window close auto-restores that window; `Recently Closed Working Areas / Windows`, `Reopen Closed Tile`, and opening a previously closed project folder all restore saved open files, dirty/untitled buffers, editor view-state, terminal split trees, recent scrollback, and active agent sessions.
2. **Liveness-First `asess` Recovery:** Any session whose `asess` broker or OMP persistent host is still alive reattaches via `asess attach` (or `omp-atlas-attach` for legacy OMP native hosts without `asess` broker IDs). Once positively verified exited or pruned (including after `asess stop-idle`, `asess rm`, or machine reboot), it restarts and resumes (`agy-bg -- --resume <id>` / `omp-bg -- --resume=<id>` when `origin == "bg"`, `agy --resume <id>` / `omp --resume=<id>` when `origin == "fg"`).
3. **Active-at-Close Rule:** Only terminals whose agent binding was active/attached at window or tile close auto-recover. Explicit `Ctrl-\ d` (`state=detach`) and clean CLI `/exit` (`state=exit`, `⏹ Ended`) revive as plain shells with scrollback (and sticky `⏹ Ended` badge/hint for exited tabs).
4. **Silent Hot-Exit on Window & Tile Close:** Both window `X` and Working Area tile `×` close persist dirty text models and untitled buffers silently without a blocking `Save / Don't Save` modal, rehydrating them dirty on reopen while keeping `Recover Retained Tile Backup` intact.
5. **Project-Level "Open Project" Scoping:** Restores saved project snapshot + auto-reattaches live detached `asess` sessions (`processStatus == "running"` and `attachedViews == 0`) in that **exact `(machine, cwd)` checkout**; exposes sibling `.worktrees/<topic>`, other machines, and historical exited sessions in badges/split-menu items.
6. **Working Area + Project Terminal Placement & Cold-Start Relay:** External opens default into the active **Working Area** tile + nested **Project Terminal**. When VSCodium is completely closed, Hub Notifier desktop cold-boots VSCodium cleanly and dispatches recovery over authenticated `EditorBridge` v2 with zero OS URL-confirmation popups (falling back to `vscodium-insiders://working-area/open` confirmation only when Hub Notifier desktop is not running).
7. **Contested Input Ownership Preservation:** Auto-writable when unattached (`attachedViews == 0`); read-only with explicit 1-click **Take over input** when another live terminal still owns input (preserving `exact-session-editor-recovery` contract).

---

## Repository Ownership & Resolution Map

Always resolve sibling checkouts dynamically via `phub path <slug>` — never hardcode machine-specific workspace paths:

| Project Slug (`phub path <slug>`) | Owned Responsibilities in This Plan | Phases |
|---|---|---|
| `ai-agents` | Additive `OSC 6337` `broker` + `origin` emission (`shared_runtime/terminal_osc.py`, `client.cjs`), SIGHUP vs explicit `Ctrl-\ d` detach semantics, deterministic `asess recover` CLI helper (`session_cli.py`), installed runtime sync | Phase 01 |
| `vscodium` | Last-window startup restore, `ProjectSnapshotsStore`, `ClosedTilesStore` + `Reopen Closed Tile`, silent tile/window hot-exit dirty/untitled backup, scrollback + view-state + missing-file resilience, `TerminalAgentResumeCoordinator` + `ClosedProjectRestore` `asess recover` wiring, detached `asess` auto-attach, `WorkingAreaLaunch` v2 & `HubNotifierBridgeClient` v2, Windows desktop + Linux `server_linux_x64` parity release | Phases 02, 03 |
| `agent-tracker` | Universal `/atlas/editor-open` & `app/editor_open.py` for `agy` + `omp` (live `asess`, live `native_hosts`, and exited `--resume`), closed-VSCodium relay over Hub Notifier `/api/app/ws`, `POST /api/app/open` mobile session relay, Sessions & Atlas Inspector UI buttons, `exact-session-editor-recovery` capability update | Phase 04 |
| `project-hub` | `EditorRouting` Working Area tile + Project Terminal placement + `asess recover` support, Start Page **Recently Closed** strip, project card & **Open Project** split-dropdown live/worktree/exited session actions, `phub open --session / --attach / --resume` CLI flags | Phase 05 |
| `hub-notifier` | `EditorBridge` v2 RPCs + Cold-Start VSCodium Boot Queue, toast/feed click fallback to `recoverSession`, session-aware **Open Project** (local + Remote-SSH) + worktree/exited dropdown, `/api/app/ws` `editor_recover` + mobile **Open on PC** session relay | Phase 06 |

---

## Module Map (`modular-code`)

Because `ai-agents` opts into `modular-code` (`reusable/INDEX.md`), reusable library components vs project adapters and project-only surfaces are strictly separated (`agent-plans` Rule 8):

| Component / Path | Classification | Spec Summary & Boundary | Built In |
|---|---|---|---|
| `<ai-agents>/reusable/terminal/terminal-broker/` (`session_cli.py`, `client.cjs`, `broker.cjs`, `INDEX.md`) | **Library** (`reusable/`) | Zero-project-import stdlib Python 3.10+ / Node PTY broker library: adds `asess recover` (with `--read-only` / `--takeover`), `asess takeover` in-place viewer input promotion (keyed by `clientId` / `VSCODIUM_TERMINAL_ID`), `OSC 6337` `broker` + `origin` + `state=exit` + `writable` flip emission in `client.cjs`, and SIGHUP vs explicit detach chord separation. Consumes launcher argv strictly via `TERMINAL_BROKER_*_CMD` env vars. | Phase 01 |
| `<ai-agents>/shared_runtime/` (`terminal_osc.py`, `terminal_setup.py`), `antigravity/` (`cli_launch.py`, `hooks.py`), `oh-my-pi/` (`extensions/tracker-runtime.ts`) | **Project Adapter** (`ai-agents`) | Wires `TERMINAL_BROKER_AGY_CMD` / `TERMINAL_BROKER_OMP_CMD` and `TERMINAL_BROKER_ORIGIN` (`bg` vs `fg`) into generated shims, emits `format_exit` on non-brokered `agy` shutdown, and re-asserts `OSC 6337` `broker`/`origin` fields in hooks. | Phase 01 |
| `vscodium` (`vscode/src/vs/platform/multiplexer/*`, `workbench/contrib/terminal/*`, `workbench/electron-browser/multiplexer/*`) | **Project-Only** (`vscodium`) | Window/tile/per-project `ClosedProjectState` v2 stores, silent hot-exit dirty/untitled backups, scrollback/view-state/missing-file resilience, `TerminalAgentResumeCoordinator` (`asess recover` + 1-click `Take over input`), `WorkingAreaLaunch` v2, and `HubNotifierBridgeClient` v2. | Phases 02, 03 |
| `<agent-tracker>/app/editor_open.py`, `editor_routes.py`, `appapi.py`, `frontend/` | **Project-Only** (`agent-tracker`) | Universal `omp` + `agy` `recovery_mode` (`attach_asess`, `attach_native_host`, `resume_exited`), `attach_asess` takeover support, closed-VSCodium `/api/app/ws` desktop relay, and mobile `POST /api/app/open` session relay. | Phase 04 |
| `<project-hub>/vscode/src/*`, `web/src/*`, `client/phub/cli.py` | **Project-Only** (`project-hub`) | Working Area + Project Terminal `EditorRouting` (including `asess takeover` + read-only toast action button), Start Page `Recently Closed` strip, session-aware **Open Project** split dropdown, and `phub open` CLI flags. | Phase 05 |
| `<hub-notifier>/app/lib/*` | **Project-Only** (`hub-notifier`) | `EditorBridge` v2 + empty-argv GUI cold-boot queue, toast/feed `recoverSession` fallback, local + Remote-SSH **Open Project** detached auto-attach, and `/api/app/ws` + mobile **Open on PC** consumers. | Phase 06 |

---

## Active Coordination & Cross-Phase Invariants

### 1. Coordination Gate with `itcupsserver` Peer Session `fdc65d22`
Peer session `fdc65d22-c1aa-46e4-852c-aaaeb25f7353` on `itcupsserver` (linked via `coord-41a7d1ed782c`, handoff `#443`) completed its `grill-me` Cycles 1 & 2 for `asess` enrichment in `ai-agents` and `agent-tracker` and explicitly confirmed **zero scope overlap** with our `OSC 6337` (`client.cjs` + `terminal_osc.py`) and `asess recover` reattach-or-resume scope (both deferred cleanly to this plan):
- **Touched by `fdc65d22`:** `reusable/terminal/terminal-broker/{session_cli.py,tui.py,broker.cjs}`, `shared_runtime/terminal_setup.py`, new `shared_runtime/asess_enricher.py`, and `app/appapi.py` in `agent-tracker`.
- **Provided by `fdc65d22` (consume, do not duplicate):** Backwards-compatible `asess list --json` / `status --json` fields `processStatus`, `harnessState`, `attachedViews`, `unseenOutcome`, `projectSlug`, `projectLabel` (`slug` or `slug:worktree`), `worktree`, `harness`, `model`, `effort`, `taskTitle`, `orchestration`; **project-wide local default (`root + subdirs + .worktrees`) with `--exact-cwd` flag for exact directory scoping**; running-first `asess attach` / `asess a` with `@last6` suffix + automatic `attended-sessions.json` / tracker attended write-back; `asess peek` (`final-screen.txt` / live snapshot without clearing attended); `autoCloseOnExit`; `asess rm`; and `asess stop-idle [--dry-run] [--rm]`.
- **Mandatory pre-edit rule for Phases 01, 03 & 04:** Always pass `--exact-cwd` when probing detached `asess` sessions for exact-checkout auto-reattach (and omit `--exact-cwd` when summarizing sibling `.worktrees/<topic>` badges!). Before editing `session_cli.py`, `broker.cjs`, `terminal_setup.py`, or `agent-tracker` `app/appapi.py`, run `tracker who ai-agents` / `tracker session fdc65d22` (via `antigravity/bridge.py`), fetch/pull latest `main`, and coordinate shared-file writes on `coord-41a7d1ed782c`.

### 2. Non-Negotiable Safety & Correctness Invariants
- **Never create a second writer on an active or uncertain conversation:** `asess recover` and `EditorRouting` must attach when a broker/host is alive and **fail closed** (exit `3` / receipt `"uncertain"`) if host liveness or transcript lock ownership cannot be positively determined as exited. Never silently fall back from a failed/uncertain live attach to `--resume`.
- **Never inject shell-interpolated strings:** All `sessionId` (canonical UUID), `brokerId` (`^[0-9a-f]{12}$` or validated `asess` ID), and `--origin` (`bg` | `fg`) values must pass strict regex allow-lists before `execFile` / `IShellLaunchConfig` / terminal `sendText`.
- **VSCodium client/server commit parity (`AGENTS.md`):** Whenever `vscodium` patches change IPC/remote channels (`src/vs/platform/terminal/`, `src/vs/server/`), both Windows desktop (`win32_x64`) and Linux Remote-SSH server (`server_linux_x64`) must match `product.json` `commit` SHA before rolling out to `itcupsserver` Remote-SSH tiles.
- **Windows headless subprocess safety (`windows-headless-launch-safety`):** Every background probe (`asess list --json`, `asess status`, Hub Notifier cold-start helper, extension subprocesses) on Windows must use `CREATE_NO_WINDOW` / `windowsHide: true` with `shell: false` and console `python.exe` (never `pythonw.exe` when reading stdout/exit codes, and never `CREATE_NEW_CONSOLE` or bare `cmd`).
- **Privacy & policy boundaries:** Respect `no-logs` and `metadata-only` project flags in `agent-tracker` (`editor_open.py` must continue withholding `cwd` and refusing cross-machine path disclosure on restricted projects) and scrub/bound terminal scrollback snapshots so control sequences cannot execute on replay.

---

## Cross-References

- **Related `vscodium` plans:**
  - `docs/plans/[COMPLETED]_2026-12-23_working-area-startup-and-window-history/`
  - `docs/plans/[IN-PROGRESS]_2026-12-21_vscodium-hub-notifier-terminal-attention/`
  - `docs/plans/[IN-PROGRESS]_2026-12-21_session-lifecycle-states-focus-calming-and-statuslines/`
  - `docs/usage.md` (Project Multiplexer, Closed Window History, Terminal Attention)
- **Related `agent-tracker` plans & capabilities (`phub path agent-tracker`):**
  - `docs/plans/[IN-PROGRESS]_2026-12-03_omp-session-recovery/README.md`
  - `docs/capabilities/atlas/exact-session-editor-recovery.md`
- **Related `ai-agents` guides (`phub path ai-agents`):**
  - `docs/guides/background-sessions.md`

---

## Phases

| # | Phase | Status |
|---|---|---|
| 01 | [AI-Agents OSC 6337 Provenance & Unified `asess` Recovery Helper]([COMPLETED]_phase01_ai-agents-osc-and-asess-recovery.md) | done |
| 02 | [VSCodium Window, Closed-Tile & Per-Project Snapshot Persistence]([IN-PROGRESS]_phase02_vscodium-window-tile-and-scrollback-persistence.md) | in progress |
| 03 | [VSCodium Liveness-First Agent Recovery, Detached Auto-Attach & Bridge v2](phase03_vscodium-agent-recovery-and-external-protocol.md) | pending |
| 04 | [Agent Tracker Universal Session Editor-Open & Closed-Editor Relay]([IN-PROGRESS]_phase04_agent-tracker-universal-editor-open-and-relay.md) | in progress |
| 05 | [Project Hub Working Area Session Routing, Start Page Recovery & CLI Parity]([IN-PROGRESS]_phase05_project-hub-routing-start-page-and-cli.md) | in progress |
| 06 | [Hub Notifier Cold-Start Bridge v2, Session-Aware Open & Mobile Relay]([IN-PROGRESS]_phase06_hub-notifier-cold-start-bridge-and-mobile-relay.md) | in progress |
