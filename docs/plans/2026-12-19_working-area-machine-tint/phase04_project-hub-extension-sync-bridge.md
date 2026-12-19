# Phase 04 — `project-hub`: Extension Sync Bridge & Multi-Tile Deduplication

## Goal & Scope

Extend the `itcups.project-hub` VS Code extension (`phub path project-hub`, under `vscode/`) to fetch Atlas machine colors from `agent-tracker` (`GET /api/atlas/theme`) or canonical machine colors from `project-hub` (`GET /api/machines`), gather machine/project icons, abbreviations, and tags (`GET /api/projects?status=all`), build the SSH-host → canonical machine map, and push the validated payload to VSCodium's `workbench.action.workingArea.setSyncedMachineMetadata` command with multi-tile deduplication.

## Files Touched (`project-hub`)

- `vscode/src/workingArea.ts` *(add `supportsMachineTint(c)` capability helper)*
- `vscode/src/machineTintSync.ts` *(new — sync coordinator, `agent-tracker` client, payload builder, multi-tile cooldown)*
- `vscode/src/machineTintSync.test.ts` *(new)*
- `vscode/src/extension.ts` *(instantiate `MachineTintSync`, register `projectHub.syncMachineColors`, wire `hub.onChanged`)*
- `vscode/package.json` *(register `projectHub.syncMachineColors` command contribution)*

## Codebase Anchors

- **Working Area capability negotiation:** `vscode/src/workingArea.ts` (`WorkingAreaCapabilities`, `supportsWorkingArea()`).
- **Config, key & URL loading:** `vscode/src/config.ts` (`loadConfig()` -> `url`, `key`, `sshAliases`).
- **Hub API & machine identity:**
  - `vscode/src/hub.ts` (`Hub.api`, `Hub.localMachine()`, `Hub.projects()`, `Hub.onChanged()`).
  - `vscode/src/match.ts` (`machineForHost()`, `pathKey()`, `remoteCheckoutPath()`, `sshHost()`).
  - `web/src/types.ts` (`Whoami.agent_tracker_url`, `Machine`, `Project`, `Checkout`).
- **Extension activation & commands:** `vscode/src/extension.ts` (`activate()`).
- **Test setup:** `vscode/package.json` (`npm run typecheck`, `npm test` via Vitest, `npm run build`).

## Ordered Implementation Steps

1. **Extend `vscode/src/workingArea.ts`:**
   - Add optional `machineTint?: number` to `WorkingAreaCapabilities` and export `supportsMachineTint(c): boolean` (`c?.version === 1 && typeof c.machineTint === 'number' && c.machineTint >= 1`).
2. **Create `vscode/src/machineTintSync.ts`:**
   - Pure builder function `buildSyncedMachineMetadata({ syncSource, localMachine, machines, projects, sshAliases, atlasTheme, now })`:
     - Populates `machines[m.name]` with:
       - `color`: when `syncSource === 'agentTrackerAtlas'`, `atlasTheme?.machine_colors?.[m.name]` (leaving machines absent from Atlas without a color — strict 1:1 rule!); when `syncSource === 'projectHub'`, `m.color_eff || m.color || undefined`.
       - `displayName`: `m.display_name || m.name`.
       - `icon`: `m.icon_eff || m.icon || undefined` (filtering out `data:` image URLs).
       - `os`: `m.os || undefined`.
     - Populates `hostToMachine` from:
       - `sshAliases` (`alias -> machineName`),
       - each machine's `ssh_target` (both full `user@host` and bare `host` without user/port, matching `match.ts`),
       - each machine's own `name` (`name -> name`).
     - Populates `projectsByWorkspace`:
       - For every non-archived project's checkouts (`co.path` present, not `submodule`):
         - Computes the exact normalized workspace key for local (`co.machine === localMachine`: `file://` normalized path) AND remote (`vscode-remote://ssh-remote+<aliasOrTarget>/...`, including both `sshAliases[co.machine]` and bare `ssh_target` when different so any SSH authority form matches!).
         - Stores `{ name: p.name, slug: p.slug, icon: nonDataIcon, abbr: p.abbr_eff || p.abbr, color: p.color_eff || p.color, tags: p.tags.slice(0, 12), tagIcons: filteredTagIcons }`.
   - Fetch helper `fetchAtlasTheme(trackerUrl, key)`:
     - Validates `trackerUrl` (`https:` or loopback `http://127.0.0.1` / `http://localhost`), sends `GET <origin>/api/atlas/theme` with `Authorization: Bearer <key>`, `Accept: application/json`, `AbortSignal.timeout(10000)`.
   - `MachineTintSync` class (`vscode.Disposable`):
     - Reads `multiplexer.machineTint.syncSource` (default `'agentTrackerAtlas'`).
     - Checks `workbench.action.workingArea.capabilities` + `supportsMachineTint` (if unsupported — e.g. older VSCodium or stock VS Code — cleanly becomes a no-op!).
     - **Multi-tile deduplication:** Before any non-manual sync, checks `ctx.globalState.get<number>('machineTint.lastSyncAt')`. If `< 60_000` ms old (and same `syncSource`), skips duplicate network fetch. Writes `lastSyncAt` before starting fetch to prevent stampedes when 4+ tiles boot simultaneously.
     - Triggers:
       1. Initial startup sync (short 1.5s delay after `activate()` so UI paint finishes first; cached `IStateService` in VSCodium already tinted frame 1!).
       2. `vscode.workspace.onDidChangeConfiguration` when `multiplexer.machineTint.syncSource` changes -> forces immediate sync (`force: true`).
       3. `hub.onChanged` (`projectHub.refresh`) -> forces immediate sync (`force: true`).
       4. Periodic timer every `5 * 60 * 1000` ms (`setInterval`, disposed cleanly) -> deduplicated background sync (`force: false`).
       5. Manual command `projectHub.syncMachineColors` -> forces immediate sync (`force: true`) and displays an info toast summarizing results (e.g., `"Synced 4 machine colors from Agent Tracker (Prism)"` or `"Synced 4 machine colors from Project Hub"`) or a clear error toast on failure.
     - When `syncSource === 'off'`: still pushes machine/project icons & tags (with empty machine colors) OR skips color fetching cleanly so segmented capsules & tags still work even when color sync is turned off!
     - On background network errors (`agent-tracker` unreachable, `404` before backend deploy, missing `agent_tracker_url`): log silently and do NOT overwrite VSCodium's cached `IStateService` colors!
