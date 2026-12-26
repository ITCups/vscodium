# Phase 05 — Project Hub Working Area Session Routing, Start Page Recovery & CLI Parity

- **Target Repository:** `project-hub` (resolve checkout via `phub path project-hub`)
- **Detail:** exhaustive
- **Prerequisites:** Phase 01 (`asess recover` + `--exact-cwd`), Phase 03 (VSCodium `WorkingAreaLaunch` v2 & closed-history commands), and Phase 04 (`agent-tracker` `recovery_mode` fields).

---

## Goal and Scope

Bring Project Hub's VS Code extension (`itcups.project-hub`), Start Page / Web UI, and `phub open` CLI to full parity with Working Area session recovery:

1. **Fix `EditorRouting` (`vscode/src/editorRouting.ts`):**
   - Route incoming `/api/editor/requests` into the active **Working Area** tile (including when claimed by a Starter Working Area host where `workspaceFolders` is empty!) and open/focus the recovered session inside the project tile's nested **Project Terminal** utility — replacing `vscode.openFolder(..., { forceNewWindow: true })` and bottom-panel `vscode.window.createTerminal`.
   - Support all three `recovery_mode`s (`attach_asess`, `resume_exited`, `attach_native_host`) for both `agy` and `omp`, across both local Windows checkouts and Remote-SSH (`ssh-remote+itcupsserver`) checkouts.
2. **Start Page "Recently Closed Working Areas & Tiles" Strip:**
   - Surface VSCodium's closed Working Areas, closed Standalone Windows, and closed Working Area Project Tiles directly on the Project Hub Start Page for 1-click restoration.
