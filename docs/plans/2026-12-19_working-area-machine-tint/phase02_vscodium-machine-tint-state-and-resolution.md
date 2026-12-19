# Phase 02 — `vscodium`: Machine Tint Schema, Store & Main-Process Resolution

## Goal & Scope

Implement the core, pure TypeScript machine-tint & project-metadata resolution model, electron-main `IStateService` persistence cache, Working Area capability/IPC extensions, and `MultiplexerMainService` snapshot enrichment inside `vscodium/vscode/` — completely decoupled from any external HTTP client or private auth stack.

## Files Touched (`vscodium`)

- `vscode/src/vs/platform/multiplexer/common/machineTint.ts` *(new)*
- `vscode/src/vs/platform/multiplexer/common/workingAreaLaunch.ts` *(bump/add `machineTint: 1` capability)*
- `vscode/src/vs/platform/multiplexer/common/multiplexerCommands.ts` *(add `setSyncedMachineMetadata` command & `TileVisualMetadata` / tint fields on `MultiplexerSnapshot`)*
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMachineMetadataStore.ts` *(new)*
- `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts` *(wire store, config listener, IPC validation, and per-tile resolution in `snapshot()`)*
- `vscode/src/vs/platform/multiplexer/test/common/machineTint.test.ts` *(new)*
- `vscode/src/vs/platform/multiplexer/test/electron-main/multiplexerMachineMetadataStore.test.ts` *(new)*

## Codebase Anchors

- **Capabilities & strict payload parsing:** `vscode/src/vs/platform/multiplexer/common/workingAreaLaunch.ts` (`WORKING_AREA_CAPABILITIES` line 26, `parseWorkingAreaLaunch` lines 39–64 — 64 KiB cap, explicit allowed-keys check, strict validation).
- **Commands & snapshot contract:** `vscode/src/vs/platform/multiplexer/common/multiplexerCommands.ts` (`MultiplexerCommand` lines 34–61, `MultiplexerSnapshot` lines 77–92).
- **Electron-main state store precedent:** `vscode/src/vs/platform/multiplexer/electron-main/multiplexerLayoutStore.ts` (`IStateService` read/write/clear pattern).
- **Main service command allowlist, config, SSH identity & broadcast:**
  - `vscode/src/vs/platform/multiplexer/electron-main/multiplexerMainService.ts` (IPC command allowlist line 117, `IConfigurationService` line 100, `this.hostIdentity` line 109, `snapshot()` lines 1091–1099, `broadcast()` lines 1101–1108).
  - `vscode/src/vs/platform/multiplexer/electron-main/sshRestoreHostIdentity.ts` (`resolve(authority)` returning `JSON.stringify(['ssh', canonical])`).

## Ordered Implementation Steps

1. **Create `vscode/src/vs/platform/multiplexer/common/machineTint.ts`:**
   - Define strict types:
     - `MachineTintSyncSource = 'agentTrackerAtlas' | 'projectHub' | 'off'`
     - `SyncedMachineInfo = { readonly color?: string; readonly displayName?: string; readonly icon?: string; readonly os?: string }`
     - `SyncedProjectInfo = { readonly name: string; readonly slug?: string; readonly icon?: string; readonly abbr?: string; readonly color?: string; readonly tags?: readonly string[]; readonly tagIcons?: Readonly<Record<string, string>> }`
     - `SyncedMachineMetadataPayload = { readonly version: 1; readonly source: 'agentTrackerAtlas' | 'projectHub'; readonly palette?: string; readonly syncedAt: number; readonly localMachine?: string; readonly machines: Readonly<Record<string, SyncedMachineInfo>>; readonly hostToMachine: Readonly<Record<string, string>>; readonly projectsByWorkspace: Readonly<Record<string, SyncedProjectInfo>> }`
     - `TileVisualMetadata = { readonly machineKey?: string; readonly machineLabel: string; readonly machineIcon?: string; readonly machineOs?: string; readonly tintColor?: string; readonly tintSource?: 'manual' | 'synced'; readonly projectName?: string; readonly projectIcon?: string; readonly projectAbbr?: string; readonly projectColor?: string; readonly tags?: readonly { readonly name: string; readonly icon?: string }[] }`
   - Implement `normalizeHexColor(value: unknown): string | 'none' | undefined`:
     - Accepts `'none'` / `''` (case-insensitive trimmed) -> `'none'`.
     - Accepts `^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$` -> expands 3-digit `#abc` to `#aabbcc`, lowercased.
     - Rejects everything else (`undefined`), preventing CSS injection.
   - Implement `parseSyncedMachineMetadata(value: unknown): SyncedMachineMetadataPayload`:
     - Enforce byte size limit (`<= 256 KiB`), `version === 1`, valid `source`, max 128 machines, max 512 `hostToMachine` entries, max 512 `projectsByWorkspace` entries, max 12 tags per project, bounded string lengths (`<= 128` chars), and sanitized colors (`normalizeHexColor` ignoring `'none'` on synced colors).
   - Implement `extractSshHostAlias(remoteAuthority: string | undefined): string | undefined` (handling both `ssh-remote+<alias>` and VS Code hex-encoded JSON SSH authorities, mirroring `sshRestoreHostIdentity.ts` / `project-hub/vscode/src/match.ts`).
   - Implement `normalizeWorkspaceLookupKey(uri: URI): string` (normalizing `file://` Windows drive letter casing + trailing slashes, and `vscode-remote://ssh-remote+<host>/path` so extension-pushed keys match tile `runtimeTarget.workspace` reliably).
   - Implement `resolveTileVisualMetadata(tile, config, synced, canonicalSshHost?)`:
     - Resolve machine candidates in specificity order:
       - Remote tile: `[remoteAuthority, rawSshAlias, syncedHostMappedMachine, canonicalSshHost]`
       - Local tile: `[synced?.localMachine, 'local']`
     - Look up manual override in `config.colors` (case-insensitive key comparison across candidates):
       - First match with `'none'` -> explicitly untinted (`tintColor: undefined`).
       - First match with valid hex -> `{ tintColor, tintSource: 'manual' }`.
     - If no manual match and `config.enabled && config.syncSource !== 'off'` and `synced?.source === config.syncSource`:
       - Look up `synced.machines[canonicalMachine]?.color` -> `{ tintColor, tintSource: 'synced' }`.
       - Otherwise leave untinted (strict unknown-machine / Atlas-unassigned rule).
     - Attach machine display metadata (`machineLabel`, `machineIcon`, `machineOs`) and project metadata from `synced.projectsByWorkspace[workspaceKey]` (falling back cleanly to `tile.runtimeTarget.label` and raw host / `'local'`).
   - Implement `computeTintMixPercentages(strength: number)` clamping `strength` to `0..100` (default `45`) and returning subtle wash bounds: `headerActive = +(s * 0.26).toFixed(1)`, `headerInactive = +(s * 0.15).toFixed(1)`, `tabActive = +(s * 0.14).toFixed(1)`, `tabInactive = +(s * 0.08).toFixed(1)`.
