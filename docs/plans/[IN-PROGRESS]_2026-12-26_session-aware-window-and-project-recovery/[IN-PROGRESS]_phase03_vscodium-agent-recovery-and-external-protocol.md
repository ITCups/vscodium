# Phase 03 — VSCodium Liveness-First Agent Recovery, Detached Auto-Attach & Bridge v2

- **Target Repository:** `vscodium` (this checkout; `phub path vscodium`)
- **Detail:** exhaustive
- **Prerequisites:** Phase 01 (`OSC 6337` `broker`/`origin` grammar + `asess recover` contract) and Phase 02 (`ClosedProjectState` v2 + `ProjectSnapshotsStore` + `ClosedTilesStore`).

---

## Goal and Scope

Wire VSCodium's terminal persistence, closed-window/tile/project snapshot restoration, Project Open flow, and external launch / `HubNotifierBridgeClient` channels to Phase 01's `asess recover` contract:

1. **Liveness-first `omp` / `agy` / `asess` recovery on all restore paths:**
   - Parse `broker` and `origin` from `OSC 6337` (`parseAgentOscPayload`) and persist `activeAtClose` provenance.
   - Run `asess recover --agent <agy|omp> --session <uuid> [--broker <brokerId>] [--origin <bg|fg>]` across **both** hot-exit terminal revives (`TerminalAgentResumeCoordinator`) and closed-window / closed-tile / per-project snapshot restores (`ClosedProjectRestore`).
   - Enforce the **Active-at-Close Rule**: terminals where the user explicitly exited (`/exit` -> `state=exit`, `⏹ Ended`) or detached (`Ctrl-\ d` -> `state=detach`) before closing the window/tile revive as **plain shells** (retaining scrollback and the `⏹ Ended` badge/manual resume hint), never auto-spawning unwanted agent processes.
2. **Auto-reattach live detached `asess` sessions on Project Open:**
   - When opening or restoring a project tile (with `autoAttachDetached` enabled — default on project opens), query `asess list --plain --json --exact-cwd --cwd <workspacePath>` on the target machine (local Windows or Remote-SSH Linux — note `--exact-cwd` from `fdc65d22` Cycle 2 so sibling `.worktrees/<topic>` sessions are not mixed into the primary checkout!) and auto-open Project Terminal tabs running `asess attach <brokerId>` for any running session with `attachedViews === 0` in that exact checkout not already bound to an open tab.
3. **`WorkingAreaLaunchRequest` v2 & `HubNotifierBridgeClient` (`EditorBridge` v2):**
   - Extend `WorkingAreaLaunchRequest` and `WORKING_AREA_CAPABILITIES` (`version: 2`, `sessionRecovery: 1`) with exact session recovery, `autoAttachDetached`, and closed-window/tile reopen fields.
   - Extend `HubNotifierBridgeClient` (`hubNotifierBridgeClient.ts`) to handle authenticated loopback RPCs (`open_or_recover_session`, `open_project`, `list_closed_history`, `reopen_closed_entry`) routing directly into the Working Area tile + nested **Project Terminal** with **zero modal URL-trust warning dialogs**.
4. **Windows Desktop & Linux Remote-SSH Server Packaging Parity:**
   - Rebuild Windows desktop (`VSCode-win32-x64`) and matching Linux Remote-SSH server (`server_linux_x64`), verify `product.json` `commit` SHA parity, and publish to Project Hub (`scripts/publish_hub_release.py`).

---

## Codebase Anchors (`phub path vscodium`)

- `vscode/src/vs/platform/multiplexer/common/terminalAttention.ts`:
  - `OscAgentBinding`, `parseAgentOscPayload(raw)` (lines ~5615–5660 of `90-project-multiplexer.patch`), `TerminalBindingReport`.
- `vscode/src/vs/workbench/contrib/terminal/browser/terminalAttentionService.ts`:
  - `PersistedBinding` (`BINDINGS_STORAGE_KEY = 'vscodium.terminalAttention.bindings.v1'`), `ITerminalAttentionService`, `trackInstance`, `focusTarget(sessionId, terminalId)`.
- `vscode/src/vs/workbench/contrib/terminal/browser/terminalAgentResume.ts`:
  - `PersistedAgentSessionBinding`, `buildAgentResumeCommand(...)`, `TerminalAgentResumeCoordinator.scheduleResume(...)`.
