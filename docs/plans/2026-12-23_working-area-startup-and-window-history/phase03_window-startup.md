# 03 — Fresh-window startup and session restore

**Depends on 01–02.** Seed exactly one shared Start Page / Atlas tile per genuinely new empty desktop window, never as a side effect of restoring or routing targeted work.

## Anchors

Under `vscode/src/vs/`: `code/electron-main/app.ts` (initial `restoreWindows(windows)` call), `platform/windows/electron-main/{windowsMainService.ts,windowsStateHandler.ts}` (`openEmptyWindow`, `shouldRestoreMultiplexer`, `window.restoreWindows`), `platform/multiplexer/electron-main/multiplexerMainService.ts` (`ensureSession`, `restoreWindows`, `execute`), `workbench/electron-browser/multiplexer/multiplexer.contribution.ts` and `platform/multiplexer/common/workingAreaLaunch.ts`. Update `patches/90-project-multiplexer.patch` and [usage](../../usage.md).

## Ordered work

1. Derive a per-window opening intent before asynchronous work starts. Prioritize explicit recovery/history restore, previous-session restore and targeted launches over fresh-empty defaults. Trace cold launch, running-instance New Window, empty `--new-window`, and file/folder arguments separately. Exclude embedded tiles, internal hosts created to service a launch, extension development/test windows and backup recovery. Never classify solely by absence of a workspace or presence of a backup directory.
2. Carry the intent through window creation. Use one idempotent host initialization path for cold and warm opens, keyed to window lifetime. Adopt the requested empty window rather than opening another. Avoid recursion when `ensureSession` creates an internal host. Suppress competing Welcome/startup editor creation only for the fresh group path. Respect existing restore setting and update recovery; do not globally override `window.restoreWindows`.
3. Create one group in order Start Page, Atlas; select and focus Start Page. Wait for workbench and command readiness, not a fixed delay. Cancel pending initial focus if the user activates another target. Extension unavailable or offline: leave a functioning Working Area with an actionable retry, not a blocked launch or repeated windows.
4. For restored hosts revive exactly the saved tree, closed tabs, group selection, sizes and active tile. Materialize selected tabs only, including a separately visible Atlas. Restore global focus once after mounting; a background Atlas response cannot override it. Keep saved-empty and invalid layouts distinct: preserve rejected data and offer recovery instead of silently overwriting it.
5. Exercise project selection from the host-owned Start Page. Retain the seeded group and insert the project through normal Working Area routing. Preserve exact URI/authority/profile reuse, modifier actions and `multiplexer.openFoldersInWorkingArea` behavior for ordinary opens. Closing the last project must not recreate or discard starter tabs. Update usage to distinguish empty New Window from explicit standalone project opens and explain subtab controls.

## Pitfalls and checks

- The initial app restore hook alone misses New Window while running. Conversely a generic empty-workbench contribution races targeted opens. Test both entry points and duplicate readiness notifications with the same intent classifier.
- Extend `platform/multiplexer/test/electron-main/{workingAreaFolderRouting.test.ts,multiplexerLaunchQueue.test.ts}` and `workbench/electron-browser/multiplexer/test/multiplexerContribution.test.ts`. Cover fresh launch, two independent new windows, empty versus targeted CLI, explicit file/workspace/remote/notifier routes, reload, update restore, manually closed Atlas, selected Atlas, detached Atlas and history intent. Assert actual resulting hosts, tile counts, selection and activation counts.
- Smoke a clean launch → add project → detach Atlas → quit/restart → New Window in an isolated profile. Inspect placement and focus, verify no additional bootstrap for unselected Atlas and no duplicate project or starter group. Repeat with the extension disabled to verify graceful recovery.