2. **Extend `workingAreaLaunch.ts` & `multiplexerCommands.ts`:**
   - Add `machineTint: 1` to `WORKING_AREA_CAPABILITIES` (keeping `version: 1` and all existing fields intact so older `project-hub` extensions stay compatible!).
   - Add `{ readonly type: 'setSyncedMachineMetadata'; readonly payload: SyncedMachineMetadataPayload }` to `MultiplexerCommand`.
   - Extend `MultiplexerSnapshot` with:
     - `readonly machineTint?: { readonly enabled: boolean; readonly strength: number; readonly showTags: boolean; readonly syncSource: MachineTintSyncSource; readonly syncedPalette?: string; readonly syncedAt?: number; readonly tiles: Readonly<Record<string, TileVisualMetadata>> }`
3. **Create `MultiplexerMachineMetadataStore` (`electron-main/multiplexerMachineMetadataStore.ts`):**
   - Backed by `IStateService` under key `multiplexer.syncedMachineMetadata.v1`.
   - `read(): SyncedMachineMetadataPayload | undefined` (returns `undefined` safely on missing/corrupt data without throwing during boot).
   - `write(payload: SyncedMachineMetadataPayload): void` (validates via `parseSyncedMachineMetadata` before saving).
   - `clear(): void`.
4. **Integrate into `MultiplexerMainService` (`electron-main/multiplexerMainService.ts`):**
   - Retain `@IConfigurationService private readonly configurationService` and instantiate `MultiplexerMachineMetadataStore`.
   - Add `'setSyncedMachineMetadata'` to the `validatedIpcMain.handle('vscode:multiplexerCommand', ...)` allowlist.
   - Handle `command.type === 'setSyncedMachineMetadata'`: validate payload, persist to store, update in-memory cache, and call `this.broadcast(session)` across **all** active `ShellSession`s (supporting multiple Working Area windows!).
   - Subscribe to `configurationService.onDidChangeConfiguration`: when `e.affectsConfiguration('multiplexer.machineTint')`, re-broadcast snapshots to all active `ShellSession`s immediately for live setting updates.
   - In `snapshot(session, windowId)`: resolve `tileVisuals` for every tile in `session.shell.layoutState.tiles` (wrapping `this.hostIdentity.resolve(authority)` in a non-throwing helper so malformed/dynamic SSH configs never break Working Area snapshots!) and attach `machineTint` to the returned `MultiplexerSnapshot`.