- `vscode/src/vs/workbench/electron-browser/multiplexer/closedProjectCapture.ts` & `closedProjectRestore.ts`:
  - Capture `agentBinding` on `ClosedShell`; invoke `TerminalAgentResumeCoordinator.scheduleResume(...)` after `getShell(...)` creates a replacement shell (skipping when `shell.reconnect` reattached to a still-running orphan PTY!).
- `vscode/src/vs/platform/multiplexer/common/workingAreaLaunch.ts`:
  - `WorkingAreaLaunchRequest`, `WORKING_AREA_CAPABILITIES`, `parseWorkingAreaLaunch`, `parseWorkingAreaLaunchUri`.
- `vscode/src/vs/platform/multiplexer/electron-main/hubNotifierBridgeClient.ts` & `multiplexerMainService.ts`:
  - `HubNotifierBridgeClient.handleMessage(...)`, `MultiplexerMainService.launch(...)`, `CodeApplication` URL handler (`src/vs/code/electron-main/app.ts`).
- `scripts/publish_hub_release.py` & `dev/custom-server-support/`:
  - Release packaging and `git_commit` parity checks (`AGENTS.md`).

---

## Explicit Contracts & Wire Payloads

### 1. Updated `parseAgentOscPayload` & Command Builder
```ts
export type OscAgentBinding =
	| {
		readonly kind: 'attach';
		readonly sessionId: string;
		readonly agent: 'agy' | 'omp';
		readonly writable: boolean;
		readonly brokerId?: string;   // optional; validated /^[a-zA-Z0-9_-]{6,64}$/
		readonly origin?: 'bg' | 'fg';
	}
	| { readonly kind: 'exit'; readonly sessionId: string; readonly agent: 'agy' | 'omp' }
	| { readonly kind: 'detach' };
```

Command construction in `buildAgentResumeCommand(binding: PersistedAgentSessionBinding)`:
- Validate `binding.sessionId` (`UUID_RE`), `binding.agent` (`'agy' | 'omp'`), optional `binding.brokerId` (`/^[a-zA-Z0-9_-]{6,64}$/`), optional `binding.origin` (`'bg' | 'fg'`), optional `binding.writable` (`boolean`), optional `binding.takeover` (`boolean`).
- If `binding.activeAtClose === false || binding.exited === true`: return `undefined` (do **not** auto-run!).
- Build primary command:
  - `asess recover --agent ${agent} --session ${sessionId}${brokerId ? ` --broker ${brokerId}` : ''}${origin ? ` --origin ${origin}` : ''}${takeover ? ' --takeover' : binding.writable === false ? ' --read-only' : ''}`
  - Note: When `binding.writable === false` (the tab was a secondary read-only view before close), passing `--read-only` ensures `asess recover` reattaches read-only if the broker is still running and exits cleanly without spawning a competing writer if the session exited (`Phase 01` contract).
  - Because `sessionId`, `agent`, `brokerId`, and `origin` are strictly `[a-zA-Z0-9_-]+` tokens with zero spaces or shell metacharacters, the command string is 100% immune to shell-quoting divergence across PowerShell 5.1, `pwsh`, `cmd.exe`, `bash`, and `zsh`!

### 2. `WorkingAreaLaunchRequest` v2 (`workingAreaLaunch.ts`)
Accept both `version: 1` and `version: 2`:

```ts
export interface WorkingAreaSessionIntent {
	readonly sessionId: string;              // canonical UUID
	readonly agent?: 'omp' | 'agy';
	readonly brokerId?: string;
	readonly origin?: 'bg' | 'fg';
	readonly mode: 'recover' | 'attach' | 'resume';
	readonly takeover?: boolean;
	readonly location?: 'project' | 'default'; // default: 'project'
}

export interface WorkingAreaLaunchRequest {
	readonly version: 1 | 2;
	readonly requestId: string;
	readonly targets: readonly WorkingAreaLaunchTarget[];
	readonly destination: 'workingArea' | 'newWindow' | 'newInstance';
	readonly focus: 'activate' | 'preserve';
	readonly agent?: { readonly provider: 'omp' | 'agy'; readonly location: 'default' | 'project' };
	readonly session?: WorkingAreaSessionIntent;       // v2: mutually exclusive with `agent`
	readonly autoAttachDetached?: boolean;             // v2: auto-attach `attachedViews === 0` live asess sessions in target cwd
	readonly reopenClosedEntryId?: string;             // v2: reopen closed window or closed tile by UUID
}
```

