# Phase 04 — VSCodium 13-State Two-Tier UI, Latched Pulse-Off & Already-Focused Guards

## Goal & Scope

Upgrade VSCodium's terminal attention runtime and UI across all 4 terminal surfaces (Working Area nested terminal tabs/split panes, Project Area `Terminal` utility tab, Working Area & promoted tile headers/outer borders, and standalone bottom-panel terminal list + status bar) to render the approved 13-state two-tier visual design, latch pulsing off per prompt across every surface once focused (even after clicking away), guard already-focused turns so `Completed`/`Failed`/`Limit` remain visible until keypress or blur→refocus, and preserve sticky `Ended` badges on clean CLI exit.

## Target Repo & Codebase Anchors

- **Project:** `vscodium` (this checkout; `vscode/` source tree + `patches/90-project-multiplexer.patch` sync)
- **Files touched:**
  - `vscode/src/vs/platform/multiplexer/common/terminalAttention.ts` — add `AttentionDetail` (13 states), `AttentionFamily` (`input | problem | done | stall | work | waiting | quiet`), updated `PRIORITY`, `detailToFamily()`, `parseAgentOscPayload()` accepting `state=exit` (distinct from `state=detach`), `TileAttentionSummary` adding `highestDetail`, `hasUnseenInput` (for pulsing tile borders!), and `waitSummary`, and `resolveTerminalAttention()` handling `done | fail | limit` local ack suppression and sticky `ended`
  - `vscode/src/vs/workbench/contrib/terminal/browser/terminalInstance.ts` — preserve `state=exit` as `{ sessionId, agent, writable, exited: true }` until a new `attach` arrives (while `state=detach` clears the binding back to `undefined`)
  - `vscode/src/vs/workbench/contrib/terminal/browser/terminalAttentionService.ts` —
    - Track `silencedPromptBySession: Map<string, number>` (latched pulse-off watermark per `sessionId`, keyed by prompt `updatedAt`, cleared only when a newer `updatedAt` or non-input→input transition arrives)
    - On `onDidFocus` of a `Needs Input` (`approval | question | review`) terminal: immediately latch `silencedPromptBySession.set(sessionId, attn.updatedAt)`, send `terminal_attended` with `trigger: 'focus'` (so Hub Notifier dismisses any floating popup), and push updated `inputSilenced` flag in `TerminalBindingReport` to main process!
    - Track `alreadyFocusedOutcomeBySession: Map<string, number>` so when `done | fail | limit` arrives while that terminal is *already* focused in a focused OS window, do NOT start the 1.5s dwell timer automatically — clear only on next user keypress (`onDidInputData`) OR after blur → refocus dwell!
    - Update `ResolvedTerminalAttention` with `detailState`, `waitSummary`, `pulseSilenced` (replacing transient `focusedCalm`), and `isUnseenInput`
    - Update standalone status bar & `TERMINAL` view activity badge for all 13 states (including `◷ N waiting` distinct from `working`)
  - `vscode/src/vs/platform/multiplexer/electron-main/hubNotifierBridgeClient.ts` — accept `trigger: 'focus' | 'dwell' | 'input'` and `detail_state` on `sendTerminalAttended()`; sanitize `detail_state`, `stop_outcome`, `attended_at`, `wait_summary` on incoming snapshots
  - `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts` — propagate `inputSilenced` from renderer `TerminalBindingReport` into `buildTerminalAttentionSnapshot()` so `TileAttentionSummary.hasUnseenInput` is `true` ONLY when at least one `Needs Input` terminal in that tile has NOT been focused yet; also extend `localAckBySession` to suppress `limit` alongside `done`/`fail`
  - `vscode/src/vs/workbench/contrib/projectArea/browser/terminalUtilityEditor.ts` & `vscode/src/vs/workbench/contrib/projectArea/browser/media/projectArea.css` — render all 13 `detailState` glyphs/icons/tooltips (including `waitSummary`), picked **`violet-async-distinct`** two-tier color families (`approval/question/review` amber `#ff9f1c`, `fail/limit` red `#f85149`/`#fb7185`, `done` green `#2dd487`, `waiting_bg` violet/indigo `#a78bfa`, `work/starting` blue `#58a6ff`/`#7aa2f7`, `stall` ochre `#d29922`, `aborted` subtle `#c08457` top strip, `idle` dot, `ended` subtle `#5b6270` top strip), and apply picked **`softened-amber`** `.pulse-silenced` styling to tab & split pane (stopping pulse animations and stepping amber border/fill down to ~50% opacity after focus, staying calmed even when unfocused)
  - `vscode/src/vs/workbench/contrib/projectArea/browser/projectAreaEditor.ts` — render exact highest-priority glyph/count on `Terminal` utility tab (`! 1`, `? 1`, `◎ 1`, `✗ 1`, `⊘ 1`, `✓ 1`, `⏳ 1`, `◷ 1`, `↻ 1`)
  - `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.contribution.ts`, `workingAreaSurfaces.ts`, & `multiplexer.css` —
    - Apply picked **`softened-amber`** `.pulse-silenced` styling on `.multiplexer-tile-attention-frame.input`, `.multiplexer-tile-header[data-attention-state="input"]`, and `.multiplexer-attn-pill.input` (and promoted terminal tile borders!) whenever `!tileAttn.hasUnseenInput` — stopping pulse animations and stepping border/wash/pill opacity down (~50%) while keeping unseen pulsing tiles vivid!
    - Render exact sub-state pill text (`! 1 approval`, `? 1 question`, `◎ 1 review`, `✗ 1 fail`, `⊘ 1 limit`, `✓ 1 done`, `⏳ 1 stall`, `◷ 1 waiting`, `↻ 1 working`, `■ aborted`, `⏹ ended`) and two-tier header edge-glow classes (violet/indigo `#a78bfa` wash & pill for `waiting_bg`)
  - `vscode/src/vs/workbench/contrib/terminal/browser/terminalTabsList.ts` & `vscode/src/vs/workbench/contrib/terminal/browser/media/terminal.css` — matching 13-state icons, colors, tooltips, and `.pulse-silenced` support for standalone bottom-panel terminals
  - Automated tests: `terminalAttention.test.ts`, `hubNotifierBridgeClient.test.ts`, `terminalUtilityEditor.test.ts`, `terminalAttentionService.test.ts` *(new or extend)*

