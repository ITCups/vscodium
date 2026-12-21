# Phase 04 — VSCodium Bridge Client, OSC Parser, Focus Routing & Attention UI

## Goal & Scope

Implement the complete VSCodium-side integration across Electron main process, terminal runtime, Working Area Project Multiplexer, Project Area nested terminals, promoted terminal tiles, and ordinary standalone windows — matching the user-approved visual designs (`semantic-pills-glow` + `header-wash-edge-glow`).

## Target Repo & Codebase Anchors

- **Project:** `vscodium` (this checkout; `vscode/` tree + `patches/90-project-multiplexer.patch` refresh if patches are maintained on release)
- **Electron Main Process (single shared Hub Notifier bridge client):**
  - `vscode/src/vs/platform/multiplexer/common/terminalAttention.ts` *(new)* — shared types (`TerminalAttentionState`, `TerminalSessionBinding`, `TileAttentionSummary`, `SessionAttentionSnapshot`), priority resolver (`input > fail > done > stall > work > idle`), and strict OSC 6337 payload parser/validator
  - `vscode/src/vs/platform/multiplexer/electron-main/hubNotifierBridgeClient.ts` *(new)* — watches/reads `%LOCALAPPDATA%\hub_notifier\editor-bridge.json` (Windows) / `$XDG_RUNTIME_DIR/hub-notifier/editor-bridge.json` (Linux), maintains 1 authenticated loopback WebSocket (`ws://127.0.0.1:<port>/v1/editor`) with exponential backoff + file-change immediate reconnect, tracks all renderer `TerminalSessionBinding` reports across Working Area tiles and standalone windows, broadcasts `attention_snapshot` over IPC to all windows/tiles, routes `focus_session` to the exact target window/tile/terminal and returns `focus_ack`, and forwards `terminal_attended` upstream to Hub Notifier
  - `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts` — instantiate `HubNotifierBridgeClient`, integrate tile-level attention roll-up into `MultiplexerSnapshot`, and implement `focusSession(sessionId)` activating the host window (`win.show()`, `win.focus()`), activating the target Working Area tile (or promoted surface tile), and forwarding terminal-tab focus IPC to that tile's renderer
- **Terminal Runtime (OSC 6337 + `VSCODIUM_TERMINAL_ID` + Smart Split Dwell/Input Clear):**
  - `vscode/src/vs/workbench/contrib/terminal/browser/terminalInstance.ts` — inject persistent UUID `VSCODIUM_TERMINAL_ID` into `shellLaunchConfig.env` (for both local and Remote-SSH terminals, persisted across reconnect/Combine-Detach); register `xterm.parser.registerOscHandler(6337, ...)` to bind/unbind `{sessionId, agent, writable}`; expose `onDidChangeAgentBinding`
  - `vscode/src/vs/workbench/contrib/terminal/browser/terminalAttentionService.ts` *(new workbench singleton)* — subscribes to main-process `attention_snapshot` IPC, reconciles OSC bindings + `VSCODIUM_TERMINAL_ID` fallback, tracks per-terminal attention state, runs the **Smart Split** local clearing logic (`Needs input`: calms pulse while focused, never auto-clears; `Done`/`Failed`: starts 1.5s dwell timer when terminal is visible & focused, or clears immediately on user keydown/onData input, emitting `terminal_attended` to main process), and handles inbound `vscode:focusBoundTerminal` IPC
- **Working Area & Project Area UI (Picked Styles):**
  - `vscode/src/vs/workbench/contrib/projectArea/browser/terminalUtilityEditor.ts` & `vscode/src/vs/workbench/contrib/projectArea/browser/media/projectArea.css` — implement **`semantic-pills-glow`** on nested terminal tabs (shaped icon `?`/`✓`/`!`/spinner/`⏳`, 2px top accent strip, subtle semantic tab fill, rich hover tooltip with Hub Notifier summary) and split-pane headers/borders (2px top rail + subtle perimeter glow, breathing pulse on unfocused `Needs input` panes); wire `focusTerminalByInstance` to switch pane & tab and focus xterm
  - `vscode/src/vs/workbench/contrib/projectArea/browser/projectAreaEditor.ts` — render priority attention badge on the `Terminal` utility tab (`? 1` / `✓ 1` / `! 1`) so alerts stay visible while editing in `Files`; support programmatic switch to `terminal` utility on `focusSession`
  - `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.contribution.ts`, `workingAreaSurfaces.ts`, `machineCapsule.ts`, & `multiplexer.css` — implement **`header-wash-edge-glow`** on Working Area project tile headers and promoted standalone terminal tiles (full 2px tile border accent + right-edge semantic header wash + clickable priority badge `? 1 input` / `✓ 1 done` / `! failed` / `↻ N` that jumps straight to the highest-priority terminal inside that tile, keeping the left `[machine | project]` capsule and left rail strictly machine-tinted; High Contrast themes keep borders/icons without background washes)
