# Project Testing Audit — Session Lifecycle & Terminal Indicator Sync

- **Date:** 2026-12-22
- **Scope:** Scoped end-to-end deep testing of 13-state agy/omp session status indicator and terminal indicator sync across VSCodium UI, visual, accessibility, usability, AI-Agents hooks/exporter/statusline, and Agent Tracker backend surfaces
- **Commit:** 367d545
- **Domains:** reliability, testing, code-health, docs-ops
- **Status:** resolved
- **Depth:** deep
- **Assessment:** completed
- **Assessment-scope:** scoped
- **Started:** 2026-12-22T02:18:00Z
- **Completed:** 2026-12-22T04:16:00Z
- **Verification:** exercised
- **Verification-limits:** Hub Notifier desktop bridge was exercised via live loopback inspection and protocol fixtures rather than Flutter GUI widget replay; live VSCodium desktop binary update awaits owner clicking Restart to Update from Project Hub.

## Executive Summary

Executed a `Depth: deep` end-to-end testing pass across the 13-state `agy` / `omp` session status indicator and VSCodium terminal indicator sync pipeline (`agent-tracker` → `ai-agents` → `hub-notifier` protocol → `vscodium`). Live reproduction plus 3-way combinatorial, UI invariant, visual-fidelity, fuzz, and multi-worker concurrency testing identified and verified fixes for **6 concrete defects (`F-001`–`F-006`)**: four root causes behind the user-reported false `Completed` and missing `Waiting` terminal tab icon (`F-001`–`F-004`, including residual Row-7 peer `◷` parity) plus two additional defects caught during deep testing (`F-005` `wait=0` lock-contention hook drops under parallel tool calls/exporter maintenance, and `F-006` light-theme WCAG contrast & `prefers-reduced-motion: reduce` gaps on attention pills/badges). All 6 findings are resolved and covered by permanent regression suites plus `325` Matrix A 3-way rows, `64` Matrix B 3-way browser rows (`0` `ui_invariant_probe` errors), `1,000` seeded fuzz cases, and `320` concurrent outbox lock-contention events.

## Surface Coverage & Inventory

| ID | Surface | Type | Status | Notes |
| --- | --- | --- | --- | --- |
| S-01 | `agent-tracker` `app/telemetry.py:_presence` & `app/sessions.py:record_event` | backend | tested | Unit + 325-row 3-way Matrix A + PG17 integration test (`56/56` on `homeserver`) |
| S-02 | `agent-tracker` `app/native_controls.py:check_idle_watchdog` | backend | tested | Verified `ordinary_unmanaged` vs `managed_host` lease expiry separation |
| S-03 | `agent-tracker` `app/session_attention.py` (`derive_attention`, `session_attention_rows`) | backend | tested | All 13 `detail_state` derivations + live subagent exclusion confirmed on bridge |
| S-04 | `ai-agents` `antigravity/{hooks,exporter,statusline,monitor,native_host,wrap}.py` | cli-hook | tested | Pytest suite + Row-7 peer glyph parity + 400 fuzz cases + 8-worker × 40-event lock sweep |
| S-05 | `ai-agents` `shared_runtime/tracker_core/{lifecycle,telemetry,atlas_collector}.py` | runtime | tested | Subagent `terminal_id` block, `awaiting_async_work` spool skip, live HTTP `403` self-heal |
| S-06 | `ai-agents` `oh-my-pi/extensions/{tracker-runtime,statusline}.ts` & `tracker_bridge.py` | cli-extension | tested | Bun probe suite covering subagent OSC block, parent transport safety, `wait_summary`, `◌` glyph |
| S-07 | `vscodium` `terminalAttention.ts` & `terminalAttentionService.ts` | frontend-service | tested | Electron-Node mocha suite + 325-row 3-way Matrix A + 600 seeded fuzz cases + 200-frame flap |
| S-08 | `vscodium` `projectArea.css`, `terminal.css`, `multiplexer.css`, `machineCapsule.ts` | ui-visual | tested | 64-row 3-way Playwright Chrome sweep (`ui_invariant_probe.js`) + 6 high-DPI visual proofs |

## Findings Summary

