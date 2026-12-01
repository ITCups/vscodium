# Phase 05 — Hub Notifier worker contract

- **Status:** done; worker implementation/review repairs and parent authentic receiver/relay smoke complete. Native editor/provider and installed rollout checks remain phase 07.
- **Mode:** implement after parent review and frozen Phase 01 contract.
- **Repository:** hub-notifier; resolve current checkout at dispatch.
- **Parent:** [Working-area integration](README.md).
- **Integration dependency:** Phase 06 relay; implementation can proceed against its frozen schema in parallel.

## Objective and owned scope

Implement actual Open in VSCodium actions in desktop popups, project/feed/thread buttons and phone-to-PC requests. Own app/lib/ui/widgets/open_button.dart, notify/{desktop_popup,note_service}.dart, open/{actions,opener,open_checkout}.dart, desktop/terminal.dart, app.dart, API/data/preferences/settings paths reached by references, associated tests/shared fixtures and README.md/CHANGELOG.md. No VSCodium/Hub/Tracker edits or parent-plan edits.

## Required changes

- Reuse existing split-button/Shift-repeat interaction. Plain opens/reuses the VSCodium working area; additional menu actions and Ctrl preserve-focus / Alt standalone / Shift repeat use the parent contract. Make popup and thread paths converge on typed launch intent without losing exact folder/machine metadata.
- Add real VSCodium editor selection/protocol support while retaining explicit standard VS Code options. Do not indiscriminately append windowId=_blank to working-area requests. Preserve exact session/worktree paths when resolving machine/SSH metadata and fallback checkout rules; update shared fixtures with project-hub ownership.
- Replace Codex/Codex-Kimi launch choices with OMP and AGY. OMP exists as a low-level terminal provider but is not wired into the current action dispatcher. AGY executable/profile launch setup must be discovered for the target, not assumed or installed. Do not launch provider sessions as part of a build/test without an authorized isolated fixture.
- Run OMP/AGY inside VSCodium, not a detached OS terminal. Each action offers Default terminal location or Project Terminal tab (nested, not global). Create a dedicated terminal/session in the exact target project/machine, never inject into an unrelated busy shell. Preserve existing configuration/accounts/models; missing tools produce explicit errors.
- Phone-to-PC sends the frozen editor/destination/focus/agent/placement intent through the authenticated relay; the receiving desktop uses the same dispatcher as local UI. Touch devices have explicit menu options, not modifier-only features. Preserve current desktop-target selection behavior.
- Migrate saved last-choice values when removed Codex choices are encountered, without running a replacement agent silently. Unsupported old/unknown agent requests fail explicitly; no revived Claude/resume behavior.

## Constraints, checks and handoff

Do not close, terminate, restart, reload or disrupt existing VSCodium instances: the owner is working in them. Launch tests only against isolated task-owned fixture instances/profiles, not the default live working-area window. Ask main to obtain permission before any step needs the owner's instances closed.

No workers, commits, publication, builds of unrelated platforms, installer execution, remote deployment or cross-repo writes. Respect applicable Windows headless launch safety at every child process. Skip mid-flight repeated build/lint/test/format loops; run focused final checks once edits settle. Exercise actual popup and thread dispatch, preferences, exact local/remote paths, modifier/menu equivalence and forwarded request handling. Parent performs final installed end-to-end proof with real VSCodium/relay; fixture echo is not that proof.

Return changed paths/source identity, frozen contract version, check commands/results, UI evidence, documentation updates and precise integration dependencies. Do not claim OS URL handoff proves remote runtime or agent readiness. Report inaccessible launch setup rather than substituting another executable/provider.

## Parent verification

Worker final focused run reported 48 passing tests and no analysis issues after menu, chooser and preserve-focus repairs. Parent ran the authentic Dart TrackerApi/LiveBackend/OpenRequest/runOpen/DesktopOpener against the real isolated Uvicorn relay (tracker 3694): project checkout, exact session folder, remote unregistered worktree, unchanged AGY project intent and standard VS Code behavior passed; conflicting session launch rejected and disconnect withdrew capability. Final OS handoff used the existing URI recording seam, never an installed receiver. Receipt: `_review/notifier-working-area-smoke/runs/f564660f-45d3-44a9-ba50-8d740b90c279/result.json` in the parent project. No GUI singleton, owner window, provider process, physical phone or deployed service was contacted; missing AGY executable remains a native-editor integration limit.
