# Phase 07 — Cross-project integration and installed smoke

- **Status:** done; final owned patch, packaged/installed native workflows, current Hub VSIX and independent completion audit verified. Companion deployment not performed.
- **Parent:** [Working-area integration](README.md).
- **Depends on:** all implementation phases; active workers must finish before final build/check pass.

## Integration sequence

Review worker diffs against assignments and frozen examples. Keep one versioned contract and fixtures in their owning repos; propagate changes to every affected consumer. Verify actual worker evidence, preserve unknown execution/usage identity and track unresolved defects explicitly. Regenerate the outer VSCodium baseline-relative patch; never include unrelated nested-source edits. Update each repo's actual usage/config/operation docs and changelog conventions.

Perform proportionate independent code/security/lifecycle review before commits. Run one integrated build/check pass once changes settle; do not run several concurrent full desktop builds. Package/install only through inspected headless launch paths and keep the prior install/settings/extensions recoverable. Do not deploy phone/relay/server changes without reconciling source and live target state and recording exact changes/undo before acting.

**Live-instance safety:** the owner is actively using existing VSCodium windows. Do not close, terminate, restart, reload or disrupt any of them. Use isolated task-created application instances/user-data profiles and a task-owned relay receiver for smoke tests; do not let protocol/CLI dispatch attach to the owner's real working-area session. Close only proven task-owned fixtures. Inspect installer/update behavior before execution; if deployment would require existing instances closed or affect their running files, leave that step pending and ask the owner first. The product feature's eventual user-invoked source-window closure is not permission to close an owner's window during testing.

## Consumer-visible acceptance scenarios

1. Project Hub in VSCodium: open five projects into one ultrawide layout; Ctrl-click appends/reuses without dismissing or defocusing Hub. Plain focuses target; Shift repeats complete last menu action; Alt and explicit menu open standalone. Repeated open does not allocate duplicate runtimes. Standard VS Code retains its default and has explicit external VSCodium actions.
2. Direct desktop notification and feed/thread launch: append/reuse, exact worktree/subfolder/machine retained, no workspace replacement. Show accepted-vs-ready errors accurately. Phone-generated request traverses the real supported relay and receiving desktop dispatch to VSCodium; no requirement for a new physical phone if the agent can exercise the authentic API/receiver path safely. State what was and was not exercised.
3. OMP and AGY: both launch in a dedicated VSCodium terminal with the correct folder/machine and unchanged provider configuration. Exercise Default location and nested Project Terminal tab; do not confuse the latter with a global tile. Missing executable is an actionable failure. Never silently run an agent because an obsolete saved action was present.
4. Drag existing panel/editor terminal into project area and promote to global tile; preserve real process/session. Promote file and native extension view with owner labels and state. Cross-project center rejection and edge ownership are correct. Exercise actual surfaces/input/compositor and persistence, not only layout math.
5. Combine/detach a real live window with dirty files, multiple groups, view and terminal. Preserve identities and bytes. Duplicate combine refusal and cancel/failure leave both windows unchanged. Unsupported installation/process boundary gives clear failure, never a reopened copy labeled as moved.
6. Resize/spans/reflow, shared active chrome, keyboard/menu equivalents and project-close surface lifecycle still work. Existing file transfer/recovery and runtime unload invariants remain intact.

## Evidence and closure

Retain concise receipts, commands/results and native UI evidence in the existing review/evidence conventions. Distinguish source fixtures, installed shipping runtime, OS handoff, remote connection and human visual judgment. No blanket matrix of every device/platform is a default completion gate. Known required behavior failures are fixed, not waived by narrowing tests. Any material unavailable prerequisite is reported precisely; do not label partial implementation complete.

Use native completion validation against original task/interview decisions and these phases. Main alone integrates/stages explicit files, commits verified changes, and reports actual installation/publication/deployment state. Do not automatically publish releases or push because a worker finished. Update phase/plan status and prefixes only when implemented and checked.

## Final evidence and limits

The final installed receipt is `_review/working-area-integration-smoke/packaged-runs/e0cf062e-5822-4511-bcbe-0558971ff5f3/{result,cleanup}.json`: five actual project runtimes, active current Hub VSIX, dirty Unicode file promotion and original live terminal PID 51652 through promotion; normal quit exits 0. Package build and independent same-PID dirty-diff combine/detach pass separately. Exact installation/shortcut/protocol recovery state is in `_review/working-area-integration-smoke/side-by-side-install.json`. Old owner install/profile/windows remain untouched.

Independent completion audit supports implemented/installed local scope, not full production/physical acceptance. Installed Hub Ctrl-click was not exercised; production-web modifier and native public-launch proofs are compositional. AGY was unavailable on the inspected target, actual providers/remote connection/phone UI/OS URL dispatch/physical pointer/IME are not claimed. Notifier/tracker source adapters and authentic local network receiver path are complete but undeployed. Earlier isolation incidents, conservative signature veto and raw forced-exit failures remain in the parent ledger.
