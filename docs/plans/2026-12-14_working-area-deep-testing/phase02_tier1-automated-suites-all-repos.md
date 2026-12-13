# Phase 02: Tier-1 Deep Automated Suites & Bug Fixes (`vscodium`, `project-hub`, `hub-notifier`)

## Context & Goal

Before spending time debugging multi-process E2E harnesses, establish comprehensive, fast, deterministic Tier-1 automated coverage across all three repositories (`vscodium`, `project-hub`, `hub-notifier`), using combinatorial/pairwise test design (`project-testing/scripts/pairwise_matrix.py`) for multi-parameter input matrices, and fix every confirmed defect surfaced at Tier 1.

## Scope & Non-Goals

- **In scope:**
  - `vscodium`: Pure-Node, real Electron main-process, and real Electron renderer suites covering default opens, Working Area launch/reuse/`newInstance`/resource/agent consent, terminal drag/docking/transfer/rollback (all 4 quadrants' logic & guards), and project combine/detach/journal/recovery state machines.
  - `project-hub` (`phub path project-hub`, `vscode/` + `web/src/host/`): Unit tests covering Start Page/Sidebar/Switcher launch dispatch, normal/Ctrl/Shift/Alt modifiers, `newInstance`, exact `resourceUri`, `omp`/`agy` locations, external `vscodium-insiders://working-area/open` links, Remote-SSH `sshAliases`/offline fallback, non-Working-Area fallback, and Tracker `EditorRouting` compatibility.
  - `hub-notifier` (`phub path hub-notifier`, `app/`): Flutter unit/widget tests covering explicit open choices, Ctrl/Shift/Alt modifiers, desktop/phone v1 relay capabilities, `workspaceUriFromLink` / Working Area URL generation, standard-editor guardrails, and cross-repo parity vectors against VSCodium's `parseWorkingAreaLaunch`.
- **Out of scope:** Multi-window live Electron private-desktop runs (Phases 03–04) and live SSH connections to `homeserver` (Phase 05).

## Codebase Anchors

- **`vscodium`:**
  - `vscode/test/unit/electron-main/index.js` and `vscode/test/unit/electron/index.js`
  - `vscode/src/vs/platform/multiplexer/test/common/{multiplexerCli,multiplexerLayout,multiplexerLayoutReflow,tileBackupRecovery,workingAreaLaunch}.test.ts`
  - `vscode/src/vs/platform/multiplexer/test/electron-main/{projectCombinationJournal,multiplexerOverlay,runtimeUnload,tileRetry,sshRestoreHostIdentity,projectRestoreScheduler}.test.ts`
  - `vscode/src/vs/workbench/electron-browser/multiplexer/{workingAreaDocking,workingAreaSurfaces,projectCombination.contribution,projectTerminalHandoff,projectEditorState,multiplexer.contribution}.ts`
  - `vscode/src/vs/workbench/contrib/terminal/test/browser/terminalProcessManager.test.ts` and `test/electron-browser/localTerminalBackend.test.ts`
- **`project-hub` (`phub path project-hub`):**
  - `vscode/src/{hub,workingArea,open,editorRouting,editorRoutingRules,sidebar,startPage,switcher}.ts`
  - `vscode/src/{workingArea,open,editorRouting,editorRoutingRules}.test.ts`
  - `web/src/host/{launch,workingArea,vscode}.ts` and `web/src/host/{launch,workingArea}.test.ts`
- **`hub-notifier` (`phub path hub-notifier`):**
  - `app/lib/open/{launch_intent,opener,open_checkout,actions,editor_focus}.dart`
  - `app/lib/data/editor_requests.dart`
  - `app/test/{launch_capabilities_test,launch_intent_test,open_test,editor_requests_test,shared_vectors_test,parity_integration_test}.dart`

## Caveats & Edge Cases

- **Real Electron runner requirement in `vscodium`:** Renderer/DOM tests (`workingAreaDocking`, `terminalProcessManager`, `projectEditorState`) must run on `vscode/.build/electron` (`vscode/test/unit/electron/index.js`), and main-process suites on `vscode/test/unit/electron-main/index.js`, never mocked pure-Node shims that hide real Electron `WebContents` or DOM `DataTransfer` behavior.
- **Cross-repo contract drift:** `project-hub` (`nativeLaunchRequest`), `hub-notifier` (`LaunchIntent` / `opener.dart`), and `vscodium` (`parseWorkingAreaLaunch` / `parseWorkingAreaLaunchUri`) all speak Working Area launch schema v1. Pay special attention to Windows drive-letter `file:///R:/...` encoding, `vscode-remote://ssh-remote+alias/path` percent-encoding (`%2B` vs `+`, `@`, spaces, Unicode), and `resourceUri` authority matching.
- **`EditorRouting` in Working Area tiles:** Check `project-hub`'s `vscode/src/editorRouting.ts` carefully — each tile runs its own extension host and registers a `WindowRow` with `window_id`, `editor`, `profile`, `machine`, `authority`, `cwd`, and `active_at`. Verify how `exactWindow()`, `focus()` (`asExternalUri` / URI handler), and `waitForDestination()` behave when multiple Working Area tiles are open inside one host process (e.g., whether `window.state.focused` or `uriHandler` routes to the right tile!).
- **Terminal docking DOM edge cases:** Test the 48px edge threshold (`workingAreaDocking.ts:52`), header height exclusion (`TILE_HEADER_HEIGHT`), `localNestedDrag` on `.project-area-file`, missing `OWNER_MIME` (standalone -> Working Area drop), mismatched `OWNER_MIME` (cross-project center drop vs. edge drop), and `WORKING_AREA_TILE_MIME` vs. `PROJECT_HANDLE_MIME` isolation.
- **Project combination edge cases:** Test `prepareProject` / `commitProject` / `cancelProject` / `recoverProject` guards: mismatched `processId`, workspace changed between prepare and commit, duplicate project already in Working Area or already in standalone window (for detach), concurrent combine/detach rejection, dirty-editor veto/rollback, `terminal.transfer.token` scrubbing on settlement, and generation-loss recovery opening untitled buffers without spawning substitute shells.

## Potential Gaps & Pitfalls (with Recommendations)

1. **Pitfall: `workingAreaDocking.ts` currently has no dedicated renderer unit suite.**
   - Every drag/drop regression in docking currently requires a full private-desktop smoke run to catch.
   - **Recommendation:** Add a focused real-Electron renderer test suite (`vscode/src/vs/workbench/electron-browser/multiplexer/test/workingAreaDocking.test.ts`) dispatching real `DragEvent` + `DataTransfer` across all 4 terminal-drag quadrants' drop zones, verifying exact `dockSurface` commands, `nestResource` calls, and rejection notifications.
2. **Pitfall: `EditorRouting` in `project-hub` may assume 1 OS window = 1 extension host.**
   - Inside a Working Area, multiple tiles share one OS `BrowserWindow` (`host`), each with its own `WebContentsView` and extension host. Focusing or routing via `${uriScheme}://itcups.project-hub/editor-focus/...` might hit the wrong tile or time out if not properly tested.
   - **Recommendation:** Audit `editorRouting.ts` and `urlService.ts` / `urlHandler` routing in Tier 1 and add unit tests for multi-tile `WindowRow` disambiguation before exercising it live in Phase 03.
3. **Pitfall: Cross-repo vector divergence between Dart (`hub-notifier`), TypeScript (`project-hub`), and TypeScript (`vscodium`).**
   - Subtle URI encoding differences (e.g., Windows drive letters, remote SSH host aliases with `@` or `:`, query encoding of JSON `request=...`) break end-to-end launches silently.
   - **Recommendation:** Cross-check `hub-notifier`'s `shared_vectors_test.dart` and `opener.dart` URI outputs directly against `vscodium`'s `parseWorkingAreaLaunchUri` test vectors and add missing edge vectors (Windows paths with spaces/Unicode, Remote-SSH paths, `resourceUri`, `omp`/`agy` agents, `newInstance`, `focus:'preserve'`).
4. **Pitfall: `vscodium` test runner invocations on Windows.**
   - Always invoke `python.exe` (never `pythonw.exe`) and native `git.exe`, and keep commands strictly headless (`CREATE_NO_WINDOW`) without spawning nested PowerShell.

## Ordered Implementation Steps

1. Run existing baseline suites in all three repos (`vscodium` Node + Electron-main + Electron-renderer; `project-hub` `vscode/` + `web/` tests; `hub-notifier` `flutter test`) and record baseline counts.
2. Generate pairwise test matrices (`project-testing/scripts/pairwise_matrix.py`) for:
   - Default & Project Hub open parameters (`entry_point × config_mode × destination × focus × workspace_type × already_open_state × resource_or_agent`),
   - Terminal & project drag parameters (`drag_kind × source_container × target_container × drop_zone × dirty_or_live_pty × outcome_branch`).
3. Add/expand reusable Tier-1 automated suites:
   - `vscodium`: `workingAreaDocking.test.ts` (renderer), `projectCombinationFlow.test.ts` (main-process orchestrator guards & rollback/recovery), and expanded `workingAreaLaunch.test.ts` (URI/agent/resource/Windows+SSH vectors).
   - `project-hub`: expand `workingArea.test.ts`, `open.test.ts`, `editorRouting.test.ts`, and `web/src/host/launch.test.ts` covering all click modifiers, `newInstance`, `resourceUri`, `omp`/`agy`, offline/non-WA fallback, and multi-tile `EditorRouting`.
   - `hub-notifier`: expand `launch_intent_test.dart`, `open_test.dart`, `launch_capabilities_test.dart`, and `editor_requests_test.dart` covering parity vectors with VSCodium's `parseWorkingAreaLaunchUri` and Remote-SSH checkout URIs.
4. Fix every confirmed defect uncovered across `vscodium`, `project-hub`, and `hub-notifier`, adding regression tests for each fix.
5. Re-run all Tier-1 suites across all three repos and confirm 0 failures.

## Verification Checks

- `vscodium`: `npm run compile-client`, `npm run test-node` (fork suites), real Electron main-process suite (`vscode/test/unit/electron-main/index.js`), and real Electron renderer suite (`vscode/test/unit/electron/index.js`) — all green.
- `project-hub`: `vscode/` and `web/` automated test suites — all green.
- `hub-notifier`: `flutter test` in `app/` — all green (use `wrap.py` if run approaches 2+ min).