### 3. `HubNotifierBridgeClient` (`EditorBridge` v2 Messages)
Extend incoming messages from Hub Notifier (`127.0.0.1` Bearer-authenticated loopback WebSocket) and outgoing acks:

```json
// Hub Notifier -> VSCodium: recover or focus an exact session (no OS URL modal!)
{
  "t": "open_or_recover_session",
  "request_id": "<uuid>",
  "workspace_uri": "file:///... or vscode-remote://ssh-remote+itcupsserver/...",
  "session_id": "<uuid>",
  "agent": "agy",
  "broker_id": "a1b2c3d4e5f6",
  "origin": "bg",
  "mode": "recover",
  "takeover": false,
  "destination": "workingArea",
  "location": "project",
  "focus": "activate"
}

// VSCodium -> Hub Notifier reply:
{
  "t": "recover_ack",
  "request_id": "<uuid>",
  "ok": true,
  "outcome": "focused_existing" | "launched_recovery" | "failed",
  "tile_id": "<tile-id>",
  "reason": ""
}
```
Also support `{ "t": "open_project", "request_id": "<uuid>", "launch": <WorkingAreaLaunchRequest v2> }`, `{ "t": "list_closed_history", "request_id": "<uuid>" }`, and `{ "t": "reopen_closed_entry", "request_id": "<uuid>", "entry_id": "<uuid>", "kind": "window" | "tile" }`.

---

## Ordered Implementation Steps

1. **Extend `OSC 6337` Parser & Binding Persistence:**
   - In `terminalAttention.ts`, parse optional `broker` and `origin` fields in `parseAgentOscPayload` (ignoring unknown future keys gracefully so `OSC 6337` remains extensible!).
   - In `terminalAttentionService.ts` and `terminalInstance.ts`:
     - When `kind === 'attach'`: set `agentSessionBinding = { sessionId, agent, writable, brokerId, origin, exited: false, activeAtClose: true }`.
     - When `kind === 'exit'`: set `agentSessionBinding = { ...prev, sessionId, agent, exited: true, activeAtClose: false }` (retains sticky `⏹ Ended` badge, blocks auto-resume!).
     - When `kind === 'detach'`: clear `agentSessionBinding = undefined` (tab returned intentionally to plain shell via `Ctrl-\ d`).
     - When terminal/window disposes **without** receiving `exit` or `detach`: persisted binding keeps `activeAtClose: true`!
2. **Unify `TerminalAgentResumeCoordinator`, `ClosedProjectRestore`, and 1-Click Read-Only Takeover (`F-02`, `F-03`):**
   - Update `TerminalAgentResumeCoordinator.scheduleResume` in `terminalAgentResume.ts` (`line ~81`):
     - **Remove** the legacy `!binding.writable` early-return guard (`if (mode === 'off' || !binding || !binding.writable) return false`) and replace it with `if (mode === 'off' || !binding || binding.activeAtClose === false || binding.exited === true) return false;`! When `binding.writable === false`, `buildAgentResumeCommand` appends `--read-only` so closed read-only tabs reattach read-only if live and skip cold-starting if exited.
     - **Replace** the permanent `private readonly resumedSessionIds = new Set<string>()` (`line ~66`) with a `15_000 ms` TTL `Map<string, number>` (`dedupeKey -> expiresAtMs`, keyed by `${binding.sessionId.toLowerCase()}:${binding.writable === false ? 'ro' : 'rw'}`), pruning expired entries on each `scheduleResume` call so a session closed and reopened again later in the same workbench lifetime is never blocked by a stale dedupe entry!
   - Expose **1-click `Take over input` UI in VSCodium** (`terminalAttentionService.ts` + `terminalUtilityEditor.ts` + Command Palette `workbench.action.terminal.takeoverAgentInput`):
     - Whenever an active terminal's `agentSessionBinding` has `writable === false && !exited`, render a compact **`Read-only · Take over input`** pill/action button in the Project Area Terminal pane header (and standalone terminal tab context action / status bar item).
     - Clicking **`Take over input`** executes background headless `asess takeover <brokerId-or-sessionId> --terminal-id <vscodiumTerminalId>` on the terminal's local or Remote-SSH backend (`ITerminalService` / remote exec channel, falling back to `omp-atlas-attach --session <sessionId> --generation <gen> --takeover-view <reqId>` if hosted by legacy OMP native host). `client.cjs` receives `input-granted`, enables stdin in-place, and emits `OSC 6337;...;writable=1`, clearing the read-only banner immediately!
   - In `ClosedProjectRestore.restore(...)` (`closedProjectRestore.ts`):
     - When `shell.reconnect` succeeds (`attachPersistentProcess`), call `instance.restoreAgentSessionBinding(shell.agentBinding)` without injecting `asess recover`.
     - When `shell.reconnect` is unavailable and a new shell is spawned: replay sanitized `shell.scrollback` (Phase 02), restore `⏹ Ended` exited badge if `shell.agentBinding?.exited`, or call `this.agentResumeCoordinator.scheduleResume(instance, shell.agentBinding, mode, { notificationService: this.notifications })` if `shell.agentBinding?.activeAtClose === true`!