- **Standalone Window & Bottom-Panel UI:**
  - `vscode/src/vs/workbench/contrib/terminal/browser/terminalTabsList.ts` & bottom-panel `TERMINAL` view header / status bar contribution — render matching per-terminal semantic icon + left accent bar on `TerminalTabList` rows, badge on the `TERMINAL` panel tab, and a compact status-bar attention item (`? 1 input · ✓ 1 done`) that focuses the highest-priority terminal on click
- **Automated Tests:**
  - `vscode/src/vs/platform/multiplexer/test/common/terminalAttention.test.ts` *(new)*
  - `vscode/src/vs/platform/multiplexer/test/electron-main/hubNotifierBridgeClient.test.ts` *(new)*
  - `vscode/src/vs/workbench/contrib/projectArea/test/browser/terminalUtilityEditor.test.ts` (extend with attention badge rendering + focus routing assertions)

## Ordered Implementation Steps

1. **Shared attention model & OSC 6337 parser (`terminalAttention.ts`):**
   - Implement strict parser for `OSC 6337`: reject payloads >512 bytes, control chars, non-UUID `session` (except empty string for `state=detach`), unknown `agent`.
   - Implement deterministic state priority (`input > fail > done > stall > work > idle`) and tile/pane roll-up aggregation (`counts` per state + highest priority state + target terminal ID for one-click jump).
2. **Electron main-process Hub Notifier bridge client (`hubNotifierBridgeClient.ts`):**
   - Read and watch `editor-bridge.json`; connect to `ws://127.0.0.1:<port>/v1/editor` with `Authorization: Bearer <token>`.
   - Gracefully stay quiet (zero errors/notifications to user) when Hub Notifier is closed or file is missing; auto-reconnect immediately when `editor-bridge.json` appears/updates.
   - Aggregate terminal bindings reported by all renderer windows/tiles over IPC (`vscode:terminalAttentionBindings`), push merged `bindings` to Hub Notifier, and broadcast incoming `attention_snapshot` deltas down to all renderers + `MultiplexerMainService`.
   - Handle incoming `focus_session`: locate owning window/tile/terminal (prefer `writable`, then most recently focused), focus OS window (`show()` + `focus()`), activate Working Area tile (if inside a Working Area), send `vscode:focusBoundTerminal` to that renderer, await renderer confirmation, and reply with `focus_ack`.
3. **Terminal binding & Smart Split service (`terminalInstance.ts` + `terminalAttentionService.ts`):**
   - Inject `VSCODIUM_TERMINAL_ID` UUID into `shellLaunchConfig.env` on terminal creation (preserving existing ID on reconnect/transfer via `terminalTransfer` / serialization state).
   - Register `OSC 6337` handler on xterm instance when attached; bind `sessionId` (overriding any `VSCODIUM_TERMINAL_ID` fallback match) and persist `{terminalId, sessionId, agent}` in workspace/window state so window reload retains the binding until detached or replaced.
   - Implement **Smart Split** clearing:
     - `Needs input`: never auto-clears on focus/dwell; sets `focusedCalm = true` while terminal is focused to stop pulse animation; clears only when Hub Notifier pushes `work`/`idle`/`removed`.
     - `Done` / `Failed`: when terminal becomes active & focused in a focused OS window, start a 1500ms timer (reset if focus leaves early) OR trigger immediately on terminal user input (`onData` keypress); on fire, mark locally acknowledged (`idle`) and send `terminal_attended` to main process → Hub Notifier.
4. **Render picked visual treatments (`semantic-pills-glow` + `header-wash-edge-glow`):**
   - **Nested terminal tabs & split panes (`terminalUtilityEditor.ts`, `projectArea.css`):** render shaped status icon, 2px top tab accent, subtle semantic tab background, split-pane top rail & border pulse (paused when pane focused), and rich hover tooltip (`agent · state · latest summary · elapsed`).
   - **Project Area `Terminal` utility tab (`projectAreaEditor.ts`):** display compact semantic counter pill (`? 1`, `! 1`, `✓ 1`, `↻ N`) reflecting highest-priority terminal in the project.
   - **Working Area tile headers & promoted terminal tiles (`multiplexer.contribution.ts`, `workingAreaSurfaces.ts`, `multiplexer.css`):** apply full 2px tile border accent (`data-attention-state`), right-edge linear gradient wash on `.multiplexer-tile-header` preserving the left machine-tint capsule & rail, and clickable priority pill beside `Layout`/`Close` that activates the tile, switches to `Terminal`, and focuses the highest-priority terminal.
   - **Standalone windows (`terminalTabsList.ts` + panel header + status bar):** apply semantic icon + left bar on bottom-panel terminal list rows, badge on `TERMINAL` panel tab, and compact status-bar counter item.
   - Add an application-scoped setting `multiplexer.terminalAttention.enabled` (default `true`) so users can toggle attention chrome cleanly if needed.
