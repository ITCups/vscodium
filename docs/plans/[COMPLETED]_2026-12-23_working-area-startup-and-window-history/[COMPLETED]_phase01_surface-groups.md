# 01 — Project-independent surface groups and persistence

**Outcome:** An empty Working Area can own one or more split-tree leaves containing ordered surface tabs, without a project runtime. No automatic startup yet. See [plan decisions](README.md).

## Anchors

Under `vscode/src/vs/`: `platform/multiplexer/common/{multiplexer.ts,multiplexerCommands.ts,multiplexerLayout.ts,splitTreeLayout.ts}` (`TileContent`, `TileDescriptor`, `RuntimeTarget`, `validateTileDescriptors`, `reviveLayout`, `insertTileAtDropTarget`); `platform/multiplexer/electron-main/{multiplexerMainService.ts,multiplexerWindow.ts,hostedSurface.ts,multiplexerLayoutStore.ts}` (`ensureSession`, `canCreateSurface`, `createSurface`, `readForHost`, `writeForHost`). Deliver through `patches/90-project-multiplexer.patch`.

## Ordered work

1. Trace host adoption, extension activation, auxiliary editor creation, compositor bounds and unload with no projects. Pilot a single host-owned Start Page through create, focus, resize, close and reload. Confirm it runs in the intended local profile and can route a project into that host. If the empty host cannot safely own the part, resolve the owner design before proceeding; don't attach to the first project opened later.
2. Add a discriminated host-owned group descriptor alongside runtime-backed descriptors. Give each group one stable leaf ID, ordered nonempty tab records (stable ID and allowlisted semantic kind: Start Page or Atlas), and selected tab ID. Store active leaf separately. Keep live handles, pending activation, URLs and command arguments out of persisted tabs. Narrow runtime-only consumers explicitly; a group has no workspace URI or project restore task.
3. Teach layout validation, activation, serialization, snapshot IPC and revival about group-only, mixed and detached layouts. A host-selected group must not require a fictitious active runtime. Reject duplicate IDs, duplicate starter kinds within one host, invalid selections, foreign owners, unsupported kinds and orphan leaves before mutation. Keep legacy project, browser and editor descriptors readable; never infer a group from an arbitrary title. Version new writes and distinguish unsupported data from missing state.
4. Implement pure select, reorder, close, split-out and merge operations. Validate source and destination against the same layout revision, then commit a single valid result. Preserve unaffected branch proportions. Select the next surviving tab (previous at the end), collapse an empty leaf and repair active selection. With no leaves, retain a usable empty host and an explicit saved-empty state, not a new starter request.
5. Bind group mutations and surface creation to the requesting host's actual web contents and profile. Update command admission and dispatch together. Keep `ownerTileId` checks for existing project surfaces. Persist through the per-host store; never share the default key between independent hosts.

## Pitfalls and checks

- Existing validation assumes every descriptor has a runtime and hosted surfaces have a project owner. Audit layout consumers including focus, snapshots, project counting, transfer, unload and restore scheduling; skipping only validation would fail later or expose another renderer's surface.
- Add cases to `platform/multiplexer/test/common/multiplexerLayout.test.ts` and `platform/multiplexer/test/electron-main/multiplexerLayoutStore.test.ts`: group-only round trip, mixed split, detach either tab, regroup, last close, stale drop, malformed selection, legacy restore and two host keys. Verify rejected data cannot replace a valid layout.
- Extend `platform/multiplexer/test/electron-main/runtimeUnload.test.ts` and ownership tests for forged cross-host operations and removing the last real project. Smoke the pilot in an isolated profile; no placeholder project, hidden duplicate window or project entry in Recents. Record the proven owner and lifecycle for phase 02.
