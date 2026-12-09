# Working-area workflows and companion launch integration

- **Status:** done — local implementation, packaged/installed verification and independent completion audit complete; companion server/Notifier deployment was not performed.
- **Created:** 2026-11-30
- **Owner:** main VSCodium session; coordinates companion workers and final integration.
- **Scope:** live docking, whole-window combine/detach, discoverable project/terminal actions, and project-hub / hub-notifier launch integration including phone-to-PC through agent-tracker.
- **Authorization now:** resume approved implementation and isolated verification. Existing owner windows remain untouched; ask before installation requiring their closure.
- **Owner safety instruction:** do not close, terminate, restart, reload or disrupt existing VSCodium instances; the owner is actively working in them. Ask first if any step requires them closed. Only explicitly task-created isolated fixture instances may be closed autonomously. This restriction also applies to installers/updaters and worker subprocesses.

## Paused checkpoint — 2026-12-01
This is a historical recovery checkpoint, superseded by the completed phase table and Outcome below. Its unverified/uncommitted statements describe the pause on2026-12-01, not current implementation status. Later evidence records compilation, native/installed checks and integration commit38d3d53; do not resume or rebuild from this checkpoint merely because it remains preserved here.


- **Resume source:** actual nested `vscode/` working tree plus explicit 140-file baseline-relative `_review/working-area-integration-smoke/checkpoint-2026-12-01.patch`, SHA256 `4b00b01e7e5d90932468756eab8709ec8d307fe2097511d52cc9a26cb333afd5`. The tracked `patches/90-project-multiplexer.patch` is still the older feature patch; do not treat it as current or stage the entire nested repository. Unrelated user changes remain in place.
- **Verified:** shared-runtime file/terminal/view promotion and return, actual DOM terminal docking, versioned launch boundary tests, companion source/receiver/relay checks and five-project ultrawide mockups. Last full compile passed before the latest review repairs. Companion local commits: Hub `354b85f`, Notifier `070c475`, Tracker `ac22bb7`; no deployment or new owner installation.
- **Latest native regression:** `runs/eed16369-9119-4d96-a95f-adc064f36f95/result.json` under the smoke directory proved a repeated `newWindow` request reused window 2 and requested native focus despite preserve. Its cleanup receipt confirms task Job closed and protocol handler unchanged. No fixtures/builds are running; shared managed browser service is not stopped.
- **Unverified repairs retained:** fresh-workspace native option bypasses existing-window deduplication only for explicit working-area standalone/detach calls; standalone verifies actual workspace/authority/profile and marks only owned windows provisional. External consent now names/asks about exact resource as file-or-directory and agent target. Final destination seal runs after all native owner/state queries and returns without async epilogue. These changes have NOT been compiled or smoke-tested.
- **Next on authorized resume:** inspect this checkpoint and later peer changes; compile once; refresh the isolated app; prove standalone duplicate creation/preserve-focus, exact native dirty-close Cancel, successful combine/detach same-PID roundtrip and the repaired consent boundary. The new Electron save-confirm fixture has syntax checks only; do not repeat delayed-service method monkeypatching. Integrate validated owned patch/docs, then package/install without affecting owner windows and perform final completion review.
- **Coordination:** Hub session `01a22b6c-8ddb-713c-87f5-e4a173946300` owns its newly authorized project-state sync implementation. This session has no Hub edits; coordinate before any Hub rebuild/install. Handoff 76 received/replied through native injection. Original passive message 644 delivery investigation is separate; do not infer its model-visible receipt from queue acceptance.
- **Safety history:** earlier fixtures touched default shared storage and auto-registered their dev executable as protocol handler. Shared-data now explicit; protocol methods blocked and handler invariance independently checked. Handler repaired to verified installed Start Menu target; exact pre-fixture value unknown. Do not roll back shared DB or close/reload/focus existing owner instances. No pending permission to resume was inferred.
- **Commit state:** latest native implementation remains uncommitted because review repairs are unverified. The retained checkpoint captures only explicitly owned source files; do not advertise it as a verified build or overwrite the running installation.

Owner subsequently instructed “continue”. Reverse applicability of the saved 140-file checkpoint against current nested source passes; retained owned changes match. Resume with compilation and the bounded native scenarios above, preserving the pause checkpoint as historical recovery evidence.

## Context and inspected evidence

The preceding multiplexer implementation is complete; this is a new feature plan, not a reopening of its accepted verification limits. Current global tiles each create a separate sandboxed workbench runtime. Tile headers only accept same-layout tile IDs. Ordinary terminal drag payloads already participate in the native editor resolver and nested Project Area routing; actual installed physical dragging has not been verified in this analysis.