3. **Implement Auto-Reattach of Live Detached `asess` Sessions on Project Open:**
   - Add a renderer/extension-host or terminal-backend helper (`discoverDetachedAsessSessions(cwd, remoteAuthority)`) using VS Code's remote-aware process exec (`ITerminalProfileResolverService` / `IRemoteAgentService` exec or extension command, hidden `CREATE_NO_WINDOW` on Windows) running `asess list --plain --json --exact-cwd --cwd <cwd>` (falling back without `--exact-cwd` + strict client-side normalized `row.cwd === cwd` filter if an older `asess` CLI predates `--exact-cwd`) with a bounded `4s` timeout.
   - Filter rows where `(row.processStatus === 'running' || row.status === 'running') && (row.attachedViews === 0 || row.attachedClients === 0)`:
     - Verify exact normalized `cwd` equality (never attach a `.worktrees/<topic>` session into the `main` checkout's tile!).
     - Skip any `sessionId` or `brokerId` already bound or scheduled for `scheduleResume` in any open terminal of this VSCodium instance.
     - For each remaining detached session, create a tab in `ProjectAreaEditor`'s **Terminal** utility (`runTerminalAction('tab', root)`) and run `asess attach <brokerId>`.
     - If `asess` is not installed or times out, fail silently (log debug only; never block opening the project!).
4. **Implement `WorkingAreaLaunch` v2 & `HubNotifierBridgeClient` v2 Handlers:**
   - In `MultiplexerMainService.launch(...)`:
     - Handle `request.session`: first check `this.hubBridge.findBestWindowForSession(request.session.sessionId)` (and renderer terminal bindings). If an open terminal already owns `sessionId` (and `!request.session.takeover`), focus that exact window/tile/pane/tab immediately! If `request.session.takeover` is true on an already-open read-only tab, focus that tab and invoke `workbench.action.terminal.takeoverAgentInput` (`asess takeover --terminal-id <vscodiumTerminalId>`) in-place; otherwise open/focus the target project tile, ensure its Project Area **Terminal** utility is mounted, open a new tab (or reuse an initial idle blank tab if the tile just cold-opened with 0 history!), and execute `asess recover ...`.
   - Wire `HubNotifierBridgeClient` (`open_or_recover_session`, `open_project`, `list_closed_history`, `reopen_closed_entry`) directly to `MultiplexerMainService` (bypassing `CodeApplication`'s unauthenticated-URL `showMessageBox` dialog, while **keeping** `showMessageBox` in `CodeApplication.handleURL` when an unauthenticated OS `vscodium-insiders://` URL contains `launch.agent` or `launch.session`!).
   - Also expose internal workbench commands (`workbench.action.workingArea.getClosedHistory`, `workbench.action.workingArea.reopenClosedEntry`, `workbench.action.workingArea.launchSession`) so the built-in `itcups.project-hub` extension (Phase 05) can invoke them directly in-process without external URI roundtrips!
5. **Update `docs/usage.md`, Rebuild & Publish Parity Release:**
   - Update `docs/usage.md` to document `asess recover` liveness-first resumption, `Reopen Closed Tile`, per-project persistence, and `EditorBridge` v2 recovery.
   - Run `python -m unittest discover -s scripts -v`.
   - After compiling `VSCode-win32-x64` (and Linux `server_linux_x64` when remote channels changed), publish via `python scripts/publish_hub_release.py --package-win32-zip --auto-bump-patch` per `AGENTS.md`.

---

## Caveats, Pitfalls & Per-Case Escalation Branches

- **Pitfall 1 — Double-tab creation when opening a project with `session` intent + `ProjectSnapshot`:**
  - *Problem:* User clicks a notification for session `S1` while project `P` is closed. `P`'s saved `ProjectSnapshot` *already* had a tab bound to `S1`! If `ProjectSnapshot` restores `S1` AND `launch.session` also opens a new tab for `S1`, two tabs try to attach `S1`!
  - *Decision branch:* Restore `P`'s `ProjectSnapshot` **first**, then check if any restored tab in `P` already has `agentBinding.sessionId === S1`. If yes, focus that restored tab (whose `scheduleResume` is already recovering `S1`!) instead of spawning an extra tab!
- **Pitfall 2 — Staggering multiple `asess recover` tabs across a 6-tile Working Area:**
  - *Recommendation:* Keep `TerminalAgentResumeCoordinator`'s staggered delay (`450ms + slot * 600ms`), **but** prioritize the **currently focused/active tile's active terminal** at `slot = 0` (`450ms`) so the terminal the user is looking at attaches immediately while background tiles stagger quietly behind it.
- **Pitfall 3 — Unauthenticated `vscodium-insiders://` URL security boundary:**
  - *Guardrail:* Never remove the native confirmation dialog in `CodeApplication.handleURL` (`src/vs/code/electron-main/app.ts`) for OS protocol URLs carrying `agent` or `session` payloads — any web page in a browser can navigate to `vscodium-insiders://...`. Only requests arriving over `HubNotifierBridgeClient` (256-bit loopback token in user-private `editor-bridge.json`) or in-process extension commands from trusted `itcups.project-hub` bypass the external-URL modal.
- **Escalation branch:** If rebuilding `server_linux_x64` for `itcupsserver` reveals a Linux-side build dependency change or commit mismatch on `itcupsserver`, **do not** publish or install a mismatched server archive (`AGENTS.md` Client/Server Commit Parity rule); pause remote server sync and report the exact `commit` SHA mismatch.

### Explicit Anti-Patterns ("Do Not…")
- **Do NOT** inject `sendText("asess recover ...")` into a terminal where `instance.hasChildProcesses === true` or where `userTyped === true` before the stagger timer fires.
- **Do NOT** recommend `_review/swap-multiplexer-install.ps1` as the default rollout path (`AGENTS.md`: always publish to Project Hub via `scripts/publish_hub_release.py`).

---

## Automated Regression Tests & Verification Cues

1. **Unit & integration tests (`vscodium/vscode`):**
   - `src/vs/platform/multiplexer/test/common/terminalAttention.test.ts`:
     - `parseAgentOscPayload` parses `broker` + `origin`, ignores unknown keys, rejects control characters or invalid `origin`, and distinguishes `exit` vs `detach`.
   - `src/vs/workbench/contrib/terminal/test/browser/terminalAgentResume.test.ts` (new/extended):
     - `buildAgentResumeCommand` emits `asess recover ...` with `--broker` and `--origin` (and `--read-only` when `writable === false`); returns `undefined` when `activeAtClose === false` or `exited === true`; `scheduleResume` allows `writable: false, activeAtClose: true` bindings, deduplicates concurrent `scheduleResume` calls within the `15s` TTL window, allows re-scheduling after TTL expiry, and prioritizes focused terminal at slot 0; `workbench.action.terminal.takeoverAgentInput` invokes `asess takeover --terminal-id <uuid>` on read-only tabs.
   - `src/vs/platform/multiplexer/test/common/workingAreaLaunch.test.ts`:
     - Validates `WorkingAreaLaunchRequest` v1 & v2 (`session`, `autoAttachDetached`, `reopenClosedEntryId`), rejecting `agent` + `session` set simultaneously or non-UUID `sessionId`.
   - `src/vs/platform/multiplexer/test/electron-main/hubNotifierBridgeClient.test.ts`:
     - `open_or_recover_session` and `open_project` dispatch & `recover_ack` roundtrip.
2. **Verification commands:**
   - Run `./vscode/scripts/test.bat --grep "TerminalAttention|TerminalAgentResume|WorkingAreaLaunch|HubNotifierBridge"` and `python -m unittest discover -s scripts -v`.
   - **Failure cue:** If `ClosedProjectRestore` opens a project and `asess recover` never fires, verify `ClosedShell.agentBinding.activeAtClose` was set `true` during `captureClosedProject` when `TerminalAttentionService.getEffectiveBinding(instance)` had `!binding.exited`.
