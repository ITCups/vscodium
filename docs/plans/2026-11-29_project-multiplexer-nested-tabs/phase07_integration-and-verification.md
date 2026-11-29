# Phase 07 — Integration and verification

## Context and outcome

Integrate the completed phases without changing normal single-project windows. Verification covers the requested behavior and failure boundaries, not every VSCodium feature or platform. Finish with a packaged desktop smoke and the native completion-validation gate.

**Done when:** the multiplexer has discoverable entry points and current documentation; focused regressions pass; a packaged build exercises five local/SSH-capable project tiles plus regular file/extension/terminal/utility tiles, shared chrome, nested tabs, spanning/reflow, persisted layouts, restoration, dirty close and file transfer; all known implementation gaps are fixed or the plan remains incomplete.

## Files

### Modify
- `vscode/src/vs/code/electron-main/app.ts` and `main.ts` — final service/entry-point wiring only where already required by earlier phases.
- `vscode/src/vs/platform/windows/electron-main/windowsMainService.ts` — explicit multiplexer open path using existing window configuration/profile policy.
- `vscode/src/vs/workbench/browser/actions/layoutActions.ts` or the existing command registration owner — `Open Project Multiplexer` and layout commands.
- `vscode/src/vs/platform/environment/common/argv.ts` and the CLI help/localization owner — explicit `--multiplexer` entry without changing default launch behavior.
- `vscode/src/vs/workbench/contrib/multiplexer/common/multiplexerTelemetry.ts` — final allowlisted non-secret events only.
- `docs/usage.md` — opening projects, active-project UI, layout editing/persistence, nested tabs, shortcuts, close and file transfer.
- `docs/troubleshooting.md` — SSH queue/retry behavior, final connection errors, manual retry and state recovery.
- `docs/howto-build.md` — any new build/test prerequisite actually introduced; do not repeat existing instructions.
- `docs/investigations/2026-11-28_cross-project-split-layout--per-window-remote-authority.md` and `2026-11-28_nested-editor-terminal-tabs--workbench-composition.md` — implementation evidence and final disposition.
- `docs/plans/2026-11-29_project-multiplexer-nested-tabs/README.md` — final phase links/statuses and verification evidence.

### Add
- `vscode/test/smoke/src/areas/multiplexer/multiplexer.test.ts` — packaged end-to-end path.
- `vscode/src/vs/platform/multiplexer/test/common/multiplexerFixtures.ts` — deterministic isolated fixtures shared by tests, if duplication exists.

## Implementation

1. Wire the explicit command/CLI entry and discoverable layout/project actions. Normal VSCodium launch, editor groups, panels, remote resolution and close behavior remain unchanged.
2. Remove development-only scaffolds and superseded adapters. Consolidate duplicated layout/configuration code rather than retaining compatibility shims for code introduced within this plan.
3. Review security boundaries: sandboxed project/shell preloads, sender validation, navigation denial, webview CSP/message scope, destination overwrite confirmation and non-secret logs. Fix findings before completion.
4. Document actual commands, shortcuts, persistence/retry semantics and recovery. Update the investigations and link the plan/look pages; do not claim unexecuted remote or packaged checks.
5. Run focused unit suites and `npm run compile` from `vscode/`, followed by the actual multiplexer desktop path. Run existing focused editor, terminal, remote and lifecycle suites affected by the changes.
6. Build/package the Windows desktop target through the established tracker-wrapped build. Exercise the packaged smoke at ultrawide size with five project tiles plus regular file, extension-view, terminal and utility tiles; verify splitting, multi-track spans, push/reflow, adjacent-track resizing, proportional persistence and restart.
7. Verify two same-host SSH projects and a second-host project, including transient retry and permanent failure. Check shared extension webview, nested Files/dirty close, persistent terminal revival and local↔SSH transfer.
8. Run OMP completion validation with the original requirements and approved interview decisions. Returned gaps go back to the owning phase. Rename completed phase files and the plan directory only after all acceptance checks pass.

## Required final evidence

- Commands and focused suite results actually run.
- Packaged UI observations for layout, active chrome, nested utilities and restoration; screenshots where useful.
- SSH host scheduling/retry observations and exact attempt counts.
- Security/lifecycle/transfer failure-path results.
- Documentation and commit references.
- Completion-validation result, with any environment limitation stated rather than substituted with easier checks.

## Non-goals

- Replacing normal single-project windows by default.
- Supporting multiple remote authorities inside one renderer or one `vscode-remote` provider.
- Serializing Output/Problems/Ports snapshots.
- Automatic save on close, unrestricted webview bridging, implicit cross-project file moves, production deployment or upstream publication.
