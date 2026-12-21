# Phase 03 — AI-Agents `agy` & `omp` OSC 6337 Emitter & `VSCODIUM_TERMINAL_ID` Fallback

## Goal & Scope

Instrument **`agy`** (Antigravity CLI, including `terminal-broker`) and **`omp`** (Oh My Pi, including `persistent_host` / `omp-atlas-attach`) in `ai-agents` so every interactive terminal session announces its exact `session_id`, provider (`agy` | `omp`), and `writable` flag directly to VSCodium's PTY via private **`OSC 6337`** on start, attach/reattach, and detach/exit — plus forwards `VSCODIUM_TERMINAL_ID` to `agent-tracker` as a secondary fallback when present.

## Target Repo & Codebase Anchors

- **Project:** `ai-agents` (`phub path ai-agents`)
- **Files touched:**
  - `shared_runtime/terminal_osc.py` *(new tiny helper, stdlib only)* — formats and validates `OSC 6337` bind/unbind sequences (`\x1b]6337;session=<uuid>;agent=<agy|omp>;state=attach;writable=<0|1>\x07` and `\x1b]6337;session=;state=detach\x07`), writes safely to TTY only when interactive (`stdout.isatty()` or controlling `/dev/tty` / `CONOUT$`) and never in non-interactive/piped CLI runs
  - `reusable/terminal/terminal-broker/client.cjs` — emit `OSC 6337` bind immediately after `attach()` resolves (carrying `access.binding.sessionId`, provider, and current `writable` boolean; re-emit if `writable` changes on takeover!), and append `OSC 6337` detach to `RESET_ON_DETACH` on detach/exit
  - `antigravity/hooks.py` & `antigravity/cli_launch.py` — emit `OSC 6337` bind on `SessionStart` (and re-emit on `PreInvocation` when unwrapped/direct without `terminal-broker`, plus include `os.environ.get('VSCODIUM_TERMINAL_ID')` in tracker session payloads when valid UUID)
  - `oh-my-pi/launch.py`, `oh-my-pi/persistent_host.py`, and OMP tracker extension / `omp-atlas-attach` client — emit `OSC 6337` bind on session start and attach/takeover (with `writable=0|1`), emit `OSC 6337` detach on exit/detach, and forward `VSCODIUM_TERMINAL_ID` on tracker heartbeats
  - Unit tests under `tests/` (Python `pytest`/`unittest` + Node test for `terminal-broker/client.cjs`)
  - `CHANGELOG.md` / `README.md` if applicable per `ai-agents` conventions

## Ordered Implementation Steps

1. **Create shared OSC formatter & guard (`shared_runtime/terminal_osc.py`):**
   - Strictly validate `session_id` (UUID regex) and `agent` (`agy` | `omp`).
   - Emit ONLY when attached to a TTY (never pollute piped JSON/stdout in headless scripts, `agy -p`, or CI).
   - Provide an opt-out env guard (`VSCODIUM_AGENT_OSC=0`) in case a user runs inside an unusual multiplexer that mishandles unknown OSC codes.
2. **Instrument `terminal-broker/client.cjs` (covers wrapped interactive `agy` + reattach):**
   - Right after `attach()` receives the session binding (`sessionId`, `writable`), write `OSC 6337;session=<uuid>;agent=agy;state=attach;writable=<0|1>\x07` to `process.stdout`.
   - When a lease/takeover event flips `writable` (`false -> true` or `true -> false`), emit an updated `OSC 6337` sequence so VSCodium updates its writable preference immediately.
   - Append `\x1b]6337;session=;state=detach\x07` into `RESET_ON_DETACH` so detaching (`ctrl-\, d`) or exiting cleanly unbinds the terminal immediately.
3. **Instrument direct (unwrapped) `agy` (`antigravity/hooks.py`):**
   - When `agy` runs directly without `terminal-broker` (`AGY_NO_BROKER=1` or foreground fallback), emit `OSC 6337` from `SessionStart` (writing to `/dev/tty` on POSIX or `CONOUT$` on Windows if stdout is captured by hook runner; never writing OSC to hook JSON stdout!).
   - Include `terminal_id: os.environ.get('VSCODIUM_TERMINAL_ID')` (validated UUID) in `SessionStart` / activity payload to `agent-tracker` as fallback metadata.