| ID | Domain | Severity | Confidence | Urgency | Status | Summary |
| --- | --- | --- | --- | --- | --- | --- |
| F-001 | reliability | high | confirmed | high | resolved | Delayed `/api/telemetry` `structural_flush` overwrote `waiting_bg`/`aborted`/`limit`/`error` with `completed` (`done`) |
| F-002 | reliability | high | confirmed | high | resolved | `ordinary_unmanaged` Atlas 30s lease expiry marked live sessions `ended` (`done`) and bricked renewals with HTTP `403` |
| F-003 | reliability | high | confirmed | high | resolved | In-process child subagents hijacked parent `OSC 6337` & `VSCODIUM_TERMINAL_ID` and polluted `session_states` |
| F-004 | code-health | medium | confirmed | high | resolved | `◷` (`U+25F7`) rendered as missing-glyph tofu in Windows terminal fonts and lacked crisp `14px` tab icon geometry |
| F-005 | reliability | medium | confirmed | high | resolved | Runtime `state_dir` `destination_lock` calls omitted `wait=2.0`, silently dropping parallel `PreToolUse`/`PostToolUse`/`Stop` hook updates |
| F-006 | code-health | medium | confirmed | normal | resolved | Attention pills/badges lacked dark-on-light foregrounds in `vs-light`/`hc-light` and `@media (prefers-reduced-motion: reduce)` rules |

## Test Matrix & Verdicts

| ID | Surface / Theme | Scenario | Oracle & Evidence | Verdict |
| --- | --- | --- | --- | --- |
| T-01 | Backend & Lifecycle Sync | Matrix A (`strength: 3`, 325 rows across 13 states × 4 bindings × 5 focus acks × 5 interferences × 2 harnesses) | `100.0%` 3-tuple coverage (`1,439 / 1,439`) passing across Python + compiled VSCodium JS services | pass |
| T-02 | UI, Visual & Accessibility | Matrix B (`strength: 3`, 64 browser rows across 4 themes × 4 viewports × 2 zooms × 3 tints × 2 motion modes × 4 packs) | `ui_invariant_probe.js`: `0` errors, `0` `low_contrast` warnings, `0` console/page errors across all 64 cells | pass |
| T-03 | Visual Fidelity Gate | Direct viewer inspection of 6 high-DPI (`2x`) Chrome renders across `vs-dark`, `vs-light`, `hc-black`, `hc-light`, and `200%` stacked portrait | Crisp `#160c2e`-on-`#a78bfa` 12:15 CSS clock hands in `14px` badges; all 13 tab icons distinct and non-overlapping | pass |
| T-04 | Edge Cases & Fuzzing | 1,000 deterministic seeded fuzz cases (`seed=20261222`: 400 Python + 600 JS) across NUL/control bytes, >512B OSC, RTL/ZWJ, bad UUIDs, NaN/2^53+1/±3600s skew, corrupt JSON | Zero unhandled exceptions, zero control-byte leaks, strict bounds & schema invariants preserved | pass |
| T-05 | Stress & Resilience | 8-worker × 40-event concurrent `hooks.queue_tracker` stress + 200-frame rapid WS snapshot flapping | `320 / 320` outbox records persisted with strictly unique monotonic sequences `1..320`; instant flap convergence | pass |
| T-06 | Repo Regression Suites | Permanent unit/integration tests across `agent-tracker` (PG17), `ai-agents` (`pytest` + Bun), and `vscodium` (`tsc` + Electron mocha + patch layering) | `56/56` tracker PG17, `289/289` AI-Agents pytest + Bun probe PASS, `0` TS errors, `10/10` VSCodium mocha, `19/19` scripts PASS | pass |

## Combinatorial & Probe Evidence

- **IPOG Combinatorial Matrix A (`strength: 3`, `pairwise_matrix.py`):**
  - Parameters: `detail_state` (13) × `binding_mode` (4) × `focus_ack_state` (5) × `interference_event` (5) × `harness` (2) (`2,600` cartesian combinations).
  - Generated `325` 3-way rows covering `1,439 / 1,439` satisfiable 3-tuples (**`100.0%` 3-way coverage**); `325 / 325` passed end-to-end across Python `derive_attention` / `_presence` / `check_idle_watchdog` / `statusline.render` and compiled VSCodium `TerminalAttentionService`.
- **IPOG Combinatorial Matrix B (`strength: 3`, `pairwise_matrix.py` + `ui_invariant_probe.js`):**
  - Parameters: `theme` (`vs-dark`, `vs-light`, `hc-black`, `hc-light`) × `viewport` (`1440x900`, `1024x768`, `420x844`, `390x844`) × `zoom` (`100%`, `200%`) × `machine_tint` (`none`, `teal`, `violet`) × `reduced_motion` (`no-preference`, `reduce`) × `ui_state_pack` (4) (`768` cartesian combinations).
  - Generated `64` 3-way rows covering `604 / 604` satisfiable 3-tuples (**`100.0%` 3-way coverage**); `64 / 64` passed `ui_invariant_probe.js` in headless Chrome (`2x` DPI) with `0` errors, `0` `low_contrast` warnings, `0` console/page errors, verified `.waiting_bg::before`/`::after` clock-hand geometry, verified `animationName === "none"` under `prefers-reduced-motion: reduce`, and verified `ArrowRight` roving-tabindex focus traversal.
