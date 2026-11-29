# Project multiplexer, universal tile layout, and nested editor utility tabs

- **Status:** done; implementation installed and verification limits explicitly accepted by owner on 2026-11-29
- **Urgency:** normal
- **Source baseline:** `vscode/` at VSCodium `1.143.17954-insider`
- **Scope:** Windows desktop first, using existing cross-platform Electron APIs without OS-specific window reparenting

## Goal

Open independent local and SSH-remote projects, files, extension views, terminals, and utilities as globally placeable tiles in one VSCodium shell. Tiles can occupy arbitrary grid cells, span multiple rows/columns, and resize while other tiles accommodate them. Shared active-runtime chrome, persisted layouts, and nested Files tabs preserve existing project behavior without sharing renderer globals.

## Approved product behavior

### Universal tiles

- Tile kinds include project, file, extension view, terminal, and utility. Tiles are independent in the layout rather than geometric children of a project.
- Each regular tile chooses a runtime target when its content opens. The target supplies workspace, extensions, settings scope, terminal context, and local/SSH authority. Focusing any runtime-backed tile selects that target for the shared sidebar/top menu; shell-only tiles retain the previous target.
- New project tiles append equally to the initial shared row. New regular tiles split the active tile and can then be dragged anywhere.
- Projects, files and extension views use the same drag, resize, span, persistence and keyboard operations.

### Grid and resizing

- The layout is an explicit row/column track grid. Every tile stores its start row/column and row/column span; every track stores a proportional weight. All available space is filled.
- Users can drag tiles, change spans, and drag grid sashes. Expanding a tile pushes overlapping tiles into the nearest suitable free cells while preserving relative order and requested minimum spans.
- If no suitable free cells remain, add an implicit row/column in the expansion direction and rebalance weights. Neighbors may grow beyond their requested minimum spans to fill gaps; do not shrink below requested spans or overflow the viewport. Owner selected this fill rule during implementation.
- Sash dragging redistributes weight only between the two adjacent tracks. Tiles spanning those tracks grow/shrink naturally; unrelated tracks keep their proportions.
- Persist tile identities/content/runtime targets, positions, spans, track weights and the active runtime/tile. Restore the layout after restart and scale it to the new window/display size.

### Runtime and content behavior

- Same-host SSH starts are serialized with a 1 s stagger; unrelated hosts can connect in parallel. Transient connection/setup failures retry after 1 s and 2 s, three attempts total. Authentication, permission, and configuration failures do not retry automatically.
- All saved tile runtimes restore eagerly, including multiple tiles targeting the same project.
- The shared sidebar/top menu follows the focused tile’s runtime target. All built-in and extension views, including sandboxed extension webviews, must work.
- Outer utility tabs inside a full project tile are Files, Terminal, Output, Ports, and Problems. Only Files has a nested row of file tabs; utilities keep native instance/channel controls. Regular file/utility tiles remain independently placeable outside that hierarchy.
- Restore project-tile file order, active file/utility, and persistent terminals. Output, Problems, and Ports repopulate from live providers.
- Closing any tile or the shell performs that tile’s normal dirty checks and names the vetoing tile/runtime. No automatic save or hidden dirty runtime.
- Tile dragging edits layout. Cross-runtime file Copy/Move is explicit and confirms destination/replacement; file tabs do not implicitly transfer between tiles. Owner approved recoverable Move: uncertain source or prior-destination data is retained under reported recovery paths rather than deleted; native providers cannot guarantee version-checked deletion.
- Ctrl+Alt+Arrow navigates spatially and Ctrl+Alt+1…9 selects tiles in visual order; the shell consumes these before the workbench.

## Architecture decisions

