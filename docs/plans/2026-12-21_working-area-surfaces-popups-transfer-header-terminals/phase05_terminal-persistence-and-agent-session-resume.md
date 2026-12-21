# Phase 05 — Working Area Terminal Persistence & `agy`/`omp` Auto-Resume (Level B)

## Goal

Preserve all opened terminals across closing and restarting VSCodium (both local Windows and Remote-SSH Linux workspaces):

1. Restore every terminal tab, `ProjectAreaEditor` multi-pane split tree, promoted standalone terminal tile, working directory (CWD), and scrollback buffer history when VSCodium restarts.
2. Persist tracked OSC 6337 `agentSessionBinding` (`agy` / `omp` session IDs) per terminal and automatically resume active sessions (`agy --resume <id>` / `omp --resume=<id>`) on startup—staggered, deduplicated per `sessionId`, and configurable via `multiplexer.terminalPersistence.resumeAgents` (`"auto" | "prompt" | "off"`, default `"auto"`).

## Codebase Anchors

- `vscode/src/vs/workbench/contrib/terminal/browser/terminalService.ts` — `_onBeforeShutdown()` (~L648-L690), `_shouldReviveProcesses()` (~L696-L709), `_onWillShutdown()` (~L722-L742), `reconnectToTerminals()` (~L290-L340).
- `vscode/src/vs/workbench/contrib/terminal/browser/terminalEditorSerializer.ts` — `TerminalInputSerializer` (`canSerialize`, `serialize`, `deserialize`, `_toJson` ~L1-L57).
- `vscode/src/vs/workbench/contrib/terminal/browser/terminalEditorService.ts` — `reviveInput()` (~L238-L245).
- `vscode/src/vs/workbench/contrib/terminal/browser/terminalInstance.ts` — `_vscodiumTerminalId`, `_agentSessionBinding`, `restoreAgentSessionBinding()`, OSC 6337 handler (~L248-L260, L508-L512, L875-L895).
- `vscode/src/vs/workbench/contrib/terminal/browser/terminalAttentionService.ts` — `persistedBindings` storage & correlation (~L245-L340).
- `vscode/src/vs/workbench/contrib/projectArea/browser/projectAreaEditorSerializer.ts` — `ProjectAreaEditorSerializer` (`terminals`, `terminalLayout`, `activeTerminal`).
- `vscode/src/vs/workbench/contrib/projectArea/browser/terminalUtilityEditor.ts` — multi-pane terminal reconciliation & creation.
- `vscode/src/vs/platform/lifecycle/electron-main/lifecycleMainService.ts` — `doUnload()` (`window.getUnloadParticipants()`, `UnloadReason.CLOSE` vs `UnloadReason.QUIT` ~L455, L685-L720).
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts` & `multiplexerWindow.ts` — host window close / quit vs single-tile close (`close` command ~L802).
- `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.contribution.ts` — configuration registry (`multiplexer.*` settings ~L80-L145).
- `vscode/src/vs/workbench/electron-browser/multiplexer/workingAreaSurfaces.ts` — promoted standalone terminal tile persistence (`content.kind === 'terminal'`).

## Ordered Implementation Steps

1. **Fix Working Area shutdown so `persistTerminalState()` runs on window close / quit / update:**
   - **Root cause:** When closing a Working Area host window on Windows/Linux, `lifecycleMainService.ts` unloads each tile with `UnloadReason.CLOSE` while `nativeHostService.getWindowCount()` returns `> 1` (host + N tiles), causing `TerminalService._shouldReviveProcesses(ShutdownReason.CLOSE)` (under default `'onExit'`) to return `false` and skip `persistTerminalState()`.
   - **Fix in main + lifecycle:**
     - Distinguish **host-window / app shutdown** (closing the Working Area host window, `workbench.action.quit`, or auto-updater Restart) from **closing a single tile** (`close` button on one tile):
       - When the **last** top-level window (a Working Area host window, counting top-level host/standalone windows—excluding child `TileWorkbenchView`s—or when `_quitRequested` is true) unloads its `TileWorkbenchView` participants, pass `UnloadReason.QUIT` (or expose a `getTopLevelWindowCount()` / `isWorkingAreaHostClosing` signal to `TerminalService._nativeDelegate`) so every tile in the closing Working Area sees `shouldReviveProcesses === true`!
       - Also ensure `TerminalService._onBeforeShutdown()` runs `persistTerminalState()` for every tile (with a sane timeout budget for Remote-SSH, e.g. `2500ms`, run in parallel across tiles during host shutdown rather than serially blocking for `N × 2000ms`!).
       - When the user clicks **`×` Close on a single tile** (while keeping the Working Area open), keep `UnloadReason.CLOSE` with normal single-window close semantics so intentionally closed tiles do not surprise-revive stale terminals later unless the user explicitly sets `terminal.integrated.persistentSessionReviveProcess: "onExitAndWindowClose"`.
   - **Verify `ProjectAreaEditorSerializer` + `TerminalInputSerializer` + promoted terminal tiles:**
     - Trace a full close → restart cycle for both a local Windows tile and a Remote-SSH Linux tile:
       - Ensure `ProjectAreaEditorInput` serializes all `terminalInputs` + `terminalLayout` before `_onWillShutdown` detaches/disposes `TerminalEditorInput`s (check `TerminalInputSerializer.canSerialize()` — if `persistentProcessId` is cleared too early during shutdown, `ProjectAreaEditorSerializer` would drop terminals!).
       - Persist fallback `cwd` in `TerminalInputSerializer._toJson()` (from `instance.getCwdForSplit()` / `initialCwd` when available instead of hardcoded `cwd: ''`) so even if a high-latency Remote-SSH `persistTerminalState()` times out on shutdown, the revived terminal still opens in the right working directory!
       - Verify promoted standalone terminal tiles (`HostedSurface` with `content.kind === 'terminal'`) serialize and revive their `TerminalEditorInput` instead of spawning an unrelated default shell in workspace root.

2. **Add `multiplexer.terminalPersistence.resumeAgents` setting & persist active agent bindings:**
   - Register application-scoped setting in `multiplexer.contribution.ts`:
     - `multiplexer.terminalPersistence.resumeAgents`: `enum: ['auto', 'prompt', 'off']`, `default: 'auto'`.
     - Description: controls whether revived terminals that had an active `agy` or `omp` agent session when VSCodium exited automatically run `agy --resume <id>` / `omp --resume=<id>`, show a one-click Resume banner/button, or leave the revived shell at its prompt.
   - Persist per-terminal resume metadata alongside `TerminalInputSerializer` / `TerminalAttentionService` workspace storage (keyed by `vscodiumTerminalId` + `persistentProcessId`):
     - Record `{ agent: 'agy' | 'omp', sessionId: string, writable: boolean, savedAt: number }` ONLY when the terminal actually had a live `agentSessionBinding` at shutdown (if the user already exited `agy`/`omp` back to bash before closing VSCodium, `_agentSessionBinding` was cleared by OSC 6337 and nothing is stored).
     - Preserve `vscodiumTerminalId` across `TerminalInputSerializer.serialize()` -> `TerminalEditorService.reviveInput()` so the revived terminal retains its stable identity for Hub Notifier correlation too.

3. **Implement staggered, deduplicated Level B agent resume on startup:**
   - Create a focused helper (e.g., `vscode/src/vs/workbench/contrib/terminal/browser/terminalAgentResume.ts` or in `multiplexer/`):
     - Validate `sessionId` strictly (`^[a-zA-Z0-9_-]{8,128}$` / UUID parser from `terminalAttention.ts`) before ever constructing a shell command—preventing shell-injection from malformed OSC data!
     - Build exact safe command:
       - `agy`: `agy --resume <sessionId>`
       - `omp`: `omp --resume=<sessionId>`
     - **Deduplication:** Coordinate via main process (or shared `MultiplexerMainService` startup set) so a given `sessionId` is resumed **at most once** per VSCodium launch, even if duplicated across storage/tiles. Only resume bindings with `writable: true`.
     - **`"auto"` mode:** Wait for `instance.processReady` (and shell integration / short settle delay ~400ms, staggered across multiple reviving agent terminals by e.g. `600ms` per terminal so CPU/API doesn't spike when 5+ tiles boot simultaneously), verify the user hasn't already typed input into that terminal (`!userTyped`), then call `instance.sendText(cmd, true)`.
     - **`"prompt"` mode:** Show a compact inline dismissible banner / button in the `TerminalUtilityEditor` pane header (`Resume agy <shortId>` / `Resume omp <shortId>`) that sends the command on click, and clears automatically if the user types or closes the banner.
     - **`"off"` mode:** Revive the shell/CWD/scrollback only, no agent resume command or prompt.
     - Clear the consumed one-shot resume record as soon as it executes (or is dismissed / user types), so an unplanned crash or later reload doesn't replay stale commands.

## Caveats & Edge Cases

- **Shell quoting across PowerShell, Git Bash, and Linux `zsh`/`bash`:** Both `agy --resume <uuid>` and `omp --resume=<uuid>` contain only `[a-zA-Z0-9_-]` once strictly validated, so they work identically without shell-specific quoting hazards across PowerShell, `bash`, `zsh`, and `cmd.exe`.
- **Timing of `ProjectAreaEditor` serialization vs. `_onWillShutdown`:** Verify VS Code's shutdown order: `EditorPart.saveState()` runs before/during `onWillShutdown`, while `TerminalService._onWillShutdown` disposes terminal instances. If `TerminalEditorService.detachInstance()` runs before `ProjectAreaEditorSerializer.serialize()`, `canSerialize()` would return `false` and lose the terminal list. Guard ordering explicitly and write a regression test for the exact shutdown sequence.
- **High-latency Remote-SSH shutdown:** `persistTerminalState()` has a 2000–2500ms timeout. Keeping a fallback `cwd` serialized in `TerminalInputSerializer._toJson()` guarantees tabs + split layout + CWDs still revive cleanly even if the remote scrollback snapshot timed out.
- **User already typed before staggered auto-resume fires:** Track `onData` / key input on the revived terminal; if the user types anything before the stagger timer fires, cancel auto-resume for that terminal so we never inject `agy --resume ...` into the middle of another command!
- **`agy` "Conversation already open" scenario:** If the user separately opened the same conversation in an external terminal before restarting VSCodium, `agy --resume <id>` safely opens at prompt with its warning without sending any LLM turn (unlike `omp --restore`, which we explicitly avoid in auto mode).

## Potential Gaps & Pitfalls (with Recommendations)

- **Pitfall 1 — Counting child `TileWorkbenchView`s inside `nativeHostService.getWindowCount()` breaks stock VS Code assumptions elsewhere:**
  - *Recommendation:* Do not blindly change global `getWindowCount()` if other services expect total `ICodeWindow` count; instead either check how `windowsMainService.getWindowCount()` already counts multiplexer tiles or add a dedicated `UnloadReason.QUIT` / `shouldReviveOnHostClose` flag on the Working Area host-close unload path so the change is surgical and well-scoped.
- **Pitfall 2 — Revived terminal spawns before shell prompt is ready and swallows the `sendText` command:**
  - *Recommendation:* Wait for `instance.processReady` AND (when shell integration is active) wait briefly for `onDidChangeCapability(CommandDetection)` / first prompt (bounded by a ~1200ms fallback timer) before sending `agy --resume` / `omp --resume`, so PowerShell/zsh startup scripts don't eat early stdin bytes.
- **Pitfall 3 — Duplicate agent resume when `VSCODIUM_TERMINAL_ID` changes on revive:**
  - *Recommendation:* Serialize `vscodiumTerminalId` in `TerminalInputSerializer._toJson()` and pass it through `reviveInput()` -> `createInstance({ env: { VSCODIUM_TERMINAL_ID } })` so revived terminals keep their exact ID and never orphan old `TerminalAttentionService` persisted bindings.

## Planned Regression Tests & Verification

- **Unit tests:**
  - `terminalService.test.ts` (or new multiplexer terminal persistence test): closing a Working Area host window with 3 tiles triggers `persistTerminalState()` (`_shouldReviveProcesses === true`), whereas closing a single tile while the Working Area stays open does not force-revive under `'onExit'`.
  - `terminalEditorSerializer.test.ts` & `projectAreaEditorSerializer.test.ts`: round-trip serialization preserves `cwd` fallback, `vscodiumTerminalId`, `agentSessionBinding`, and multi-pane `terminalLayout` split tree.
  - `terminalAgentResume.test.ts`:
    - Strict `sessionId` validation rejects shell metacharacters (`;`, `&&`, `$()`, spaces, newlines).
    - Builds exact `agy --resume <id>` and `omp --resume=<id>` commands.
    - Deduplicates identical `sessionId` across multiple terminals.
    - Cancels auto-resume if user types before stagger timer fires.
    - Respects `"auto"`, `"prompt"`, and `"off"` settings and skips non-writable or already-exited bindings.
- **Proportionate smoke check:** Open a Working Area with local Windows + Remote-SSH `homeserver` tiles, multiple split terminal panes in non-root CWDs, and an active `agy`/`omp` session; close VSCodium completely, relaunch, and verify all tabs, split panes, CWDs, scrollback history, and staggered agent session resume restore cleanly.