## Ordered Implementation Steps

1. **Upgrade shared attention model & OSC 6337 parser (`terminalAttention.ts`):**
   - Define `AttentionDetail` (all 13 states), `AttentionFamily`, `detailToFamily()`, and priority table (`approval > question > review > fail > limit > done > stall > work > waiting_bg > starting > aborted > idle > ended`).
   - Extend `parseAgentOscPayload()` to parse `state=exit` with valid `session` UUID and `agent` (`agy | omp`) into `{ kind: 'exit', sessionId, agent }`, while `state=detach` returns `{ kind: 'detach' }`.
   - Extend `summarizeTileAttention()` to accept per-item `detail` and `pulseSilenced` flags, computing `highest`, `highestDetail`, `hasUnseenInput` (true iff any `input`-family item has `!pulseSilenced`), and choosing an unseen/pulsing `input` item over a silenced `input` item as `targetSessionId`/`targetTerminalId`.
   - Update `resolveTerminalAttention()` to suppress `done | fail | limit` when `localAckUpdatedAt >= item.updated_at` (or `item.attended_at >= item.updated_at`), and support local `exited` binding fallback rendering `detail_state: 'ended'`.
2. **Implement latched pulse-off & already-focused outcome guard (`terminalAttentionService.ts` + `terminalInstance.ts`):**
   - When `applySnapshot()` sees a session transition into `done | fail | limit` (new `updated_at`) for the terminal that is *currently* focused (`this.windowFocused && this.focusedInstanceId === instance.instanceId`), record `alreadyFocusedOutcomeBySession.set(sessionId, updatedAt)`.
   - In `evaluateDwellForFocused()`: skip starting the 1.5s dwell timer if `alreadyFocusedOutcomeBySession.get(sessionId) === attn.updatedAt`. On `onDidBlur` (or window blur), delete `alreadyFocusedOutcomeBySession.delete(sessionId)` so refocusing later starts the normal 1.5s dwell timer; on `onDidInputData` (keypress), clear both the guard and the outcome immediately!
   - On `onDidFocus` (and window regain-focus while terminal is active): if the terminal is in `approval | question | review` (`input` family) and `silencedPromptBySession.get(sessionId) !== attn.updatedAt`, latch `silencedPromptBySession.set(sessionId, attn.updatedAt)`, send `terminal_attended` (`trigger: 'focus'`, `observedState: attn.detailState`), and call `pushBindings()` so Electron main immediately updates `TileAttentionSummary.hasUnseenInput`!
   - Clear `silencedPromptBySession.delete(sessionId)` only when the session leaves `input` family OR receives a newer `updated_at > silencedAt` (new prompt).
   - Persist `exited: true` on `TerminalInstance` when `OSC 6337 state=exit` arrives, clearing it on next `state=attach` or `state=detach`.