1. **One native host, one workbench view per tile.** A `MultiplexerWindow` owns the host `BrowserWindow`. Each `TileWorkbenchView` owns one `WebContentsView`, tile ID, runtime target, `INativeWindowConfiguration`, workspace context, remote-agent connection and renderer service container. Multiple tiles may target the same workspace/authority with independent renderer/extension-host state; the shell does not pretend they share dirty buffers or service singletons.
2. **No transparent multi-region renderer hack.** A native view renders one tile’s compact content or expands to provide active chrome. Arbitrary tile placement never depends on transparent overlapping workbench renderers or mouse-event replay.
3. **Explicit per-renderer identity.** Register every tile `webContents` independently. Main-process IPC resolves its tile/runtime configuration from `event.sender`; host-window operations delegate explicitly. No global mutable “current remote authority.”
4. **Native active-workbench composition.** The focused runtime-backed view expands behind compact inactive tiles and renders its real title/menu, Activity Bar, Sidebar, extension views and webviews. Its editor/content region is positioned over the active tile. This avoids cloning arbitrary views over IPC. Phase 01 must prove stacking/input; failure blocks phase 04 and triggers design review.
5. **Versioned track-grid state.** Store tile IDs/kinds/content/runtime targets, explicit row/column placement and spans, normalized track weights, and active tile/runtime IDs in application-scoped state. Absolute pixels are derived, never persisted as truth.
6. **Contained composite editor inside project tiles.** A project-area editor input/pane owns child file inputs and the active utility. It delegates serialization and dirty/save/close behavior to children. No recursive `Workbench` or shared renderer globals.
7. **Normal windows remain unchanged.** Add an explicit `Open Project Multiplexer` command and CLI entry. Existing single-project windows do not opt into multiplexer layout or project-area editors.

## Phase index

| Phase | Status | Deliverable |
|---|---|---|
| [01 — Embedded workbench foundation]([COMPLETED]_phase01_embedded-workbench-foundation.md) | done | Independent real workbench views, exact native sender identity, storage/terminal/CWD isolation and targeted-input composition proof |
| [02 — Dynamic layout and persistence]([COMPLETED]_phase02_dynamic-layout-persistence.md) | done | Universal spanning/reflow grid, adjacent sashes, navigation and actual process-restart persistence |
| [03 — SSH restoration and retry]([COMPLETED]_phase03_ssh-restoration-and-retry.md) | done | Eager scheduler, canonical identity, real same-host SSH runtimes/PTYs/extensions/transfers; unrelated physical-host concurrency is unit-covered only |
| [04 — Shared active-runtime chrome]([COMPLETED]_phase04_shared-active-project-chrome.md) | done | Real active sidebar/menu and sandboxed extension webview behavior/geometry; hidden-host compositor pixels remain a verification limit |
| [05 — Nested editor utility tabs]([COMPLETED]_phase05_nested-editor-utility-tabs.md) | done | Native nested files/save/close/utility ownership and actual terminal revival across three fresh processes |
| [06 — Lifecycle and cross-project files]([COMPLETED]_phase06_lifecycle-and-cross-project-files.md) | done | Transactional dirty/unknown-state vetoes, explicit local↔SSH Copy/Move, durable recoveries and profile/backup UI |
| [07 — Integration and verification]([COMPLETED]_phase07_integration-and-verification.md) | done | Production Windows package/install, native completion validation, documented limits explicitly accepted by owner |

## Dependency order

01 → 02 → 03 → 04 → 05 → 06 → 07. Phase 05 may be developed independently against a normal workbench after interface review, but integration uses the phase-04 shell. No later phase may weaken isolation or retry limits established earlier.

## Engineering and verification rules

- Write focused failing tests before behavioral fixes and new state transitions. Test behavior, ownership, reflow, retries, vetoes and failure paths—not wiring or source text.
- Use `vscode/scripts/test.bat` for focused Electron unit suites and `npm run compile` from `vscode/` after source changes. Run the actual desktop UI for each changed surface.
- Long builds/tests run through the agent-tracker wrapper. Windows helpers and descendants must use verified no-window launch paths.
- Dispose views, IPC subscriptions, pending transfers and SSH schedulers deterministically. No automatic restart of long-running restoration jobs.
- Do not log credentials, connection tokens, file contents or workspace paths in new telemetry. Record only tile ID, host-independent failure class, attempt number and timing.
- Multiple tiles targeting one workspace may consume multiple renderer/extension-host runtimes. Surface runtime state per tile and measure packaged memory/startup behavior without silently weakening independence.
- Complete each phase only after its implementation and agent-executable checks pass. Use OMP completion validation for the finished deliverable, then rename plan/phase files according to the planning rules.

## Look pages

