# Working-area workflows and companion launch integration

- **Status:** pending — owner review required before implementation or worker dispatch.
- **Created:** 2026-11-30
- **Owner:** main VSCodium session; coordinates companion workers and final integration.
- **Scope:** live docking, whole-window combine/detach, discoverable project/terminal actions, and project-hub / hub-notifier launch integration including phone-to-PC through agent-tracker.
- **Authorization now:** write this plan and worker contracts. No implementation workers started; no feature, installation or service changes made by this planning task.
- **Owner safety instruction:** do not close, terminate, restart, reload or disrupt existing VSCodium instances; the owner is actively working in them. Ask first if any step requires them closed. Only explicitly task-created isolated fixture instances may be closed autonomously. This restriction also applies to installers/updaters and worker subprocesses.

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
| Live docking | Preserve original project/runtime, dirty buffers, running process and extension state. Several tiles can belong to one runtime. |
| Drop semantics | Same-project center drop nests the supported surface; edge drop creates an independent layout tile. Reject cross-project center drops with a reason; global edges preserve source ownership. |
| Window combination | Move the whole live project/window including internal groups, views, terminals and dirty editors. Close source only after successful handoff. Support detaching back. |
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
| [01 Launch contract and VSCodium entry points](phase01_launch-contract.md) | pending | Main | Owner review |
| [02 Shared-runtime surfaces and docking](phase02_runtime-surfaces-and-docking.md) | pending | Main | 01 identity contract |
| [03 Live window combine/detach](phase03_live-window-combination.md) | pending | Main | 02 ownership/lifecycle model |
| [04 Project Hub worker](phase04_project-hub-worker.md) | pending | project-hub worker | Frozen 01 contract |
| [05 Notifier worker](phase05_notifier-worker.md) | pending | hub-notifier worker | Frozen 01 contract; 06 for end-to-end relay |
| [06 Tracker worker](phase06_tracker-worker.md) | pending | agent-tracker worker | Frozen 01 contract |
| [07 Integration and installed smoke](phase07_integration.md) | pending | Main | All implementation phases |

After 01's public contract is frozen, 04–06 are independently implementable in one worker wave while main works on 02–03. Notifier targets the frozen relay schema while Tracker implements it; this is not permission to claim a mock relay as final proof. Main owns every shared contract amendment and communicates it to all consumers.

## Dispatch and handoff rules

Each companion phase is a standalone assignment. At dispatch resolve the project checkout by its Project Hub slug, load its applicable context/lessons, inspect current changes and select the installed approved provider/task route. No model or worker IDs are guessed here. Maximum three concurrent companion workers. Main alone spawns. Use provider-neutral .worktrees/<topic> from local HEAD when isolation is required; retain unrelated work. Do not stage/reset the ignored nested vscode repository wholesale; main retains baseline-relative patch generation in patches/90-project-multiplexer.patch.

Workers own only their named repo/files, do not edit this plan or other repos, do not spawn, commit, publish, install or deploy. Skip repeated build/lint/test/format loops mid-flight; perform one focused final check pass after edits. Return changed paths, actual check commands/results, contract versions, source identity, limitations and exact required integration action. Main reviews/integrates, performs proportionate independent review and commits verified changes explicitly by path. Accounting uses supported tracker tooling and real native identities; unknown fields remain unknown.

## Look pages

A later look page will review split-button/menu organization, docking previews and combine/detach affordances using five projects at 3440×1440. Offer a comparison of the shared-chrome layout and Global project rail + local sidebars where those affordances differ; preserve the owner's earlier requested variant. This is interaction review, not authorization to replace the previously accepted layout. No new page built or published during this planning task. Record source, private URL/version/expiry and owner feedback here when available.

## Verification and completion

Phase 07 owns real cross-project acceptance. Unit/contract tests supplement but do not replace installed changed-path smoke. No passing claim based only on scaffolds, matching payloads or worker reports. Known implementation defects return to their owner; unperformed environments remain explicit limits, not fabricated passes. Use the native completion validator before final implementation closure.

## Review and next gate

Owner reviews this plan, especially the runtime/surface cutover, public launch contract and worker ownership. Only after implementation authorization does main finalize 01 and dispatch companion workers. No implementation is started by accepting the interview's delegation preference alone.