3. **Propagate tile-level `hasUnseenInput` through Electron main (`hubNotifierBridgeClient.ts` + `multiplexerMainService.ts`):**
   - Include `inputSilenced?: boolean` in `TerminalBindingReport` (renderer → main IPC; omit or pass cleanly when forwarding `bindings` to Hub Notifier).
   - Compute `TileAttentionSummary` in `buildTerminalAttentionSnapshot()` with `hasUnseenInput` and `highestDetail`, triggering `this.broadcast(session)` whenever any tile's `highestDetail` or `hasUnseenInput` changes.
4. **Update all 4 VSCodium UI surfaces + CSS (matching approved look-page picks):**
   - **Nested tabs & split panes (`terminalUtilityEditor.ts`, `projectArea.css`):** render exact 13-state glyph + picked **`violet-async-distinct`** family colors (`waiting_bg` violet `#a78bfa` `◷`, `approval` `!`, `question` `?`, `review` `◎`, `fail` `✗`, `limit` `⊘`, `done` `✓`, `stall` `⏳`, `work` spinner, `starting` dim spinner, `aborted` `■` subtle top strip, `idle` dot, `ended` `⏹` subtle top strip), rich tooltip including `waitSummary`, and picked **`softened-amber`** `.pulse-silenced` stopping `projectAreaAttnPulseRing` / `projectAreaAttnPanePulse` and stepping amber border/wash down to ~50% opacity.
   - **Project Area `Terminal` utility tab (`projectAreaEditor.ts`):** show exact highest-priority glyph & count with family color.
   - **Working Area tile headers & promoted terminal tiles (`multiplexer.contribution.ts`, `workingAreaSurfaces.ts`, `multiplexer.css`):** add picked **`softened-amber`** `.pulse-silenced` on `.multiplexer-tile-attention-frame.input` + header/pill when `!tileAttn.hasUnseenInput` (no pulse animation, softer `rgba(255, 159, 28, 0.52)` border & subtler right-edge wash), add `waiting_bg` violet `#a78bfa` right-edge wash & pill (`◷ N waiting`), and show exact sub-state pill labels while preserving left machine tint & High Contrast overrides.
   - **Standalone windows (`terminalTabsList.ts`, `terminal.css`, `terminalAttentionService.ts` status bar):** match all 13 icons/colors/tooltips and **`softened-amber`** `.pulse-silenced` row styling (`border-left-color: rgba(255, 159, 28, 0.55)`, `background: rgba(255, 159, 28, 0.07)`).
5. **Sync `patches/90-project-multiplexer.patch`** cleanly with all `vscode/` edits before packaging.

## Caveats & Edge Cases

