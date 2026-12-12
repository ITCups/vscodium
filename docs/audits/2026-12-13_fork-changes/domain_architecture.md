# Architecture & Code Health Findings

### F-010 — Two competing, mutually incompatible Project Hub publishers target `vscodium` (`publish_hub_release.py` vs `distribute.py`)
- **Domain:** architecture
- **Severity:** medium
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved (7dd1702: unified `product.json` tar path matching, added `--vsix` / `.vsix` support to `scripts/publish_hub_release.py`, and delegated `distribute.py --publish` to `publish_hub_release.py --vsix ... --commit ...`, keeping `--publish-legacy-http` only as an explicit legacy fallback)
- **Location:** `dev/custom-server-support/distribute.py:48-54,132-186`; `scripts/publish_hub_release.py:152-191,309-372`; `dev/custom-server-support/package.json:20-29`
- **Promoted-to:** *(none)*
- **Evidence:** Both scripts publish to Project Hub slug `vscodium`. `scripts/publish_hub_release.py` invokes `phub release publish vscodium ... --git-commit <sha>` and supports multi-machine same-version uploads for distinct artifact keys. `dev/custom-server-support/distribute.py` hand-rolls raw `urllib.request` `PUT /api/releases/vscodium/...` without `--git-commit`, enforces a hardcoded `len(versions) >= 3` refusal (`:164`), and unconditionally rejects `META["version"] in versions` (`:172`)—colliding whenever client/server artifacts for that version already exist. Tarball `product.json` inspection is also duplicated and divergent (`distribute.py:49` only accepts 2-segment paths and passes `tar.extractfile(...)` to `json.load()` without a `None` check, unlike `publish_hub_release.py:179-191`).
- **Impact:** Running both publishers for the same release causes spurious rejections or missing `git_commit` metadata on Project Hub, and tarball validation behaves inconsistently across scripts.
- **Recommendation:** Consolidate VSIX publishing into `scripts/publish_hub_release.py` (or have `distribute.py --publish` delegate to `phub`/a shared module) and unify server tarball `product.json` inspection.

### F-011 — Core workbench services/editor parts import feature-layer `contrib/projectArea`; `CommandService` inverts dependency on `IEditorService`
- **Domain:** architecture
- **Severity:** high
- **Confidence:** confirmed
- **Urgency:** normal
- **Status:** open *(partial: 7dd1702 guarded `accessor.get(IEditorService)` with `try/catch` in `CommandService` for minimal DI resilience; extracting `ICompositeEditorInput` to decouple `services`/`browser` from `contrib/projectArea` remains open)*
- **Location:** `vscode/src/vs/workbench/services/editor/browser/editorService.ts:39`; `vscode/src/vs/workbench/browser/parts/editor/editorGroupView.ts:64-65`; `vscode/src/vs/workbench/browser/parts/editor/editorCommands.ts:35`; `vscode/src/vs/workbench/services/commands/common/commandService.ts:17,138-141` (`patches/90-project-multiplexer.patch:7999-8011,8034-8267,14315-14341,14445-14561`)
- **Promoted-to:** *(none)*
- **Evidence:** `editorService.ts` (`services/`), `editorGroupView.ts`, and `editorCommands.ts` (`browser/parts/`) directly import `ProjectAreaEditorInput` from feature-layer `contrib/projectArea/` and scatter 20+ `instanceof ProjectAreaEditorInput` checks and direct `createInstance(ProjectAreaEditorInput)` calls. `CommandService` (`services/commands/common/`) imports `IEditorService` and unconditionally invokes `accessor.get(IEditorService)` on every command execution, forcing 7 stub registrations in `commandService.test.ts` (`patch:14355-14435`).
- **Impact:** Violates VS Code's strict `services`/`browser` -> `contrib` layer boundary, widens upstream rebase conflict surface across core editor files, and breaks `CommandService` in minimal DI containers omitting `IEditorService`.
- **Recommendation:** Introduce a narrow `ICompositeEditorInput` / capability interface in `workbench/common/editor` so core editor files never import `contrib/projectArea`, and replace `CommandService`'s direct `IEditorService` lookup with an optional/registered scoped-command resolver.