- **Seeded Property / Fuzz & Concurrency Evidence:**
  - `1,000` seeded fuzz inputs (`seed=20261222`) + `320` concurrent multi-thread `queue_tracker` lock acquisitions (`unique_monotonic_seqs: 320`) + `200` rapid snapshot-flap transitions passed with zero failures.

## Usability & Ergonomics Analysis

### Heuristic Evaluation Summary (10 Nielsen Heuristics)

| Heuristic | Status | Affected Surfaces | Notes |
| --- | --- | --- | --- |
| 1. Visibility of system status | ok | Tile headers, utility bar, terminal tabs, CLI statuslines | All 13 lifecycle states project distinctly after resolving `F-001`–`F-004`; tooltips surface exact `wait_summary` (`1 worker, 1 cmd`). |
| 2. Match between system and real world | ok | `.waiting_bg` tab icon, tile header pills | `14px` 12:15 clock-hand badge and plain-English labels (`Waiting`, `Approval`, `Completed`) match user mental models without jargon. |
| 3. User control and freedom | ok | Focus calming, dwell/keypress outcome clear, opt-out setting | Focusing a `Needs input` tab immediately calms pulsing without dismissing the ask; `multiplexer.terminalAttention.enabled` disables all chrome cleanly. |
| 4. Consistency and standards | ok | `agy` & `omp` statuslines, Project Area & standalone tabs | Both harnesses and all 3 VSCodium surfaces share identical 13-state priority ordering, `◌` text glyph, and 6 semantic color families. |
| 5. Error prevention | ok | `already_focused_guard`, subagent OSC guard | Prevents auto-clearing outcomes finishing in an already-focused terminal and blocks child subagents from hijacking parent tab bindings (`F-003`). |
| 6. Recognition rather than recall | ok | `Terminal` utility badge, tile header jump pill | Counter badges (`◌ 1`, `! 1`, `✓ 1`) keep background terminal status visible while editing in `Files` without checking each tab manually. |
| 7. Flexibility and efficiency of use | ok | Click-to-jump header pill, keyboard tab navigation | One-click tile header pill jumps straight to the highest-priority terminal; `ArrowLeft`/`ArrowRight`/`Home`/`End` navigate pane tabs rapidly. |
| 8. Aesthetic and minimalist design | ok | Two-tier 6-family color roll-up, `idle` dot, `hc-*` themes | Quiet states (`idle`, `ended`, `aborted`) omit loud header washes; High Contrast themes suppress background washes (`F-006`). |
| 9. Help users recognize, diagnose, and recover from errors | ok | `fail` (`✗`), `limit` (`⊘`), `stall` (`⏳`) states | Separate glyphs/colors distinguish hard process failures (`✗`) from token/quota limits (`⊘`) and hung turns (`⏳`), persisting until acknowledged. |
| 10. Help and documentation | ok | `docs/usage.md`, `oh-my-pi/README.md`, tab tooltips | Updated `docs/usage.md` and `oh-my-pi/README.md` align documented glyphs (`◌` + CSS clock hands) and focus-calming behavior with runtime behavior. |

### Cognitive Walkthrough Friction Log

| Goal | Persona | Steps | Friction / Ambiguity Points | Recovery |
| --- | --- | --- | --- | --- |
| Monitor 2+ long background builds/subagents while editing code | Multi-session orchestrator | 1. Start `agy`/`omp` task spawning background command/subagent -> 2. Switch to `Files` utility -> 3. Glance at tile header pill & `Terminal` badge | Previously flipped falsely to `✓ 1 completed` (`F-001`/`F-002`) or vanished (`F-003`); post-fix shows steady violet `◌ 1 waiting` + `14px` clock tab icon. | Hover tab or tile pill to read exact `wait_summary` (`1 worker, 1 cmd`); click pill to jump directly to terminal. |
| Triage an urgent tool-approval prompt without constant visual distraction | Power user | 1. Notice pulsing amber `! 1 approval` pill -> 2. Click pill or focus terminal -> 3. Switch to another file to inspect code before approving | Continuous pulsing while researching code would cause visual fatigue; latched `pulse-silenced` (`~50%` static amber) calms chrome immediately on first focus. | Static amber highlight and `!` badge remain visible until prompt is answered; new prompts re-arm pulsing automatically. |
| Scan terminal statuses in Light / High-Contrast Light theme or `200%` narrow split | Accessibility / novice user | 1. Switch VSCodium to `vs-light` or `hc-light` at `200%` zoom -> 2. Read tile header pills and `Terminal` badges -> 3. Navigate tabs via keyboard | Pre-fix pastel foregrounds were low-contrast on white (`F-006`); post-fix dark foregrounds (≥ 6.8:1) and `44px` stacked headers remain crisp and legible. | `Tab` + `ArrowLeft`/`ArrowRight` moves focus with visible `--vscode-focusBorder` ring; OS `prefers-reduced-motion` halts animations. |
| Recover when an agent hits quota/context limit or `Ctrl+C` abort | Error-recovery user | 1. Observe rose `⊘` (`Limit`) or muted `■` (`Aborted`) tab icon -> 2. Focus terminal -> 3. Dwell 1.5s (`Limit`) or press key (`Aborted`) | `already_focused_guard` keeps `Limit`/`Failed` visible if terminal was already focused when turn ended so user never misses why execution stopped. | Keypress or blur-then-refocus dwell acknowledges the outcome and resets the tab cleanly to `Idle`. |