Inspected VSCodium paths: electron-browser/multiplexer/multiplexer.contribution.ts under vscode/src/vs/workbench; contrib/projectArea/browser/{projectAreaEditor,terminalUtilityEditor}.ts; browser/parts/editor/{editorGroupView,editorDropTarget}.ts; contrib/terminal/browser/{terminalMainContribution,terminalService}.ts; platform/multiplexer/{common/multiplexerCommands,electron-main/multiplexerMainService,electron-main/tileWorkbenchView}.ts under vscode/src/vs.

Project Hub (project-hub): vscode/src/hub.ts resolves targets then calls vscode.openFolder; web/src/components/Card.tsx maps Ctrl/Cmd/Alt/middle-click to newWindow. docs/reference/open-checkout.md owns checkout rules and shared vectors. server/project_hub/open_rule.py recognizes only VS Code/Insiders schemes. The inspected shipping VSCodium product uses vscodium-insiders.

Hub Notifier (hub-notifier): app/lib/ui/widgets/open_button.dart has ordinary and thread split buttons; app/lib/notify/desktop_popup.dart has a separate popup button. app/lib/open/{actions,opener,open_checkout}.dart implement requests, launch and exact-folder rules; app/lib/app.dart dispatches local and relayed opens. DesktopOpener currently appends windowId=_blank. terminal.dart under app/lib/desktop already declares omp, but current action dispatch does not expose it. AGY is not on this planning tool process PATH; its real configured launcher must be discovered, not installed/substituted speculatively.

Tracker (agent-tracker): app/appapi.py OpenIn/post_open validates and forwards phone-to-PC requests. Its inspected action literal differs from current Notifier Codex values. This is a local source mismatch, not proof about the deployed server; reconcile source/deployment identities before rollout.

## Owner decisions

| Topic | Agreed behavior |
|---|---|
| Default VSCodium open | Append to existing working-area window, creating it if absent. No recurring destination prompt; ordinary windows are untouched. |
| Launch controls | Primary button plus additional menu actions and modifier-click shortcuts. |
| Ctrl-click | Append/reuse immediately while keeping Project Hub visible/focused. No collect-then-open selection step. |
| Shift-click | Repeat last menu action, preserving Notifier's existing convention and extending it consistently. |
| Alt-click | Open a standalone project window. Explicit menu equivalent always available. |
| Already open | Reuse matching checkout/workspace URI, remote authority and profile; explicit Open another instance remains available. |
| Ordinary VS Code host | Preserve host-native default. Add explicit Open in VSCodium actions; do not send unsupported commands to VS Code. |
| Live docking | Preserve original project/runtime and live state where supported. For existing content that requires recreation, explain exactly what restarts and obtain explicit confirmation first; cancel leaves it unchanged. Several tiles can belong to one runtime. |
| Drop semantics | Same-project center drop nests the supported surface; edge drop creates an independent layout tile. Reject cross-project center drops with a reason; global edges preserve source ownership. |
| Window combination | Move whole project/internal layout; use live handoff where supported. Owner amendment permits explicitly confirmed recreation for unsupported existing windows/views, never silently or labeled as lossless. Close source only after successful handoff and dirty/terminal checks. Support detaching back. |
| Duplicate live combine | Refuse when a matching project instance already exists in destination; both windows remain unchanged until the owner closes one. No silent state merge. |
| Notifier reach | Desktop popups, feed/thread/project buttons, and phone-to-PC launch requests. Preserve exact session/worktree paths. |
| Agent choices | Replace Codex/Codex-Kimi launch choices with OMP and Antigravity CLI (agy). Do not remove sessions, change accounts/models, or resurrect Claude actions. |
| Agent placement | Run inside VSCodium. Offer Default terminal location (terminal.integrated.defaultLocation) and Project Terminal tab. The latter is nested, not an automatic global tile. Live dragging can subsequently promote it. |
| Delegation | This session coordinates bounded companion workers, owns VSCodium and integration. |
| Next artifact | Written plan/contracts first, later visual review before finalizing new UI. |

Independent terminal tiles and move-to-working-area commands remain in scope for ordinary terminal docking. Agent launch placement does not remove those capabilities. Add discoverable + Project, recent-project and multi-folder append controls, file/view promotion, keyboard/menu equivalents, placement previews and detach commands from the original workflow discussion.

## Invariants and scope boundaries

- Separate runtime identity, project ownership, surface identity and placement. A layout operation must not create another extension host or shell simply to display a surface elsewhere.
- Reuse real native editor/view/terminal ownership and lifecycle. Do not copy webview HTML, share unsafe renderer globals, or pretend reopening a folder is a live move.
- Preserve sandbox, exact-sender IPC validation, remote authority, selected profile, storage/backup ownership, crash recovery and all-before-any-will dirty checks.
- Combine live windows within the same supported running installation. Different installations or isolated application processes receive a clear unsupported explanation, not a fake successful combine.
- Dragging the OS title bar alone is not a portable app drag payload. Provide a draggable project handle and Combine into Working Area command/menu; detachment is the reverse operation.
- Agent requests contain an allowlisted provider identity, not arbitrary command strings. Resolve executable/profile setup on the target machine; missing tools fail visibly without fallback to another provider.
- Opening alone reuses a project; an explicit Run OMP/AGY action creates a new terminal/session without writing into an unrelated busy shell.
- No additional platform/device/public-release requirements are assumed. Preserve existing platform behavior in affected shared code. Installation, publication and remote rollout are performed only within the eventual implementation task's authorized scope, with recovery records.

