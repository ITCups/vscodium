# Phase 01 — Launch contract and VSCodium entry points

- **Status:** done; frozen public contract, focused boundaries, native launch/disclosure and installed protocol binding verified.
- **Parent:** [Working-area integration](README.md).

## Goal

Expose supported, versioned project-opening operations usable by a local extension and external launchers without private multiplexer IPC access or arbitrary command execution. Keep project-hub authoritative for checkout selection/SSH metadata; VSCodium owns window/runtime/surface placement.

## Read/change scope

vscode/src/vs/platform/multiplexer/common/{multiplexer,multiplexerCommands,multiplexerCli}.ts; electron-main/multiplexerMainService.ts in that module; vscode/src/vs/workbench/electron-browser/multiplexer/{multiplexer.contribution,multiplexerClient}.ts. Trace native CLI/protocol dispatch and current window-opening callsites before selecting the transport. Discover existing registry/parser paths rather than inventing a second launcher. Inspect exported-symbol references with LSP where available.

## Contract to freeze before dispatch

Publish exact command/protocol names, typed wire schema, capability detection and shared examples in this phase record before companion workers start. The following semantic fields are required; their final wire spelling/transport is an implementation decision owned here:

- Version and request identity; one or more exact resolved workspace targets and their authority, optional profile identity, and optional exact resource target where distinct from workspace.
- Destination: append/reuse working area, standalone new window, explicit additional instance. Keep existing standalone open behavior accessible.
- Focus policy: activate destination or preserve launcher focus. Ctrl-click uses preserve; cold-start behavior must be exercised, not inferred from an IPC reply.
- Optional agent: omp or agy; placement default terminal location or nested project Terminal tab. New session per explicit agent launch. No arbitrary shell commands/arguments from external links.
- Result semantics distinguish request accepted/OS handoff from project ready, failed, or agent started. Give meaningful errors; do not claim remote connection success merely because the OS accepted a URI.
- Local/SSH/worktree exact-path examples, reserved characters and spaces, missing capability/tool behavior, duplicate identity rules and serialized concurrent append semantics.

Do not merely change vscode to vscodium in URLs: append routing, windowId=_blank behavior and background focus require an actual supported operation. Local extension commands should use native registration; external launch must work with the installed vscodium-insiders scheme without hijacking VS Code registration. Bind privileged local requests to supported sender/capability mechanisms; links cannot request arbitrary shell execution.

## Implementation

Add capability discovery, exact-target validation and a single native open/reuse operation. Normalize identity consistently using existing filesystem/URI rules, remote authority and profile; do not equate different worktrees or profiles. Provide discoverable Add Project, recent and multi-folder append commands/controls. Keep standard windows opt-in and preserve all current recovery/transfer behavior. Add an allowlisted terminal-launch entry point reused by Notifier, respecting machine/terminal shell setup without installing agents or altering credentials.

Modifier semantics: plain activates append/reuse; Ctrl preserves launcher focus; Shift selects the last menu action; Alt selects standalone. Define combined-modifier precedence once in shared vectors (recommended action selection Alt, then Shift, then primary; Ctrl controls focus independently). Menu selection remembers action plus terminal placement, not credentials or arbitrary commands. Preserve host-native behavior when capability is absent; explicit unsupported VSCodium actions report errors rather than silently opening another editor.

## Checks and exit

Focused boundary checks for invalid version/authority/provider, exact paths, duplicate reuse vs additional instance and overlapping opens. Exercise actual native commands/installed protocol dispatch for append, reuse and background focus; record ready vs handoff evidence separately. Final wire contract/examples must be complete enough that 04–06 do not guess fields or implementation internals. This phase is not complete with a command that only forwards or logs requests.

Native standalone duplicate/preserve-focus regression passes, as do the versioned launch boundary checks and five-project launch against the actual installed executable. Actual native URL handler consent/cancellation was exercised separately; those raw fixtures retain their forced-exit failure and are not whole-run passes. The installed vscodium-insiders command points to the verified new portable binary with exact prior command/type retained for undo. OS URL dispatch was deliberately not performed into owner apps; installed registry binding and handler/runtime checks are separate evidence. See the parent ledger for receipt paths and acceptance-versus-readiness limits.