- **Multi-terminal tile pulsing:** If a Working Area tile has two `Needs Input` terminals (`A` and `B`), focusing `A` latches `A` calm (`A`'s tab & pane stop pulsing), while `B` keeps pulsing and `TileAttentionSummary.hasUnseenInput` stays `true` so the tile outer border keeps pulsing until `B` is ALSO focused!
- **Window focus vs. pane focus:** Do NOT latch pulse-off or start dwell timers if the OS window itself is unfocused (`!this.windowFocused`); wait until `hostService.onDidChangeFocus(true)` confirms the user is actually looking at the VSCodium window.
- **No false re-pulse on heartbeat `updated_at` bumps:** `agent-tracker`'s `updated_at` is `max(last, last_stop_at, ended_at, latest_at)`. If a `waiting` session sends a benign heartbeat that bumps `last` without starting a new ask, `updated_at` could increase while the same prompt is still open!
  - *Critical guard:* Key `silencedPromptBySession` on a stable prompt identity (e.g. `prompt_at` / `waiting_at` / `latest_at` or `(detail_state, thread_key, summary)` + reset only when leaving `input` or when `waiting_at` / `latest_at` advances), NOT raw heartbeat `last_seen`! Coordinate exposing `prompt_at` (or `waiting_at`) in Phase 01 `SessionAttentionRow` so heartbeats never re-trigger pulsing!
- **Combine / Detach terminal transfer:** Carry `exited` and `silencedPrompt` state cleanly across `terminalTransfer` so moving a calmed or ended terminal tile doesn't unexpectedly re-pulse or lose its `Ended` badge.
- **High Contrast themes (`hc-black`, `hc-light`):** Keep zero gradient background washes; rely on crisp borders, shaped glyphs, and high-contrast pills.

## Potential Gaps & Pitfalls

- **Pitfall: Heartbeat `updated_at` bump re-triggers pulsing on an already-focused `Needs Input` terminal (see caveat above).**
  - *Recommendation:* Add `attention_since` (for `input`: `waiting_at` or `latest_at`; for `done`/`fail`/`limit`: `last_stop_at`; for `ended`: `ended_at`) to `SessionAttentionRow` in Phase 01 and key both `silencedPromptBySession` and `alreadyFocusedOutcomeBySession` on `attention_since` instead of heartbeat `updated_at`.
- **Pitfall: `patches/90-project-multiplexer.patch` dirty merge with parallel sessions.**
  - *Recommendation:* Before editing `vscode/` or regenerating `patches/90-project-multiplexer.patch`, check `git status` and active tracker clashes (`agent-tracker` skill) so unrelated in-progress work in `vscodium` is never overwritten.

## Automated Regression Tests

- `vscode/src/vs/platform/multiplexer/test/common/terminalAttention.test.ts`:
  - `OSC 6337` parser accepts `state=exit` (with UUID + agent), `state=detach`, and `state=attach`, rejecting malformed payloads.
  - Priority roll-up across all 13 `detail_state` values, plus `hasUnseenInput` returning `true` when 1 of 2 `input` terminals is silenced and `false` only when all `input` terminals are silenced.
  - `resolveTerminalAttention` clears `done`, `fail`, and `limit` on ack watermark and keeps `aborted` / `ended` intact.
- `vscode/src/vs/workbench/contrib/terminal/test/browser/terminalAttentionService.test.ts` *(new)*:
  - Focusing an `input` terminal latches `pulseSilenced = true`, stays `true` after blur, sends `terminal_attended(trigger='focus')`, and resets only when a new prompt (`attention_since` advances or state leaves & re-enters `input`) arrives.
  - Outcome arriving while terminal is already focused does NOT auto-clear after 1.5s; clears immediately on `onDidInputData` OR after blur→refocus + 1.5s dwell.
  - Clean `state=exit` retains `ended` until next `state=attach`.
- `vscode/src/vs/workbench/contrib/projectArea/test/browser/terminalUtilityEditor.test.ts`:
  - Verifies 13-state glyph/class/tooltip rendering and `.pulse-silenced` DOM classes on tabs & split panes.

## Verification Checks

- Compile VSCodium workbench & electron-main (`npm run compile` / targeted tsc check in `vscode/`).
- Run multiplexer & terminal attention unit tests.
- Visual side-by-side spot-check of rendered VSCodium tabs, split panes, Working Area tile border (pulsing vs. calmed), promoted tile, and standalone list against the approved look page from `_review/session-lifecycle-states/`.
