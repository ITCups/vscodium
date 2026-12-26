# Phase 01 — AI-Agents OSC 6337 Provenance & Unified `asess` Recovery Helper

- **Target Repository:** `ai-agents` (resolve checkout via `phub path ai-agents`)
- **Detail:** exhaustive
- **Prerequisites:** Reconcile in-flight `asess` enrichment state with peer session `fdc65d22-c1aa-46e4-852c-aaaeb25f7353` (`coord-41a7d1ed782c`) before modifying `session_cli.py`, `broker.cjs`, or `terminal_setup.py`.

---

## Goal and Scope

Establish the authoritative runtime contract in `ai-agents` that every higher layer (`vscodium`, `project-hub`, `hub-notifier`, `agent-tracker`) relies on to identify, reattach, or restart-and-resume `omp` and `agy` sessions without race conditions or second-writer corruption:

1. **Additive `OSC 6337` provenance (`broker` + `origin`):** Emit `broker=<brokerId>` and `origin=<bg|fg>` alongside `session=<uuid>;agent=<agy|omp>;state=attach;writable=<0|1>` from both `terminal-broker` (`client.cjs`) and direct foreground emitters (`shared_runtime/terminal_osc.py`, `antigravity/hooks.py`, `oh-my-pi/extensions/tracker-runtime.ts`).
2. **Window-close SIGHUP vs explicit `Ctrl-\ d` detach distinction:** Ensure `OSC 6337;session=;state=detach` is emitted **only** when the user explicitly triggers the detach chord (`Ctrl-\ d`) while the client TTY remains open as an interactive shell — never on PTY EOF/SIGHUP when VSCodium closes a window or tile.
3. **Deterministic `asess recover` subcommand (`session_cli.py`):** Provide a single cross-platform (Windows + Linux), shell-injection-safe CLI command that:
   - Reattaches via `asess attach` whenever a matching `asess` broker is alive (`brokerId` first, then running `sessionId` match),
   - Delegates live enrolled OMP native hosts (without an `asess` broker) to `omp -r <sessionId>` (`persistent_host.py`),
   - Fails closed (`exit_code = 3`) if host/writer liveness is `uncertain`,
   - Restarts and resumes (`agy-bg`/`omp-bg` for `origin=bg`, `agy`/`omp` for `origin=fg`) once the previous process is positively verified exited or pruned (including after `asess stop-idle`, `asess rm`, or machine reboot).

### Non-Goals for Phase 01
- Modifying VSCodium TypeScript patches (owned by Phases 02–03).
- Changing `asess` TUI layout or duplicating `fdc65d22`'s `asess_enricher.py` metadata fields (`attachedViews`, `processStatus`, `projectSlug`, `worktree`).

---

## Codebase Anchors (`phub path ai-agents`)

- `shared_runtime/terminal_osc.py`:
  - `OSC_CODE = 6337`, `format_bind(session_id, agent, *, writable=True, broker_id=None, origin=None)`, `format_exit(session_id, agent)`, `format_detach()`, `emit_to_tty(...)`.
- `reusable/terminal/terminal-broker/client.cjs` & `broker.cjs` & `INDEX.md`:
  - `resolveAgentOscTarget(accessFile, access)` (reads `access.binding` and sibling `external-session.json`), `formatAgentOsc(...)`, `RESET_ON_DETACH`, `message.event === 'exit'` / `'input-granted'` / `'input-revoked'` handlers, detach-key handler vs socket/TTY close teardown, `broker.cjs` `takeover-view` / `promote-client` handler, and module documentation in `reusable/terminal/terminal-broker/INDEX.md`.
- `reusable/terminal/terminal-broker/session_cli.py`:
  - CLI subparsers (`start`, `attach` / `a`, `list` with `fdc65d22`'s project-wide default + `--exact-cwd`, `status`, `stop`, `resume-targets`, `resume-attach`, plus `fdc65d22`'s `peek`, `rename`, `wake`, `rm`, `stop-idle`, and our new `recover` and `takeover`).
  - Shortcut definitions (`--shortcut agy`, `--shortcut omp` in `agy-bg` / `omp-bg` shims) vs `antigravity/cli_launch.py` (`TRACKER_SESSION_SURFACE=interactive` auto-brokered `agy`).
