# Investigation: dynamic split-screen projects across local and SSH-remote machines

- **Started:** 2026-11-28 · **Last updated:** 2026-11-29
- **Status:** open
- **Symptom:** One VSCodium window cannot multiplex independent projects with a dynamic split-screen layout when projects belong to different local/SSH-remote authorities.
- **Affected targets:** Local VSCodium Insiders source and build (`1.143.17954-insider`); no remote machines contacted.
- **Invasiveness agreed:** read-only source investigation and design discussion; no feature implementation yet.
- **Changes made on live systems:** Published private five-project ultrawide look page v1 at https://pages.itcups-forge.ru/p/BCt8Z9mOwF0lLSdU8Yj5RA/project-multiplexer-shell/ (expires 2026-12-28; shared with nobody). Undo: owner removes the hosted page through the look-page-host dashboard; local `_review/project-multiplexer-shell/` remains.

## Look pages
- **Project multiplexer shell:** https://pages.itcups-forge.ru/p/BCt8Z9mOwF0lLSdU8Yj5RA/project-multiplexer-shell/ · v1 · expires 2026-12-28 · shared with nobody. Source and local page: `_review/project-multiplexer-shell/`.

## TL;DR
Dynamic split-screen rendering is feasible, and independent local/SSH-remote projects are feasible only if each project tile owns a separate workbench/runtime boundary. Assigning different projects or SSH authorities directly to existing editor groups is not supported by the current service model.

## Pipeline / data flow
Window → one workspace context and one remote authority → at most one remote-agent connection → editor parts/groups → project editors and terminals.

## Findings
### 1. The dynamic two-dimensional layout primitive already exists
`src/vs/workbench/browser/parts/editor/editorPart.ts:608-675` uses `SerializableGrid<IEditorGroupView>` and supports adding groups around existing views with configurable split sizing. `editorPart.ts:822-905` supports removal and movement. This solves grid presentation, not independent project ownership.

### 2. Each desktop workbench initializes one workspace and remote authority
`src/vs/workbench/electron-browser/desktop.main.ts:254-313` constructs one `WorkspaceService` and one `RemoteAgentService` in the workbench service collection. `desktop.main.ts:364-390` initializes that workspace service with one workspace and `environmentService.remoteAuthority`. `src/vs/workbench/services/configuration/browser/configurationService.ts:67-84` stores a single `Workspace` object.

### 3. Remote filesystem and agent connections are singular per workbench
`src/vs/workbench/services/remote/common/abstractRemoteAgentService.ts:27-53` creates one `RemoteAgentConnection` from `environmentService.remoteAuthority`, or none for local work. `remoteFileSystemProviderClient.ts:20-46` registers that single connection as the `vscode-remote` filesystem provider. Sibling groups therefore cannot select independent SSH connections through existing services.

### 4. Multi-root and auxiliary editor parts do not cross the boundary
`src/vs/platform/windows/electron-main/windowsMainService.ts:863-883` explicitly creates a multi-folder workspace only when all folders share the same remote authority. `src/vs/workbench/browser/parts/editor/auxiliaryEditorPart.ts:191-213` creates auxiliary editor parts from the existing instantiation/editor services, so auxiliary windows do not provide separate workspace or remote-agent contexts.

## Architecture consequence
- **Same authority, editor-only splits:** existing multi-root workspace + editor groups can cover the basic case, but not independent project explorers/settings/runtimes.
- **Different machines, full projects:** use one independent workbench per tile, each with its own workspace context, extension host, remote-agent connection, terminals, and persistence. A native shell can dynamically lay out separate renderer/WebContents views.
- **Avoid:** multiple full workbenches sharing one renderer's global services. Singleton environment state, one `vscode-remote` provider, storage, window globals, and command/focus routing make this the highest-risk rewrite.

## How to reproduce / check
Trace the ownership and cardinality of workspace context, remote-agent connections, editor groups, and auxiliary editor parts. Determine whether an editor group can own a different workspace/remote authority from its siblings.

## Product decisions
- **Project boundary:** every tile is a full independent workbench with compact mode and its own workspace, extensions, terminals, settings scope, and local/SSH remote runtime.
- **Shell UI:** a shared active-project sidebar and shared shell + active-project top menu follow the focused tile. The sidebar supports all built-in and extension views through generic projection; extension webviews require sandboxing, CSP, scoped message forwarding, lifecycle, and focus handling. Local sidebars remain available on demand.
- **Layout:** projects initially share one row with equal proportional weights and fill available space. Users can drag tiles into custom rows/columns and adjust sashes. Topology and proportional weights persist and scale with the window/display.
- **Restore:** reopening restores the layout and eagerly starts every project runtime. Same-host SSH starts use a per-host queue and 1 s stagger; unrelated hosts may connect in parallel. Transient connection/setup failures retry after 1 s and 2 s, three attempts total. Authentication, permission, and configuration failures are not retried automatically.
- **Lifecycle:** closing a tile or the shell runs per-project dirty checks and names any project that vetoes closing. Tile dragging edits layout; cross-project file movement requires explicit Copy/Move with destination and overwrite confirmation.
- **Navigation:** click/focus activates a tile. Ctrl+Alt+Arrow provides spatial navigation and Ctrl+Alt+1…9 direct selection; the shell owns these shortcuts before the active workbench.
- The five-project ultrawide review confirmed the shared-sidebar model over a global project rail with local sidebars.

## Design amendments — 2026-11-29
- The layout is a heterogeneous grid of globally independent project, file, extension-view, terminal and utility tiles. Regular tiles choose a runtime target when opened; focusing any runtime-backed tile selects that target for shared chrome.
- Tiles use explicit row/column tracks, proportional track weights and row/column spans. Span growth pushes overlapping tiles into nearest suitable free cells in relative order, adding/rebalancing implicit tracks when no placement remains.
- Sashes adjust only adjacent track weights. Projects append equally to the initial row; regular tiles split the active tile. All tile content/runtime targets, tracks, placements, spans and active runtime persist.
- Native architecture refined to one `WebContentsView` and renderer per tile. Multiple tiles may target one workspace/authority with independent renderer/extension-host state; no transparent multi-region views or shared renderer globals.

## Open questions / follow-ups
- `docs/plans/2026-11-29_project-multiplexer-nested-tabs/` — seven-phase implementation plan written at owner request; pending user review before coding.
- Phase 01 must prove independent per-view native IPC and active-view composition before shared chrome implementation.

## Related records
- `2026-11-28_nested-editor-terminal-tabs--workbench-composition.md` — prior editor/terminal nesting feasibility and interactive layout review.