- [Project multiplexer shell — five-project ultrawide comparison](https://pages.itcups-forge.ru/p/BCt8Z9mOwF0lLSdU8Yj5RA/project-multiplexer-shell/) · `_review/project-multiplexer-shell/` · expires 2026-12-28. This validates navigation alternatives only. The universal spanning/reflow layout approved afterward requires a new mockup before visual implementation.
- [Nested editor and terminal tabs — early hierarchy comparison](https://pages.itcups-forge.ru/p/1OB0fagTMSJliEz-hOdhvA/nested-editor-and-terminal-tabs/) · `_review/nested-editor-tabs/` · expires 2026-12-28. The later interview superseded these alternatives with outer utility tabs + nested files.
- [Universal tiles — five-project ultrawide, round 2](https://pages.itcups-forge.ru/p/SIjJRXE5eV7X4q2ExPx_6Q/project-multiplexer-shell-round-2/) · `_review/project-multiplexer-shell-2/` · v1, expires 2026-12-29, shared with nobody. Interactive file/view/terminal splits, minimum spans, neighbor growth/reflow, adjacent sash controls, and both shared-sidebar/global-rail variants were exercised in Chromium. Published as a new private review; round 1 remains unchanged. Undo: owner can remove the new review in its UI; the agent will not issue destructive remote deletion. Additional sharing can be revoked with `publish_page.py share _review/project-multiplexer-shell-2/index.html --clear`.

## Related investigations

- `docs/investigations/[RESOLVED]_2026-11-28_cross-project-split-layout--per-window-remote-authority.md`
- `docs/investigations/[RESOLVED]_2026-11-28_nested-editor-terminal-tabs--workbench-composition.md`

## Current verification

- Final full source/extensions compile passed with zero errors (tracker 3554), after all ownership and IPC reconnect/disposal repairs.
- Native five-project ultrawide smoke passed. Host reload exercised project/file/view/terminal/utility tiles, profile separation and recovery of unsaved bytes from a deliberately crashed tile.
- Three fresh processes passed with actual persistent terminal process revival, preserved geometry/active identities/profiles/unsaved bytes (tracker 3541): `_review/multiplexer-native-proof/reload-restart-1795983245853-c730633d-a913-473e-a897-f5b99b7576dd/controller-result.json`.
- Browser suites: 43 passed; compiled consumer suites: 58 passed plus the terminal backend harness. Expanded native suites: 154 passed, including shared IPC and real native contents destruction.
- Mixed local/SSH smoke passed (3542): two remote projects, 1014 ms same-host stagger, real Linux extension/PTY CWD, exact Copy and recoverable Move, permanent failure and explicit fresh manual retry.
- Recovery UI/reload smoke passed with clean process exit (3549), including deleted-profile replacement and real legacy-backup discovery/authority confirmation. Deliberate renderer crashes still emit generic disposed-frame diagnostics.
- Hidden native targeted input and live extension-webview geometry are exercised. Physical OS hit testing, full hidden-host OOPIF compositor pixels and a second physical SSH host are not claimed.
- Production minified Windows package passed (3550), including ten product checksums and 503 generated Node-cache entries. Unmodified shipping-code smoke passed (3561), then the installed copy passed the same nine-tile smoke (3562). Installed executable CLI reports `1.143.17954-insider`, source base `e646868227c3e3a9e3f24277c8c7220be42c0be7`, x64.

## Local installation

- Installed at `C:/Users/IT_Cups/AppData/Local/Programs/VSCodium Insiders - Multiplexer`.
- Existing **VSCodium Insiders** Start Menu entry directly targets the new executable; its previous shortcut is backed up in the ignored evidence directory.
- The original installation is retained unchanged because its directory could not be renamed (EPERM despite full-control ACL and no installed VSCodium process). No processes were stopped, permissions changed or user settings/extensions replaced. Existing CLI PATH is unchanged; use the Start Menu entry and **Open Project Multiplexer**.
- Homeserver smoke used only its task-owned scratch/server root. After confirming no task process remained, that root was renamed with `-retained`; no shared services or existing project data were changed.
- Native completion validation returned **partial acceptance**, with no demonstrated implementation defect. The owner then selected **Accept documented verification limits**, explicitly waiving the live second-host check and accepting the recorded physical-input/source-versus-shipping limits. A subsequent nonactivating native capture shows the composed nine-tile installed UI. No missing check is relabeled as passed.
- Implementation/install commit: `bda6c34`; closeout also makes native-only regression discovery safe in the standard renderer test runner while retaining all 154 native test passes.
- Temporary proof scripts/hooks and the instrumented throwaway application were removed after verification. JSON receipts, screenshots, source baselines and recovery artifacts remain locally; helper paths in historical phase/ledger entries identify past executions, not installed commands.