- `antigravity/cli_launch.py` & `antigravity/hooks.py`:
  - `cli_launch.launch(...)` sets `TRACKER_SESSION_SURFACE='interactive'` for plain `agy` while `agy-bg` sets `surface='background'` (or `--shortcut agy`). Stamp `TERMINAL_BROKER_ORIGIN=bg` in `agy-bg`/`omp-bg`/`asess start` and `TERMINAL_BROKER_ORIGIN=fg` in `cli_launch.py` transparent wrapping (and direct non-brokered runs).
- `oh-my-pi/extensions/tracker-runtime.ts` & `oh-my-pi/persistent_host.py`:
  - Direct `OSC 6337` emitter for foreground/native-host `omp` and `persistent_host.py` (`_broker_targets`, `_broker_attachment`, `_known_exited`, `windows_dispatch.writer_exited`).
- `shared_runtime/terminal_setup.py`:
  - Installs `session_cli.py`, `client.cjs`, `broker.cjs`, and platform shims (`asess`, `agy-bg`, `omp-bg`) into `%LOCALAPPDATA%/ai-agents/bin` + `%LOCALAPPDATA%/AI-Agents/terminal/` on Windows and `~/.local/bin` + `~/.local/share/ai-agents/terminal/` on Linux.
- `docs/guides/background-sessions.md`:
  - User-facing `asess` command reference table (update autonomously per `user-docs` rule).

---

## Explicit Contracts & Data Shapes

### 1. Additive `OSC 6337` Wire Grammar
All existing parsers split on `;` into key-value pairs. Keep existing keys identical and append validated optional keys:

```text
# Active attach / re-assert:
\x1b]6337;session=<uuid>;agent=<agy|omp>;state=attach;writable=<0|1>[;broker=<brokerId>][;origin=<bg|fg>]\x07

# Clean CLI exit (sticky Ended badge in VSCodium; do NOT auto-resume on window reopen):
\x1b]6337;session=<uuid>;agent=<agy|omp>;state=exit\x07

# Explicit user detach chord ONLY (Ctrl-\ d returning live shell prompt):
\x1b]6337;session=;state=detach\x07
```

Validation invariants:
- `broker`: `^[a-zA-Z0-9_-]{6,64}$` (canonical `brokerId` hex/slug from `session_dir.name` or `info["brokerId"]`); omit key when running purely in foreground (`AGY_NO_BROKER=1` or non-brokered `omp`).
- `origin`: `'bg'` when started via `agy-bg`, `omp-bg`, `asess start`, or agent-launched `surface=background`; `'fg'` when started via plain `agy` (even if transparently wrapped by `cli_launch.py`) or plain `omp`.

