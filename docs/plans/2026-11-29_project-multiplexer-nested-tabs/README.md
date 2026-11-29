# Project multiplexer and nested editor utility tabs

- **Status:** pending user review; no implementation started
- **Urgency:** normal
- **Source baseline:** `vscode/` at VSCodium `1.143.17954-insider`
- **Scope:** Windows desktop first, using the existing cross-platform Electron APIs without OS-specific window reparenting

## Goal

Open independent local and SSH-remote projects in one dynamically tiled VSCodium window. Every project retains a full workbench runtime. A shared active-project sidebar/top menu, persisted proportional layouts, and nested Files tabs sit above existing project behavior without merging remote runtimes.

## Approved product behavior

- New projects initially share one row with equal proportional sizes and fill available space. Users can create custom rows/columns, drag tiles, and resize sashes. Topology and proportional weights persist across restarts and display sizes.
- Every tile owns its workspace, extensions, settings scope, terminals, and local/SSH remote runtime. Restore all saved runtimes eagerly.
- Same-host SSH starts are serialized with a 1 s stagger; unrelated hosts can connect in parallel. Transient connection/setup failures retry after 1 s and 2 s, three attempts total. Authentication, permission, and configuration failures do not retry automatically.
- The shared sidebar/top menu follows the active project. All built-in and extension views, including sandboxed extension webviews, must work.
- Outer utility tabs are Files, Terminal, Output, Ports, and Problems. Only Files has a nested row of file tabs; utilities keep their native instance/channel controls.
- Restore file order, active file/utility, and persistent terminals. Output, Problems, and Ports repopulate from live providers.
- Closing a tile or the shell performs per-project dirty checks and names a vetoing project. No automatic save or hidden dirty runtime.
- Tile dragging edits layout. Cross-project file Copy/Move is explicit and confirms destination/overwrite; file tabs do not implicitly transfer between projects.
- Click/focus selects the active project. Ctrl+Alt+Arrow navigates spatially and Ctrl+Alt+1…9 selects directly; the shell consumes these before the workbench.

## Architecture decisions

1. **One native host, one workbench view per project.** A `MultiplexerWindow` owns the host `BrowserWindow`; each `ProjectWorkbenchView` owns an Electron `WebContentsView`, its own `INativeWindowConfiguration`, workspace context, remote-agent connection, and renderer service container. Reuse the existing workbench HTML and sandbox preload, not the integrated-browser `BrowserView` feature wholesale.
2. **Explicit per-renderer identity.** Register every project `webContents` independently. Main-process IPC must resolve the project configuration from `event.sender`; operations that genuinely target the host window delegate explicitly to it. No global mutable “current remote authority.”
3. **Native active-workbench composition.** The active view expands behind the compact inactive tile views and renders its real title/menu, Activity Bar, Sidebar, extension views, and webviews. Its editor region is positioned over the active tile. Inactive views show compact tile content. This avoids cloning arbitrary views over IPC. Phase 01 must prove this stacking/input model; failure blocks phase 04 and triggers design review rather than a silent rewrite.
4. **Versioned normalized layout state.** Store stable project IDs, workspace/remote descriptors, a branch/leaf topology tree, normalized sibling weights, and active project ID in application-scoped state. Never store absolute pixel sizes as the source of truth.
5. **Contained composite editor, not nested service containers.** A project-area editor input/pane owns child file inputs and the active utility. It delegates serialization and dirty/save/close behavior to children. Terminal and panel-utility hosts reuse existing project-local services; no recursive `Workbench` or shared renderer globals.
6. **Normal windows remain unchanged.** Add an explicit `Open Project Multiplexer` command and CLI entry. Existing single-project windows do not opt into multiplexer layout or project-area editors.

## Phase index

| Phase | Status | Deliverable |
|---|---|---|
| [01 — Embedded workbench foundation](phase01_embedded-workbench-foundation.md) | pending | Two isolated local projects in native views; per-renderer configuration/IPC and composition proof |
| [02 — Dynamic layout and persistence](phase02_dynamic-layout-persistence.md) | pending | Equal-row defaults, custom grid, resizing, shortcuts, normalized persisted state |
| [03 — SSH restoration and retry](phase03_ssh-restoration-and-retry.md) | pending | Eager restore, per-host queue/stagger, bounded retries, visible failures |
| [04 — Shared active-project chrome](phase04_shared-active-project-chrome.md) | pending | Real active sidebar/top menu, all views/webviews, compact inactive tiles |
| [05 — Nested editor utility tabs](phase05_nested-editor-utility-tabs.md) | pending | Files child tabs and Terminal/Output/Ports/Problems hosts with persistence |
| [06 — Lifecycle and cross-project files](phase06_lifecycle-and-cross-project-files.md) | pending | Dirty-close vetoes and explicit streamed Copy/Move |
| [07 — Integration and verification](phase07_integration-and-verification.md) | pending | Entry points, focused suites, packaged smoke, security/docs and completion validation |

## Dependency order

01 → 02 → 03 → 04 → 05 → 06 → 07. Phase 05 may be developed independently against a normal workbench after its interfaces are reviewed, but integration uses the phase-04 shell. No later phase may weaken isolation or retry limits established earlier.

## Engineering and verification rules

- Write focused failing tests before behavioral fixes and new state transitions. Test behavior, ownership, retries, vetoes, and failure paths—not wiring or source text.
- Use `vscode/scripts/test.bat` for focused Electron unit suites and `npm run compile` from `vscode/` after source changes. Run the actual desktop UI for each changed surface.
- Long builds/tests run through the agent-tracker wrapper. Windows helpers and descendants must use verified no-window launch paths.
- Dispose views, IPC subscriptions, pending transfers, and SSH schedulers deterministically. No automatic restart of long-running restoration jobs.
- Do not log credentials, connection tokens, file contents, or workspace paths in new telemetry. Record only project ID, host-independent failure class, attempt number, and timing.
- Complete each phase only after its implementation and agent-executable checks pass. Use OMP completion validation for the finished deliverable, then rename plan/phase files according to the planning rules.

## Look pages

- [Project multiplexer shell — five-project ultrawide comparison](https://pages.itcups-forge.ru/p/BCt8Z9mOwF0lLSdU8Yj5RA/project-multiplexer-shell/) · `_review/project-multiplexer-shell/` · expires 2026-12-28. The page validates navigation alternatives; its 3-over-2 grid is illustrative, while the approved default is one equal-width row.
- [Nested editor and terminal tabs — early hierarchy comparison](https://pages.itcups-forge.ru/p/1OB0fagTMSJliEz-hOdhvA/nested-editor-and-terminal-tabs/) · `_review/nested-editor-tabs/` · expires 2026-12-28. The later interview superseded these alternatives with outer utility tabs + nested files.

## Related investigations

- `docs/investigations/2026-11-28_cross-project-split-layout--per-window-remote-authority.md`
- `docs/investigations/2026-11-28_nested-editor-terminal-tabs--workbench-composition.md`
