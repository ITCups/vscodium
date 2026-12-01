# Phase 04 — Project Hub worker contract

- **Status:** done; implementation and repaired-consumer review complete; current VSIX included and activated in the new side-by-side portable editor. Hub server not deployed.
- **Mode:** implement, after parent review and Phase 01 wire-contract freeze.
- **Repository:** project-hub; resolve current checkout at dispatch.
- **Parent:** [Working-area integration](README.md).

## Objective

Integrate supported VSCodium opening across Project Hub extension, web and CLI while preserving authoritative checkout selection, exact paths, machine aliases, host compatibility and standard VS Code choices.

## Owned paths / evidence

vscode/src/{hub,open,startPage,sidebar,switcher}.ts and associated tests; web/src/components/Card.tsx, host/{types,vscode,links}.ts, shared open/state/UI settings and fixtures reached by references; server/project_hub/open_rule.py and relevant endpoint/tests; client/phub/cli.py and target/open tests; docs/reference/open-checkout.md, README.md, CHANGELOG.md. Discover any additional implementation files through references before editing. No edits to VSCodium, Notifier, Tracker or parent plan.

## Required behavior

- Explicit VSCodium editor/scheme support, matching the installed product and Phase 01 protocol. Update server rules, fallback rules and shared vectors together; never let unknown editor values silently become VS Code.
- In capable VSCodium: plain append/reuse activates; Ctrl append/reuse keeps Hub visible, allowing repeated immediate project opens; Shift repeats remembered menu action; Alt opens standalone. Menu equivalents, tooltips and keyboard access must agree. Apply frozen combined-modifier precedence. Keep launch focus through the shared sidebar/native runtime behavior, not just the webview click handler.
- In ordinary VS Code: preserve host-native default and existing standard opening; expose explicit Open in VSCodium actions. Detect capability, not merely product-name text.
- Web and phub can select VSCodium and use the public external adapter; keep other editors available. Native recent/project identity, local paths, remote aliases and worktrees stay correct. Multiple project append must not replace the whole workspace.
- Agent-run actions, where exposed by shared launch menus, use only the parent-defined OMP/AGY and placement contract; do not invent another shell launcher.

## Constraints and checks

Do not close, terminate, restart, reload or disrupt existing VSCodium instances: the owner is working in them. Use isolated task-owned fixture instances/profiles. If a step needs the owner's instances closed, stop that step and ask main to obtain permission first. Do not install/update extensions into the owner's running windows.

Use the actual frozen contract; request parent clarification if insufficient, never stub it. Preserve unrelated changes; use current project context/lessons. No worker spawning, commits, deployment, publication, extension installation or cross-repo writes. Skip mid-flight repeated builds/lint/tests/formatters; run focused checks once after the change set. Update meaningful behavior tests rather than source-text assertions. Exercise real extension/web/CLI changed paths using the actual supported development runtime where available; record any boundary requiring parent integration, without calling mocks end-to-end proof.

## Handoff

Return source identity, paths, exact contract version/examples, final check commands/results, documentation changes, limits and required integration actions. Parent owns final cross-project smoke, independent review, staging/commit and authorized rollout. Stop with a complete implementation or exact inaccessible prerequisite, not a fake fallback.

## Parent verification

Production web build and extension typecheck/build passed. Real Chromium at 3440×1440 exercised five immediate Ctrl appends, full Shift-repeat and Alt standalone override against a recording host bridge; no OS dispatch occurred. Receipt: `_review/working-area-integration-smoke/hub-ui-result.json` in the parent project. Focused checks passed: 16 web, one extension capability boundary, 22 CLI and 43 server tests (one upstream deprecation warning). Local VSIX packaging succeeded with existing wildcard-activation and missing-license warnings; no owner extension installation or reload, publication or deployment. Phase 07 owns installed runtime/receiver integration.

Final integration rebuilt/typechecked clean source HEAD `17986a3` after the peer released shared build ownership, preserving launch commit `354b85f`. The resulting VSIX activates in all five actual installed VSCodium project runtimes in the final phase 07 receipt. Existing owner's extension directory/windows were not updated or reloaded. This does not upgrade the earlier recording-bridge Ctrl-click check into an installed modifier-click proof.