## Phases and ownership

| Phase | Status | Owner | Dependency |
|---|---|---|---|
| [01 Launch contract and VSCodium entry points]([COMPLETED]_phase01_launch-contract.md) | done — native launch, disclosure and installed binding verified | Main verified | Owner approved |
| [02 Shared-runtime surfaces and docking]([COMPLETED]_phase02_runtime-surfaces-and-docking.md) | done — real native/DOM docking smoke | Main verified | 01 identity contract |
| [03 Live window combine/detach]([COMPLETED]_phase03_live-window-combination.md) | done — native Cancel and same-PID dirty-file/diff roundtrip | Main verified | 02 ownership/lifecycle model |
| [04 Project Hub worker]([COMPLETED]_phase04_project-hub-worker.md) | done — rebuilt VSIX included/activated in new portable install; server not deployed | Main verified | [Frozen contract](launch-contract.md) |
| [05 Notifier worker]([COMPLETED]_phase05_notifier-worker.md) | done — authentic client/relay smoke; not installed | Main verified | Frozen contract; 06 for end-to-end relay |
| [06 Tracker worker]([COMPLETED]_phase06_tracker-worker.md) | done — local commit `ac22bb7`; not deployed | Main verified | Frozen contract |
| [07 Integration and installed smoke]([COMPLETED]_phase07_integration.md) | done — shipping/installed workflows and independent completion audit | Main verified | All implementation phases |

After 01's public contract is frozen, 04–06 are independently implementable in one worker wave while main works on 02–03. Notifier targets the frozen relay schema while Tracker implements it; this is not permission to claim a mock relay as final proof. Main owns every shared contract amendment and communicates it to all consumers.

## Dispatch and handoff rules

Each companion phase is a standalone assignment. At dispatch resolve the project checkout by its Project Hub slug, load its applicable context/lessons, inspect current changes and select the installed approved provider/task route. No model or worker IDs are guessed here. Maximum three concurrent companion workers. Main alone spawns. Use provider-neutral .worktrees/<topic> from local HEAD when isolation is required; retain unrelated work. Do not stage/reset the ignored nested vscode repository wholesale; main retains baseline-relative patch generation in patches/90-project-multiplexer.patch.

Workers own only their named repo/files, do not edit this plan or other repos, do not spawn, commit, publish, install or deploy. Skip repeated build/lint/test/format loops mid-flight; perform one focused final check pass after edits. Return changed paths, actual check commands/results, contract versions, source identity, limitations and exact required integration action. Main reviews/integrates, performs proportionate independent review and commits verified changes explicitly by path. Accounting uses supported tracker tooling and real native identities; unknown fields remain unknown.

## Look pages

Interactive comparison source: `_review/working-area-workflows/look.json` and sibling HTML/CSS/JS. Both show five projects at 3440×1440: shared active-project chrome and **Global project rail + local sidebars**. Parent inspected both actual surfaces, independent sibling file promotion/return, pointer/keyboard sash resize, cancellation, review Focus/Interact and report export. These simulate workflows, not native acceptance. Local file sandbox blocks embedded previews in this Chromium configuration; use the HTTP/private hosted page or its 1:1 links.

Published [working-area workflows](https://pages.itcups-forge.ru/p/izt4-gMLYAdyTSmSPIlxMw/working-area-workflows/), v1, expires 2026-12-30, shared with nobody. Local source/capture/verification remain under `_review/working-area-workflows/`. This new private page replaced no existing page/version/service. Corrections publish a corrected retained version under the same URL; do not delete remote versions/data automatically. Withdrawals require an owner-authorized host action or configured expiry. Parent exercised report export with clearly marked smoke-only feedback, then reset it; no owner layout decision is inferred.

## Verification and completion

Phase 07 records native and installed changed-path evidence. Unit/contract tests supplement that proof. Independent completion audit found no demonstrated material implementation gap in the bounded paths inspected, while preserving provider, installed Hub modifier-click, OS dispatch, deployment and physical UI verification limits.

## Outcome

Approved implementation is complete and installed side-by-side. The [launch contract](launch-contract.md) is frozen and all companion source adapters are committed locally. Existing owner windows/profiles remain untouched. Notifier/tracker deployment was not performed. The [evidence ledger](evidence-ledger.md) retains decisions, native/installed receipts, independent reviews, failed attempts, safety incidents and exact installation undo ownership.