5. **Focus routing verification across all 4 surfaces:**
   - Working Area nested terminal: `host.show/focus` → `activate(tileId)` → `projectAreaInput.setActiveUtility('terminal')` → `projectAreaInput.focusTerminalPane(paneId, terminalInput)` → `terminalEditor.focus()`.
   - Promoted terminal tile: `host.show/focus` → `activate(surfaceTileId)` → focus auxiliary surface's `TerminalEditor`.
   - Standalone window (panel or editor terminal): `win.show/focus` → `terminalService.setActiveInstance(instance)` → `terminalService.focusActiveInstance()` (revealing bottom panel if hidden).

## Caveats & Edge Cases

- **Do NOT let `multiplexer.css` border/wash clobber `multiplexer.machineTint`:** Tile headers currently use `.multiplexer-tile-header.tinted { background: color-mix(...); box-shadow: inset 2px 0 0 var(--multiplexer-machine-tint-rail); }`. Combine both cleanly: keep `inset 3px 0 0 var(--multiplexer-machine-tint-rail)` on the left and layer the right-edge gradient `linear-gradient(90deg, <machine-tinted-base> 42%, <semantic-wash> 100%)` so Amber machine tint + Amber `Needs input` stays clearly separated by the crisp icon/pill + right glow + full perimeter border.
- **High Contrast themes (`hc-black`, `hc-light`):** Follow existing `multiplexer.css` convention — disable gradient background washes and rely on crisp semantic borders, high-contrast pills, and shaped icons (`?` / `✓` / `!`).
- **Auxiliary surface windows (`workingAreaSurfaces.ts`):** Remember `mountWorkingAreaSurfaceHeader` creates DOM nodes in `mainWindow.document` (to satisfy auxiliary window `instanceof HTMLElement` guards) while rendering inside the auxiliary surface's document. Follow that exact pattern when updating promoted terminal tile headers.
- **Combine & Detach terminal transfer:** `terminalTransfer` preserves live terminal processes across Combine/Detach — make sure `VSCODIUM_TERMINAL_ID` and the last bound `{sessionId, agent, writable}` ride along in the transfer descriptor so a combined/detached terminal keeps its live badge immediately without waiting for a new OSC emit.
- **Working Area focus trap / modal overlay:** If a modal (Quick Pick or Workspace Trust dialog) currently owns the Working Area overlay (`overlayOwners.size > 0`), `focusSession` must not rip tiles underneath the modal; return `focus_ack { ok: false, reason: 'modal_overlay_active' }` or focus the host window cleanly without breaking overlay state.

## Potential Gaps & Pitfalls

- **Pitfall: Electron main process Node `ws` dependency.**
  - *Recommendation:* Check whether VS Code's Electron main bundle already has Node 22 built-in `WebSocket` (or `ws` in `node_modules`) before adding any new dependency; prefer built-in/existing runtime primitives with zero new npm packages.
- **Pitfall: `focus()` on a Working Area tile whose `TerminalUtilityEditor` was hidden (`Files` tab active) races with `reconcile()`.**
  - *Recommendation:* Set `this.pendingFocus = true` before calling `input.focusTerminalPane(paneId, terminalInput)` and `input.setActiveUtility('terminal')` (exact pattern already used in `terminalUtilityEditor.ts` lines 206 & 422!), and resolve `focus_ack` once the reconciler commits focus.
- **Pitfall: Accidental dwell-clear when switching workspaces or while screen is locked/idle.**
  - *Recommendation:* Gate the 1.5s dwell timer on `document.hasFocus() && hostWindowFocused && terminalVisible`, and cancel the timer immediately on `blur`, tab switch, or visibility change.

## Automated Regression Tests

- `terminalAttention.test.ts`:
  - OSC 6337 parser accepts valid bind/unbind payloads and rejects malformed UUIDs, oversized payloads, unknown agents, and control characters.
  - Priority roll-up (`input > fail > done > stall > work > idle`) across multi-pane tiles, plus multi-attach tie-breaking (`writable` > `lastActiveAt`).
  - Smart Split state transitions: `Needs input` stays active across focus/dwell while calming pulse; `Done`/`Failed` dwell-clears after 1.5s focused or immediate keypress, cancels cleanly on blur before 1.5s.
- `hubNotifierBridgeClient.test.ts`:
  - Reads `editor-bridge.json`, authenticates with Bearer token, reconnects on file rotation/restart, ignores missing/stale files silently, and routes `focus_session` to the exact instance/tile.
- `terminalUtilityEditor.test.ts`:
  - Verifies rendered tab DOM carries semantic icon/class/tooltip, pane border state updates with highest-priority tab, and programmatic `focusTerminal` activates the right pane & tab.

## Verification Checks

- Compile VSCodium workbench/electron-main cleanly (`npm run compile` / targeted tsc check in `vscode/`).
- Run new & existing multiplexer/projectArea unit tests (`multiplexerLayout`, `terminalUtilityEditor`, `terminalAttention`, `hubNotifierBridgeClient`).
- Visual spot-check of rendered Working Area tile + nested terminal panes + promoted tile + standalone window against the approved look page (`_review/terminal-attention-ui/index.html` / hosted v1 link in [README.md](README.md)) — verifying both technical cleanliness and reference fidelity to `semantic-pills-glow` + `header-wash-edge-glow`.
