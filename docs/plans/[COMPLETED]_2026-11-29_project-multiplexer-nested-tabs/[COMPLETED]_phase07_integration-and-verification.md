# Phase 07 — Integration and verification

## Context and outcome

Integrate the completed phases without changing normal single-project windows. Verification covers the requested behavior and failure boundaries, not every VSCodium feature or platform. Finish with a packaged desktop smoke and the native completion-validation gate.

**Done when:** the multiplexer has discoverable entry points and current documentation; focused regressions pass; a packaged build exercises five local/SSH-capable project tiles plus regular file/extension/terminal/utility tiles, shared chrome, nested tabs, spanning/reflow, persisted layouts, restoration, dirty close and file transfer; all known implementation gaps are fixed or the plan remains incomplete.

## Implemented files and release path

- `vscode/src/vs/code/electron-main/app.ts`, `platform/windows/electron-main/windowsMainService.ts`, `platform/launch/electron-main/launchMainService.ts` and `platform/environment/{common,node}/argv.ts` — explicit `--project-multiplexer` launch/restore without default opt-in.
- `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.contribution.ts` — discoverable open/layout/transfer/recovery actions.
- `patches/90-project-multiplexer.patch` — complete feature and consumer regressions exported relative to preserved session baselines, not the nested repository's pre-existing changes.
- `README.md`, `docs/usage.md`, `docs/troubleshooting.md`, `release_notes.md`, related investigations and this plan — actual commands, behavior, evidence and limits.
- Existing focused suite conventions provide permanent regression coverage; isolated actual-app scripts under `_review/multiplexer-native-proof/` provide native/remote/shipping acceptance rather than a second permanent smoke harness.
- Production build: native Node + `gulp --cwd <vscode-root> --gulpfile build/gulpfile.vscode.ts vscode-win32-x64-min`; subsequent source-only rebuild uses `vscode-win32-x64-min-packing`. This explicit gulpfile selects the registered packaging tasks on this checkout.
- No new production telemetry, runtime source hooks or build dependencies were introduced. Hidden/no-focus launch wrappers exist only in ignored proof tooling; installed source/preloads are the unmodified shipping bundles.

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

## Accepted verification disposition

- Owner selected **Accept documented verification limits** on 2026-11-29 after the native completion gate reported partial acceptance with no demonstrated implementation defect.
- The second physical SSH host/live transient-retry scenario remains unperformed; real same-host SSH and deterministic unrelated-host/retry coverage are retained as separate evidence. This is an explicit acceptance waiver, not a claim that the missing checks passed.
- Source/native SSH, restart and recovery fixtures remain distinguished from installed shipping smoke. Physical OS input remains untested. A later unfocused native-window capture demonstrates the composed installed UI without changing the product.
- Implementation/install commit: `bda6c34`; final record closeout follows separately. No push or upstream release was requested or performed.


## Non-goals

- Replacing normal single-project windows by default.
- Supporting multiple remote authorities inside one renderer or one `vscode-remote` provider.
- Serializing Output/Problems/Ports snapshots.
- Automatic save on close, unrestricted webview bridging, implicit cross-project file moves, production deployment or upstream publication.