4. **Instrument `omp` (`oh-my-pi` launcher, tracker extension, and `omp-atlas-attach`):**
   - In `omp` interactive session startup / tracker hook, emit `OSC 6337;session=<uuid>;agent=omp;state=attach;writable=1\x07` and clear with `state=detach` on `SessionEnd` / process exit.
   - In `omp-atlas-attach` (both Windows and Linux clients), emit `OSC 6337` on attach (with actual `writable` state), on takeover flip, and on detach/exit.
   - Forward `VSCODIUM_TERMINAL_ID` in OMP tracker session reports when present.

## Caveats & Edge Cases

- **CRITICAL — Hook stdout is structured JSON, NOT the terminal!** In `antigravity/hooks.py`, `stdout` is parsed by the Antigravity harness as hook JSON output. **Never** write raw OSC escape sequences to `sys.stdout` inside a hook script! Write directly to the controlling terminal (`open('/dev/tty', 'w')` on POSIX; `CONOUT$` via `CreateFileW` / `open('CONOUT$', 'w')` on Windows, silently no-op if unavailable), OR let the foreground CLI wrapper (`cli_launch.py` / `terminal-broker/client.cjs`) write to its TTY stdout.
- **Tmux / nested multiplexer passthrough:** If `omp` runs inside `tmux` (legacy persistent host), raw OSC sequences are swallowed unless wrapped in DCS passthrough (`\x1bPtmux;\x1b...\x1b\\`) — emitting from the *outer* attach client (`omp-atlas-attach` / `client.cjs`) completely bypasses tmux and writes straight to VSCodium's PTY!
- **Windows ConPTY OSC pass-through:** Windows ConPTY passes standard `BEL`-terminated (`\x07`) and `ST`-terminated (`\x1b\\`) OSC sequences through to xterm.js cleanly; test both on Windows ConPTY and Linux SSH PTY in Phase 5.
- **Sequential sessions in one terminal:** Emitting `state=detach` on exit and a fresh `state=attach` on the next `agy`/`omp` start ensures the same terminal tab seamlessly rebinds from Session A to Session B with zero stale alerts.

## Potential Gaps & Pitfalls

- **Pitfall: `agy` conversation UUID is created *after* `cli_launch.py` starts `terminal-broker`.**
  - *Recommendation:* Verify whether `terminal-broker`'s `access.binding.sessionId` matches the native Antigravity conversation UUID (`hooks.py` `session_id(data)`). If `terminal-broker` uses a separate broker ID until `SessionStart` fires, have `hooks.py` (via `CONOUT$`/`/dev/tty`) emit the authoritative native conversation UUID on `SessionStart` AND mirror it into the broker metadata so reattach also emits the exact native UUID!
- **Pitfall: `CONOUT$` fails inside Windows AppContainer / sandboxed hook subprocess.**
  - *Recommendation:* Wrap `CONOUT$` / `/dev/tty` writes in a strict best-effort `try/except OSError: pass` AND ensure `VSCODIUM_TERMINAL_ID` env fallback is always included in the tracker payload so sandboxed hooks still correlate cleanly.

## Automated Regression Tests

- Python unit tests for `shared_runtime/terminal_osc.py`:
  - Formats valid bind/unbind OSC strings; rejects non-UUID session IDs, unknown agent names, or control-character injection.
  - Suppresses emission when `VSCODIUM_AGENT_OSC=0` or non-TTY stdout.
- Node unit test for `reusable/terminal/terminal-broker/client.cjs`:
  - Verifies `OSC 6337` bind emitted on attach with `writable=1`/`0`, updated on takeover, and `state=detach` emitted inside `RESET_ON_DETACH` on clean detach.
- Hook payload test for `antigravity/hooks.py` and `oh-my-pi`:
  - Verifies valid `VSCODIUM_TERMINAL_ID` is forwarded when set, invalid values are dropped, and hook `stdout` JSON remains 100% clean (zero stray ESC bytes in JSON output).

## Verification Checks

- Run targeted `ai-agents` Python test suite (`pytest`) and `terminal-broker` Node tests.
- Manual quick check in a local VSCodium terminal verifying `agy` and `omp` hook JSON stays valid and OSC bytes reach the TTY cleanly.