3. **Wire into `vscode/src/extension.ts` & `vscode/package.json`:**
   - Instantiate `const machineTintSync = new MachineTintSync(ctx, hub)` in `activate()` and push to `ctx.subscriptions`.
   - Register command `projectHub.syncMachineColors` (`"Project Hub: Sync Working Area Machine Colors"`).

## Caveats & Edge Cases

- **`agent_tracker_url` missing in older `/api/whoami` responses:** Handle `whoami.agent_tracker_url` being empty/null cleanly — silently skip on background polls and surface a clear guidance message on manual sync (`"Project Hub server did not report an agent_tracker_url; configure it or switch syncSource to projectHub."`).
- **Stamping `lastSyncAt` across multiple tile extension hosts:** VS Code's `globalState` is synced across windows/extension hosts, though two tiles activating within the same millisecond can occasionally race. Even if two tiles race once at startup, `setSyncedMachineMetadata` in VSCodium electron-main is completely idempotent (identical payload -> no flicker).
- **Offline startup with `syncSource === 'agentTrackerAtlas'`:** `HubApi.request('GET', '/api/machines')` already falls back to cached `globalState` offline, while `fetchAtlasTheme` may throw when offline — catch `fetchAtlasTheme` failure cleanly and DO NOT push a partial payload with empty colors that would wipe VSCodium's `IStateService` tint cache!
- **When `syncSource === 'off'`:** Do NOT wipe previously synced `agentTrackerAtlas` cache on `setSyncedMachineMetadata` if we instead only push metadata without clearing tints — or better, have `resolveTileVisualMetadata` ignore `synced.machines[m].color` whenever `config.syncSource === 'off'`, while still reading `displayName`, `icon`, and `projectsByWorkspace`! That way toggling `syncSource` off and back on is instant and lossless.

## Potential Gaps & Pitfalls (with Recommendations)

- **Pitfall: Pushing empty `machines[m].color` when `agent-tracker` is temporarily offline would erase VSCodium's cached tints.**
  - *Recommendation:* When `syncSource === 'agentTrackerAtlas'` and `fetchAtlasTheme()` fails, abort the push (keeping VSCodium's persisted `IStateService` snapshot intact) and only show an error message if `force && interactive` (manual command).
- **Pitfall: A checkout reachable via multiple SSH aliases (e.g. `homeserver` in `ssh_aliases` vs `itcups@192.168.0.101` in `ssh_target`).**
  - *Recommendation:* Index `projectsByWorkspace` under ALL known authority forms for that checkout's machine (alias from `sshAliases`, `ssh_target`, and bare hostname), so whichever SSH host form the user opened the tile with gets full project icon/tag metadata!

## Planned Automated Regression Tests

- `vscode/src/machineTintSync.test.ts`:
  1. `buildSyncedMachineMetadata` in `agentTrackerAtlas` mode: maps Atlas hex colors strictly (leaves machines absent from Atlas untinted), attaches `project-hub` machine icons/display names, builds `hostToMachine` from aliases + `ssh_target` + bare host, and maps local & remote checkout URIs to project icons/abbrs/tags.
  2. `buildSyncedMachineMetadata` in `projectHub` mode: uses `color_eff` without needing `atlasTheme`.
  3. Multi-tile cooldown skips background sync when `lastSyncAt` is within 60s, while `force: true` bypasses cooldown.
  4. Offline `fetchAtlasTheme` failure preserves cached state (does NOT invoke `setSyncedMachineMetadata` with wiped colors) and only notifies user on manual sync.
  5. Unsupported host (`supportsMachineTint` false) exits cleanly as a no-op.

## Verification Checks

- Run `npm run typecheck`, `npm test`, and `npm run build` inside `project-hub/vscode/`.