### 2. `asess recover` CLI Contract
Keep `reusable/terminal/terminal-broker/session_cli.py` stdlib-only with zero direct project/skill imports (following `fdc65d22`'s `TERMINAL_BROKER_ENRICHER` / env-injected command pattern such as `TERMINAL_BROKER_OMP_CMD` and `TERMINAL_BROKER_AGY_CMD`!).

```text
asess recover \
  --agent <agy|omp> \
  --session <uuid> \
  [--broker <broker-id>] \
  [--origin <bg|fg>] \
  [--cwd <abs-path>] \
  [--takeover | --read-only] \
  [--dry-run --json]
```

Resolution state machine & exit codes:
1. **Validate inputs:** Reject non-UUID `--session`, unknown `--agent`, or invalid `--broker` with `exit_code = 2` (never invoke a shell).
2. **Check live `asess` broker inventory (`default_sessions_dir()`):**
   - If `--broker` is given and alive AND its synced `sessionId` matches `--session` (or has not yet rotated away to a different UUID): select `action = "attach_asess"`, target `<brokerId>`.
   - Else scan live running `asess` sessions matching `--session` (`binding.sessionId == session` or `externalSessionId == session`):
     - Exactly `1` running match -> `action = "attach_asess"`, target `match.brokerId`.
     - `> 1` running matches -> **fail closed** (`exit_code = 3`, stderr: `"Multiple live asess brokers claim session <uuid>; inspect with asess list --global"`).
3. **Check live enrolled OMP `persistent_host` (when `--agent omp` and no live `asess` match):**
   - Delegate to configured `TERMINAL_BROKER_OMP_CMD` with `["--resume=" + session_id, *(["--takeover"] if takeover else [])]` when `--origin fg` or when an enrolled host directory claims `session_id` (since `persistent_host.py` already enforces live `atlas_attach.py` vs `_known_exited` / `writer_exited` positive-exit fencing and refuses uncertain state without starting a second writer!).
4. **Positive-exit restart & resume (no live broker/host exists):**
   - If `--read-only` was passed: do **not** spawn a new writer when no live broker/host exists! Print `"Session <uuid> is not currently running (read-only attach skipped)."` (or JSON `"action": "skipped_read_only_exited"`) and exit `0`.
   - If `--dry-run --json`: print `{"schemaVersion": 1, "action": "attach_asess" | "attach_omp_host" | "resume_bg" | "resume_fg" | "skipped_read_only_exited" | "blocked_uncertain", "sessionId": "...", "agent": "...", "brokerId": "...", "argv": [...]}` and exit `0` (`3` if `blocked_uncertain`).
   - If `--origin bg`: start a new persistent `asess` session in `--cwd` (or current working directory) and attach immediately:
     - `agy`: equivalent to `agy-bg -- --resume <session_id>` (via `TERMINAL_BROKER_AGY_CMD` / discovered `agy-bg` shim contract).
     - `omp`: equivalent to `omp-bg -- --resume=<session_id>` (via `TERMINAL_BROKER_OMP_CMD`).
   - If `--origin fg` (default when omitted): exec/run foreground launcher directly in current TTY:
     - `agy`: `[...TERMINAL_BROKER_AGY_FG_CMD, "--resume", session_id]` (respecting `cli_launch.py` default wrapping so interactive `agy` regains wakeability).
     - `omp`: `[...TERMINAL_BROKER_OMP_CMD, f"--resume={session_id}"]`.

### 3. In-Place Input Promotion (`asess takeover`) Contract
Enable 1-click **Take over input** from VSCodium, Project Hub `EditorRouting`, Hub Notifier, and Agent Tracker without restarting an already-attached read-only `client.cjs` terminal:

```text
asess takeover <broker-or-session-id> [--terminal-id <vscodium-terminal-uuid> | --client <client-id>] [--json]
```
- When `client.cjs` attaches to `broker.cjs`, pass `terminalId: process.env.VSCODIUM_TERMINAL_ID || undefined` (validated UUID) in the `attach` / `resume-attach` request so `broker.cjs` records `view.terminalId` alongside `view.client` and `view.requestId`.
- `asess takeover` connects to the resolved running `broker.cjs` using its local `access.json` secret and sends `action: "promote-client"` (matching `terminalId` when `--terminal-id` is given, `clientId` / `requestId` when `--client` is given, or promoting the sole/most-recent read-only attached client when unambiguous; works for **both** `agy` and `omp` `asess` brokers even when `binding` is `null`!).
- `broker.cjs` fences the previous writer's epoch/lease, grants writable lease to the promoted client (`event: "input-granted"`), and notifies the demoted client (`event: "input-revoked"`).
- On `event: "input-granted"`, `client.cjs` enables stdin forwarding and immediately re-emits `OSC 6337;session=<uuid>;agent=<agy|omp>;state=attach;writable=1;broker=<brokerId>;origin=<bg|fg>`; on `event: "input-revoked"`, the demoted `client.cjs` disables stdin forwarding and re-emits `writable=0` so VSCodium's tab chrome and 1-click `Take over input` pill update instantaneously!

---

## Ordered Implementation Steps

1. **Pre-flight sync with `fdc65d22`:**
   - Check `git status`, `git log -n 5`, and `bridge.py -- session fdc65d22 --json` in `ai-agents`. If `fdc65d22` has landed or has an active branch for `asess` enrichment, branch/worktree from that integrated baseline (`.worktrees/asess-recovery-contract`).
2. **Extend `shared_runtime/terminal_osc.py` & callers:**
   - Add optional `broker_id: str | None = None` and `origin: str | None = None` parameters to `format_bind(...)` with strict regex/enum validation.
   - In `antigravity/cli_launch.py`, export `TERMINAL_BROKER_ORIGIN = "fg"` when transparently wrapping interactive `agy` (unless already set to `"bg"` by `agy-bg`). For non-brokered interactive runs (`AGY_NO_BROKER=1` or broker unavailable), read the latest active session UUID recorded for `VSCODIUM_TERMINAL_ID` / state dir after `runner([executable, *args_list])` returns and call `terminal_osc.emit_to_tty(terminal_osc.format_exit(session_id, "agy"))` on clean exit so non-brokered `agy` also sets VSCodium's sticky `⏹ Ended` badge (`activeAtClose: false`).
   - In `antigravity/hooks.py` and `oh-my-pi/extensions/tracker-runtime.ts`, read `TERMINAL_BROKER_ID` (if present) and `TERMINAL_BROKER_ORIGIN` (`"bg"` vs `"fg"`, defaulting to `"fg"`) when re-asserting `OSC 6337` on `SessionStart` / `PreInvocation` / `Stop`.
3. **Fix exit, writable-flip, and detach vs PTY-close in `reusable/terminal/terminal-broker/client.cjs` & `broker.cjs`:**
   - Pass `brokerId` and `origin` (`config.json` `'origin': 'bg' | 'fg'`) into `access.json` / client attach metadata so `client.cjs` `formatAgentOsc(...)` includes `broker=<brokerId>;origin=<bg|fg>`.
   - **Emit `state=exit` on hosted child process exit (`F-01`):** In `client.cjs`, when `message.event === 'exit'` arrives from `broker.cjs` (or on initial attach when `!state.running`), resolve the session target via `resolveAgentOscTarget` and emit `\x1b]6337;session=${sessionId};agent=${agent};state=exit\x07` (`formatAgentOscExit`) **instead of** `AGENT_OSC_DETACH`! That guarantees `/exit` in `agy`, `agy-bg`, `omp`, and `omp-bg` all leave `exited: true, activeAtClose: false` (`⏹ Ended`) in VSCodium and never auto-resume on window reopen.
   - **Emit `OSC 6337` `writable=1` / `writable=0` on live lease changes (`F-02`):** In `client.cjs`, re-emit `formatAgentOsc({ ..., writable: true })` on `message.event === 'input-granted'` and `formatAgentOsc({ ..., writable: false })` on `message.event === 'input-revoked'`, updating local stdin forwarding gate in-place.
   - Audit every codepath in `client.cjs` that writes `RESET_ON_DETACH` (`AGENT_OSC_DETACH`):
     - **Keep** `AGENT_OSC_DETACH` strictly when detachment was triggered by the user's `detachChord` (`Ctrl-\ d`) or explicit user detach control message while `process.stdout.isTTY` remains open as a shell.
     - **Suppress** `AGENT_OSC_DETACH` when teardown was caused by `stdin`/`stdout` EOF, `SIGHUP`, `EIO`/`EPIPE`, or process termination (window/tab close), and when the hosted child process exited (`state=exit` emitted above).
4. **Implement `asess recover`, `asess takeover`, & shim env wiring (`session_cli.py` + `broker.cjs` + `shared_runtime/terminal_setup.py`):**
   - Update `shared_runtime/terminal_setup.py` shim templates (`asess`, `agy-bg`, `omp-bg` on Windows `.ps1`/`.cmd`/MSYS and POSIX shell) to export `TERMINAL_BROKER_AGY_CMD` alongside existing `TERMINAL_BROKER_OMP_CMD` and stamp `--origin bg` on `agy-bg` / `omp-bg` / `asess start`.
   - Implement `cmd_recover` (`asess recover`) and `cmd_takeover` (`asess takeover` + `broker.cjs` `promote-client`) following the exact contracts above.
5. **Update `reusable/terminal/terminal-broker/INDEX.md`, `docs/guides/background-sessions.md` & `CHANGELOG.md`:**
   - Update `reusable/terminal/terminal-broker/INDEX.md` (`modular-code` §6) to document `recover`, `takeover`, `promote-client`, and the `OSC 6337` `broker`/`origin`/`exit`/`writable` contract.
   - Document `asess recover` and `asess takeover` in `docs/guides/background-sessions.md` and record the `CHANGELOG.md` entry.

---

## Caveats, Pitfalls & Per-Case Escalation Branches

- **Pitfall 1 — Conversation rotation inside one `asess` broker (`/new` or `/resume` inside OMP/AGY):**
  - *Problem:* A user starts `omp-bg` (broker `a1b2c3d4e5f6`, session `S1`), then switches inside OMP to session `S2`. `external-session.json` updates to `S2`.
  - *Decision branch:* If `asess recover --session S1 --broker a1b2c3d4e5f6` runs later, `broker a1b2c3d4e5f6` is alive **but now hosts `S2`, not `S1`!** Do **not** blindly attach to `--broker` when its current `external-session.json` / `binding.sessionId` positively names a *different* session UUID (`S2 != S1`); ignore that mismatched `--broker` hint and either attach to a broker actually hosting `S1` or resume `S1` in a fresh process.
- **Pitfall 2 — Broker startup race before first `external-session.json` sync:**
  - *Problem:* Within the first 1–2 seconds of `agy-bg` startup, `external-session.json` may not exist yet, so only `brokerId` is known.
  - *Decision branch:* If `--broker <id>` is alive and has *no* conflicting `sessionId` recorded yet (`externalSessionId is None`), treat `--broker <id>` as matching and attach.
- **Pitfall 3 — Clock skew or stale `launcher.json` on Windows (`WinError 31` / `87`):**
  - *Recommendation:* Reuse `session_cli.py`'s existing `daemon_alive()` / backend liveness check rather than raw `os.kill(pid, 0)` on Windows, where lingering handles keep terminated PIDs alive in the kernel table.
- **Escalation branch:** If `fdc65d22` introduces an incompatible signature in `session_cli.py` or a new recovery flag of its own during Cycle 2, **pause before duplicating** and unify onto `fdc65d22`'s flag name (aliasing `asess recover` if needed) so there is only one recovery subcommand in `session_cli.py`.

### Explicit Anti-Patterns ("Do Not…")
- **Do NOT** import `antigravity`, `oh-my-pi`, or `skills/*` modules inside `reusable/terminal/terminal-broker/session_cli.py` — `reusable/terminal/` is a zero-project-import library boundary enforced by tests!
- **Do NOT** emit `OSC 6337` bytes to `sys.stdout` inside `antigravity/hooks.py` — hook stdout is parsed as structured JSON by `agy.exe`; always write via `terminal_osc.emit_to_tty()` (`CONOUT$` / `/dev/tty`).
- **Do NOT** pass `--session` or `--broker` through `subprocess.run(..., shell=True)`.

---

## Automated Regression Tests & Verification Cues

1. **Unit & protocol tests (`ai-agents`):**
   - `tests/test_terminal_osc.py`: test `format_bind` with/without `broker_id` and `origin`, rejecting malformed `broker_id` (`;`, whitespace, control chars) and invalid `origin`.
   - `reusable/terminal/terminal-broker/tests/` (Node/Python suite):
     - Verify `client.cjs` emits `broker=<id>;origin=bg` on attach, emits `state=exit` (never `state=detach`!) on `message.event === 'exit'`, re-emits `writable=1`/`writable=0` on `input-granted`/`input-revoked`, emits `state=detach` on `Ctrl-\ d`, and **does not** emit `state=detach` on simulated PTY `SIGHUP` / EOF close.
     - Verify `asess takeover --terminal-id <uuid>` promotes a read-only `client.cjs` to writable in-place (even when `binding` is `null`) and fences the old writer.
     - Verify `asess recover --dry-run --json` across 6 deterministic fixtures:
       1. Live matching `brokerId` -> `attach_asess`
       2. Live `brokerId` rotated to different `sessionId` -> skips mismatched broker, resumes `sessionId`
       3. Exited/pruned `brokerId` with `--origin bg` -> `resume_bg`
       4. Exited/absent broker with `--origin fg` -> `resume_fg`
       5. Exited/absent broker with `--read-only` -> `skipped_read_only_exited` (`exit_code == 0`, zero processes spawned)
       6. Two live brokers claiming same `sessionId` -> `blocked_uncertain` (`exit_code == 3`).
2. **Verification commands:**
   - Run `pytest tests/test_terminal_osc.py` and the `reusable/terminal/terminal-broker` test suite via `ai-agents` `.venv`.
   - **Failure cue:** If `test_library_isolation` or `terminal_setup` tests fail with `ModuleNotFoundError`, check that `session_cli.py` remained stdlib-only and read launcher commands strictly from `TERMINAL_BROKER_*_CMD` environment variables / shim metadata.