### F-020 — Half-finished migration leaves ~150+ LOC of dead non-project `TileWorkbenchView` plumbing and unhandled `kind: 'editors'` in `WorkingAreaSurfaces.mount()`
- **Domain:** code-health
- **Severity:** medium
- **Confidence:** confirmed
- **Urgency:** normal
- **Status:** open *(partial: 7dd1702 added `case 'editors'` handling in `WorkingAreaSurfaces.mount()`; removing ~150+ LOC of dead legacy non-project `TileWorkbenchView` plumbing remains open)*
- **Location:** `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts:315-330,704`; `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.contribution.ts:230-265,383`; `vscode/src/vs/workbench/electron-browser/multiplexer/workingAreaSurfaces.ts:292-304`; `vscode/src/vs/workbench/electron-browser/multiplexer/tileWorkbenchLayout.ts:23,55,76,101-102,127` (`patches/90-project-multiplexer.patch:7908-7952,14596-14607`)
- **Promoted-to:** *(none)*
- **Evidence:** Every live creation path (`launch`, `open`, `add`, `prepareProject`) constructs `TileWorkbenchView` exclusively with `content: { kind: 'project' }`; non-project `add` commands delegate to `vscode:workingAreaCreateSurface` -> `WorkingAreaSurfaces` (`HostedSurface`). Consequently, `Layout.setViewTileBounds()`, `TileWorkbenchLayout.viewId`/`.multiplexer-view-tile`, and `MultiplexerContribution.openContent()`'s `editors`/`file`/`terminal`/`utility`/`view` cases are unreachable for newly created tiles. Conversely, `addTile()` (`multiplexer.contribution.ts:383`) still offers `'editors'`, which routes to `WorkingAreaSurfaces.mount()` where `switch (tile.content.kind)` (`:293-303`) has no `case 'editors'` (opening a blank auxiliary editor window instead of `ProjectAreaEditorInput`).
- **Impact:** ~150+ LOC of dead legacy patch surface in core `layout.ts`/`layoutService.ts`/`TileWorkbenchLayout` increases upstream rebase cost, and choosing `'editors'` in Add Tile behaves inconsistently.
- **Recommendation:** Migrate or reject legacy persisted non-project root tiles on load, remove unused `setViewTileBounds` / legacy `openContent` branches, and explicitly handle or remove `'editors'` in `WorkingAreaSurfaces.mount()` / `addTile()`.

### F-021 — God coordinators (`MultiplexerMainService` 786 LOC, `ProjectCombinationContribution` 462 LOC) and 4x redundant `MultiplexerClient` instances with double IPC round-trips
- **Domain:** architecture
- **Severity:** medium
- **Confidence:** confirmed
- **Urgency:** normal
- **Status:** open *(partial: 7dd1702 eliminated redundant `MultiplexerClient.command()` double-IPC `query()` and added `.catch(onUnexpectedError)` in `TileWorkbenchLayout`; decomposing `MultiplexerMainService`/`ProjectCombinationContribution` and sharing a singleton `IMultiplexerClientService` remain open)*
- **Location:** `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts:73-786`; `vscode/src/vs/workbench/electron-browser/multiplexer/projectCombination.contribution.ts:83-461`; `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexerClient.ts:32-63`; `tileWorkbenchLayout.ts:73,87`; `crossRuntimeFileActions.ts:32,58`; `multiplexer.contribution.ts:147,194`; `workingAreaSurfaces.ts:54,114`
- **Promoted-to:** *(none)*
- **Evidence:** `MultiplexerMainService` combines 6 distinct responsibilities (25-command IPC router, shell lifecycle/reload, URI/CLI launch queue, file transfer orchestration, backup/profile recovery, and project combination transactions). `ProjectCombinationContribution.handle()` is a 189-line 16-phase `if/else if` chain. Every tile renderer constructs 4 separate `MultiplexerClient` instances, each subscribed to `vscode:multiplexerSnapshot` and invoking `reviveMultiplexerSnapshot()` -> `validateLayout()` on every broadcast (`tileWorkbenchLayout.ts:87` also invokes `void client.query()` without `.catch()`). `MultiplexerClient.command()` (`:58-62`) invokes `sendMultiplexerCommand` (which already returns and broadcasts the updated snapshot) and immediately follows it with a redundant `this.query()` IPC.
- **Impact:** High coupling and maintenance risk; 4x duplicated snapshot deserialization/validation per tile per broadcast and 2x IPC round-trips per sash drag tick (40 ms cadence); potential unhandled promise rejection in `TileWorkbenchLayout`.
- **Recommendation:** Register a single shared `IMultiplexerClientService` per renderer (handling errors on initial `query()`), consume the snapshot returned directly by `sendMultiplexerCommand`, and extract dedicated project-combination and launch-routing collaborators from `MultiplexerMainService`.

### F-026 — `patches/90-project-multiplexer.patch` bundles unrelated policy/issue-reporter hunks and duplicates drifting tile-header/placement UI logic
- **Domain:** code-health
- **Severity:** low
- **Confidence:** confirmed
- **Urgency:** low
- **Status:** open
- **Location:** `patches/90-project-multiplexer.patch:5951-5998,8284-8478`; `vscode/src/vs/workbench/electron-browser/multiplexer/multiplexer.contribution.ts:332-380`; `vscode/src/vs/workbench/electron-browser/multiplexer/workingAreaSurfaces.ts:308-366`
- **Promoted-to:** *(none)*
- **Evidence:** `90-project-multiplexer.patch` includes unrelated `_vendorName` edits in `nativeManagedSettingsService.test.ts` and `BaseIssueReporterService` constructor/test hunks (`workbench/contrib/issue/`). Separately, `MultiplexerContribution.header()`/`placeTile()` and `WorkingAreaSurfaces.header()` duplicate tile header DOM, drag/drop, and 4-integer coordinate parsing with visible drift (`WorkingAreaSurfaces` omits `.multiplexer-header-controls` wrapper and hardcodes `direction: 'right'`).
- **Impact:** Upstream VSCodium updates to policy or issue-reporter patches cause unrelated conflicts in the multiplexer patch; header UX drifts between project tiles and hosted surfaces.
- **Recommendation:** Split unrelated policy/issue hunks into dedicated patches (or drop if upstreamed), and extract shared `tileHeader` / `placeTilePrompt` helpers.