## Caveats & Edge Cases

- **`SshRestoreHostIdentity.resolve()` throws `ProjectRestoreError` on dynamic `Match exec` or `CanonicalizeHostname yes`:** NEVER let SSH host-canonicalization errors abort `snapshot()` or tile rendering! Catch and fall back to `extractSshHostAlias(authority)`.
- **Multiple Working Area windows:** `setSyncedMachineMetadata` and config change events must broadcast to every `ShellSession` in `this.sessions.values()`, not only the caller's window.
- **`syncSource` mismatch with cached payload:** If the user switches `multiplexer.machineTint.syncSource` from `"agentTrackerAtlas"` to `"projectHub"`, `resolveTileVisualMetadata` checks `synced.source === config.syncSource` so stale Atlas colors do not bleed into `"projectHub"` mode while waiting for the extension's immediate re-sync (machine/project icons and tags still display cleanly from cache!).
- **Promoted surface tiles (`ownerTileId`):** Surface tiles share their owning project's `runtimeTarget`, so resolving per `tile.id` using `tile.runtimeTarget` automatically gives promoted `file`, `terminal`, `view`, and `utility` tiles the same machine tint and project metadata.

## Potential Gaps & Pitfalls (with Recommendations)

- **Pitfall: `projectsByWorkspace` key mismatch on Windows drive letters or trailing slashes (e.g. `file:///r%3A/Dev/Personal/vscodium` vs `file:///R:/Dev/Personal/vscodium/`).**
  - *Recommendation:* Canonicalize `file://` keys using decoded lowercase drive letter + forward slashes + stripped trailing slash, and `vscode-remote://` keys using lowercased `authority` + normalized path; test both Windows and POSIX URIs in `machineTint.test.ts`.
- **Pitfall: `reviveMultiplexerSnapshot` in `multiplexerClient.ts` stripping or rejecting new optional fields.**
  - *Recommendation:* Verify `reviveMultiplexerSnapshot` preserves `...snapshot` (it currently returns `{ ...snapshot, layout: ... }`), and add defensive checks if `snapshot.machineTint` is present.

## Planned Automated Regression Tests

- `vscode/src/vs/platform/multiplexer/test/common/machineTint.test.ts`:
  1. Hex normalization (`#abc` -> `#aabbcc`, `#35BCA5` -> `#35bca5`, `"none"` -> `"none"`, CSS injection payloads like `"red; background:url(...)"` rejected).
  2. Precedence matrix: manual exact authority > manual SSH alias > manual canonical machine > manual SSH canonical `HostName` > synced Atlas/Hub color > untinted.
  3. Local tile precedence: manual canonical local machine name > manual `"local"` > synced local machine color; `"none"` opt-out suppresses synced tint.
  4. `syncSource: "off"` and `enabled: false` suppress tinting while preserving safe capsule labels; `syncSource` mismatch prevents stale source color bleed.
  5. Workspace URI key normalization for Windows drive letters, URL-encoded colons (`%3A`), trailing slashes, and `vscode-remote://ssh-remote+...`.
  6. Payload parser rejects oversized/malformed `setSyncedMachineMetadata` inputs cleanly.
- `vscode/src/vs/platform/multiplexer/test/electron-main/multiplexerMachineMetadataStore.test.ts`:
  - Round-trip write/read, graceful recovery on corrupt `IStateService` payload, clear.

## Verification Checks

- Run VSCodium multiplexer unit tests covering `machineTint.test.ts` and `multiplexerMachineMetadataStore.test.ts` (using the repo's existing unit-test harness in `vscode/`).
- Type-check `vscode/` TypeScript compilation cleanly with zero errors.