3. **Session-Aware "Open Project" Split Action & Worktree/Remote Badges (`web/` + `vscode/`):**
   - Default **Open Project** click passes `autoAttachDetached: true` (restoring the project's saved VSCodium snapshot + auto-attaching `attachedViews == 0` live `asess` sessions in that exact checkout).
   - Project cards and the **Open Project** dropdown show badges and explicit 1-click items for:
     - Live sessions running in sibling `.worktrees/<topic>` or on another machine (`itcupsserver`), opening that exact worktree/remote tile and attaching;
     - Recent exited `omp` and `agy` sessions (`Resume <title / short-id>`).
4. **`phub open` CLI Parity (`client/phub/cli.py`):**
   - Add `--session <id-or-prefix>`, `--attach` / `--no-attach`, and `--resume [<id-or-prefix>]` flags to `phub open <slug>` so terminal opens trigger the exact same Working Area session recovery.

---

## Codebase Anchors (`phub path project-hub`)

- `vscode/src/editorRouting.ts` & `vscode/src/editorRoutingRules.ts`:
  - `EditorRouting` (`window(...)`, `tick()`, `route(...)`, `finish(...)`), `OpenRequest` type, `exactWindow(...)`.
- `vscode/src/workingArea.ts` & `vscode/src/open.ts`:
  - `WorkingAreaCapabilities`, `supportsWorkingArea`, `nativeLaunchRequest(...)`, `linkTarget(...)`, `hub.open(...)`.
- `vscode/src/startPage.ts` & `web/src/host/vscode.ts` & `web/src/host/workingArea.ts` & `web/src/host/launch.ts`:
  - Webview message bridge (`ToExtension` / `FromExtension`), `LaunchOptions`, `OpenPage.tsx`, `Card.tsx`, `OpenWithDialog.tsx`, `trackerLook.ts` / `trackerLaunch.ts`.
- `client/phub/cli.py` & `client/tests/test_open_whoami.py`:
  - `cmd_open(a, cfg)` argument parser and URL/bridge launcher.

---

## Explicit Contracts & Data Shapes

### 1. Upgraded `EditorRouting` Behavior (`vscode/src/editorRouting.ts`)
- **Starter Host Enrollment:** When VSCodium has a Working Area host open on Starter pages (`Project Hub | Atlas`, `workspaceFolders === undefined`), `EditorRouting` registers `window_id` with `cwd: ""`, `working_area_host: true`. When no exact tile window is open yet for `(item.machine, item.cwd)`, the active Working Area host claims the request and calls `vscode.commands.executeCommand("workbench.action.workingArea.launchSession", launchV2Payload)` (from Phase 03) instead of `vscode.openFolder(..., { forceNewWindow: true })`!
- **Terminal Execution per `recovery_mode`:**
  - `attach_native_host` (live OMP `native_hosts` `generation` with `attachment_supported === true` and no `broker_session_id`): preserve existing fenced `omp-atlas-attach` verification loop, **but** open inside the Project Area's **Terminal** utility when Project Area is active.
  - `attach_asess` or `resume_exited`:
    - **Takeover branch (`item.takeover_view` present on `attach_asess`, where `item.generation` is `null`):** Locate the tracked terminal for `item.session_id` (matching `known.requestId === item.takeover_view`) and invoke in-place takeover via `workbench.action.terminal.takeoverAgentInput` (or `execFile("asess", ["takeover", item.broker_session_id ?? item.session_id, "--terminal-id", terminalId])` locally / over validated BatchMode `ssh` for `ssh-remote+<host>`), wait for `writable === true` confirmation, and post `receipt(item, "terminal_attached", undefined, { writable: true })` — **never** requiring a non-null `item.generation` on `attach_asess`!
    - **Normal attach/resume branch:** Invoke VSCodium's `workbench.action.workingArea.launchSession` (or create a Project Terminal tab running `asess recover` with validated arguments `["recover", "--agent", item.harness, "--session", item.session_id, ...(item.broker_session_id ? ["--broker", item.broker_session_id] : []), "--origin", item.surface === "background" ? "bg" : "fg"]`), observe `OSC 6337` binding (`sessionId === item.session_id`, capturing `writable` boolean and `vscodiumTerminalId`), and post `receipt(item, "terminal_attached", undefined, { writable, terminal_id })`.
    - **1-click Read-Only Takeover Toast (`F-02`):** Whenever any `attach_asess` or `attach_native_host` attachment resolves with `writable === false`, pass an explicit **`"Take over input"`** action button to `vscode.window.showInformationMessage("${item.harness.toUpperCase()} session attached read-only; another view owns input.", "Take over input")` that immediately triggers in-place takeover (`asess takeover` / `omp-atlas-attach --takeover-view`) when clicked!

### 2. Start Page Webview Protocol Additions (`web/src/host/vscode.ts`)
Add additive message variants to `ToExtension` / `FromExtension`:
- `ToExtension`:
  - `{ id: string; type: "closedHistory" }` -> returns `{ windows: ClosedWindowSummary[]; tiles: ClosedTileSummary[] }` via `workbench.action.workingArea.getClosedHistory` (empty arrays in stock VS Code).
  - `{ id: string; type: "reopenClosed"; entryId: string; kind: "window" | "tile" }` -> calls `workbench.action.workingArea.reopenClosedEntry`.
  - `{ id: string; type: "openSession"; checkout: Checkout; session: { sessionId: string; agent: "omp" | "agy"; brokerId?: string; origin?: "bg" | "fg"; mode: "recover" | "attach" | "resume"; takeover?: boolean } }` -> launches Working Area tile + Project Terminal recovery.

### 3. `phub open` CLI Flags (`client/phub/cli.py`)
```text
phub open <slug> \
  [--machine <machine>] \
  [--editor <editor>] \
  [--session <uuid-or-prefix>] \
  [--attach | --no-attach] \
  [--resume [<uuid-or-prefix>]]
```
- `--session <id>`: resolves exact session (from local `asess list --global --all --json` first, then Agent Tracker `/api/sessions` if configured) -> targets that session's exact `machine` + `cwd` (including `.worktrees/<topic>`!) and emits a `WorkingAreaLaunchRequest` v2 (`session: { mode: "recover", ... }`) via Hub Notifier's local `editor-bridge.json` WebSocket when available (zero popup!) or `vscodium-insiders://working-area/open?request=...` fallback.
- `--attach` *(default on VSCodium Working Area opens unless `--no-attach`)*: sets `autoAttachDetached: true`.
- `--resume [<id>]`: if `<id>` is omitted, picks the most recent exited `omp`/`agy` session in the resolved checkout; launches with `session: { mode: "resume", ... }`.

---

## Ordered Implementation Steps

1. **Upgrade `workingArea.ts` & `open.ts` for `WorkingAreaLaunch` v2:**
   - Update `WorkingAreaCapabilities` to detect `version >= 2 || c?.sessionRecovery === 1` while keeping backwards compatibility with v1 VSCodium builds.
   - Extend `nativeLaunchRequest(...)` to pass `autoAttachDetached: true` on default project opens and `session: { ... }` on session-targeted opens.
2. **Refactor `EditorRouting` (`vscode/src/editorRouting.ts` & `editorRoutingRules.ts`):**
   - Add `harness`, `broker_alive`, `broker_session_id`, `surface`, and `recovery_mode` to `OpenRequest`.
   - Replace `vscode.openFolder(uri, { forceNewWindow: true })` with Working Area tile routing whenever `supportsWorkingArea` is true and `multiplexer.openFoldersInWorkingArea !== "off"` (falling back to `openFolder` only in stock VS Code or when Working Area routing is `"off"`).
   - Implement `attach_asess` and `resume_exited` execution inside the tile's Project Terminal, removing the `"Project opened, but this session has no verified persistent attachment capability"` failure branch for `agy`/`omp` sessions!
3. **Add Start Page "Recently Closed" Strip & Session-Aware Project Open (`startPage.ts` + `web/src/`):**
   - Wire `closedHistory` and `reopenClosed` in `startPage.ts`.
   - Render a compact collapsible **Recently Closed** bar near the top of `OpenPage.tsx` (hidden when empty or outside VSCodium Working Area) showing closed Working Areas (`N projects: a, b, c`) and closed Project Tiles with 1-click **Restore**.
   - On `Card.tsx` / `OpenWithDialog.tsx` (using existing `trackerLook.ts` session summary feed + local `asess list --json` / `--exact-cwd` bridge):
     - Default click -> `autoAttachDetached: true` on resolved primary checkout.
     - Dropdown / chip actions -> list live sibling `.worktrees/<topic>` / remote checkouts (`Reattach in <worktree/machine>`) and recent exited sessions (`Resume <agent>: <title>`).
4. **Extend `client/phub/cli.py` (`cmd_open`):**
   - Add `--session`, `--attach` / `--no-attach`, and `--resume` flags; prefer local `editor-bridge.json` authenticated WebSocket handoff when Hub Notifier is running on this desktop so CLI `phub open --session ...` opens without a modal trust dialog, falling back to `vscodium-insiders://working-area/open?request=...`.
5. **Bump Extension Version & Update Docs/CHANGELOG:**
   - Update `CHANGELOG.md` and `README.md`, run extension + web + Python CLI test suites.

---

## Caveats, Pitfalls & Per-Case Escalation Branches

- **Pitfall 1 — VSCodium v1 vs v2 capability skew during rollout:**
  - *Problem:* Until the rebuilt VSCodium binary (Phase 03) is installed, an updated `itcups.project-hub` extension could run inside a `version: 1` VSCodium build whose `parseWorkingAreaLaunch` strictly rejects unknown keys (`Object.keys(value).some(key => !keys.includes(key))`)!
  - *Decision branch:* Always check `WORKING_AREA_CAPABILITIES` (`c.version >= 2 || c.sessionRecovery === 1`) before adding `version: 2`, `session`, or `autoAttachDetached` keys to `nativeLaunchRequest`! On a v1 host, gracefully omit v2-only keys instead of throwing `'Invalid working-area launch fields'`.
- **Pitfall 2 — Remote-SSH `asess recover` execution context:**
  - *Guardrail:* When `own.authority` is `ssh-remote+itcupsserver`, any terminal created inside that tile's remote extension host **already runs its PTY natively on `itcupsserver`**! Do **not** wrap `createTerminal` in `ssh itcupsserver ...` (which would double-SSH from `itcupsserver` back to itself); only `execFile` takeover side-channels running from a *local* UI host need SSH, whereas a terminal created inside the remote workspace runs `asess recover` directly on `itcupsserver`.
- **Escalation branch:** Remember `vscodium` `docs/usage.md` notes that automatic Hub extension updates are disabled in the custom Working Area portable profile so unpublished builds aren't overwritten — coordinate packaging the updated `.vsix` into VSCodium's bundled extension install / Hub release as part of rollout.

### Explicit Anti-Patterns ("Do Not…")
- **Do NOT** emit `version: 2` fields to a `version: 1` `parseWorkingAreaLaunch` host without checking `supportsSessionRecovery(capabilities)`.
- **Do NOT** open sibling `.worktrees/<topic>` tiles on a plain primary **Open Project** click — keep sibling worktree sessions strictly in the badge/dropdown until clicked.

---

## Automated Regression Tests & Verification Cues

1. **Extension, Web & CLI Tests (`project-hub`):**
   - `vscode/src/editorRouting.test.ts` & `editorRouting.consumer.test.ts`:
     - `attach_asess` (`agy` & `omp`), `resume_exited` (`agy` & `omp`), and `attach_native_host` routing into Working Area + Project Terminal; Starter host (`cwd == ""`) claiming and launching a project tile; capability-gated v1 fallback.
   - `vscode/src/workingArea.test.ts` & `web/src/host/workingArea.test.ts`:
     - v1 vs v2 capability detection and `nativeLaunchRequest` serialization.
   - `vscode/src/startPage.test.ts`:
     - `closedHistory` and `reopenClosed` bridge roundtrips.
   - `client/tests/test_open_whoami.py`:
     - `phub open slug --session <uuid>`, `--attach`, `--no-attach`, and `--resume` argument parsing, worktree checkout resolution, and `editor-bridge.json` vs URI fallback.
2. **Verification commands:**
   - Run `npm --prefix web test`, `npm --prefix vscode test`, and `pytest client/tests/test_open_whoami.py client/tests/test_cli.py -q`.
   - **Failure cue:** If `editorRouting` tests fail with `"Unsupported working-area request version"`, check that the test mock's `WorkingAreaCapabilities` advertises `version: 2, sessionRecovery: 1`.