### Prioritized UX Improvement Suggestions (Non-Defect Enhancements)

1. **P3 (Low — standalone panel parity):** Consider showing the `wait_summary` breakdown (`1 worker, 1 cmd`) inside the standalone bottom-panel terminal row's secondary description column when wide enough (`> 260px`), complementing the existing hover tooltip.
2. **P3 (Low — micro-clock SVG in pill text):** While `◌ 1 waiting` is font-safe and readable across all tested themes/DPIs, replacing the leading `◌` text character inside `.multiplexer-attn-pill.waiting` and `.project-area-utility-attn-badge.waiting` with the same `11px` inline CSS/SVG clock icon used on terminal tabs could unify pill and tab iconography further.

## Standards & Themes Checked

- **UI & Interaction (`ui-and-interaction.md`):** Roving-tabindex keyboard traversal (`ArrowLeft`, `ArrowRight`, `Home`, `End`), click-to-focus pill wiring, focus-calming latch across focus/blur, `already_focused_guard` dwell suppression.
- **Visual & Accessibility (`visual-and-accessibility.md`):** 4-theme (`vs-dark`, `vs-light`, `hc-black`, `hc-light`) × 4-viewport (`1440x900`, `1024x768`, `420x844`, `390x844`) × 2-zoom (`100%`, `200%`) sweep via `ui_invariant_probe.js` (`0` errors, `0` `low_contrast` warnings, WCAG AA ≥ 4.5:1 verified), `forced-color-adjust: none` on CSS clock hands, `@media (prefers-reduced-motion: reduce)` animation suppression, binary TTF `cmap` font verification across Windows fonts.
- **Usability & Ergonomics (`usability-and-ux.md`):** 10-heuristic Nielsen evaluation, 4-persona cognitive walkthrough friction log, pre-attentive semantic color/shape separation.
- **Backend & Integrations (`backend-and-integrations.md`):** End-to-end state derivation (`agent-tracker` PG17/TimescaleDB → `/api/app/ws` → Hub Notifier loopback `/v1/editor` bridge → VSCodium `TerminalAttentionService`), idempotent `/api/sessions/event` vs `/api/telemetry` isolation, `ordinary_unmanaged` vs `managed_host` watchdog lease boundaries.
- **Edge Cases, Fuzzing & Stress (`edge-cases-and-fuzzing.md`, `stress-and-resilience.md`):** `1,000` seeded fuzz cases (`seed=20261222`), corrupted workspace storage JSON recovery, 8-worker × 40-event concurrent `destination_lock(..., wait=2.0)` contention stress (`320/320` monotonic sequences), 200-frame rapid WS snapshot flapping.

## Testability Gaps (for project-autonomy)

1. **Bundled headless browser runner for VSCodium workbench unit tests:** `vscode/package.json`'s `test-browser-no-install` expects Playwright's downloaded `chromium_headless_shell` binary rather than reusing locally installed system Chrome/Edge (`channel: 'chrome'`). Configuring an opt-in system-channel fallback in `test/unit/browser/index.js` would make browser unit tests zero-download out of the box.
2. **Cross-repo contract fixture sharing:** `agent-tracker` (`session_attention.py`), `hub-notifier` (`store_session_states_test.dart`), and `vscodium` (`terminalAttention.ts`) each maintain separate JSON fixtures for the 13-state `SessionAttentionItem` payload; a shared canonical JSON schema/fixture snapshot would catch cross-repo field drift automatically.

## Human Review & Artifacts

- Domain findings: [`domain_reliability.md`](./domain_reliability.md) (`F-001`–`F-003`, `F-005`) and [`domain_ui-ux.md`](./domain_ui-ux.md) (`F-004`, `F-006`).
- Companion root-cause investigation: [`docs/investigations/[FIX-PENDING]_2026-12-22_terminal-marked-completed-and-missing-waiting-icon--session-attention-sync.md`](../../investigations/[FIX-PENDING]_2026-12-22_terminal-marked-completed-and-missing-waiting-icon--session-attention-sync.md).
