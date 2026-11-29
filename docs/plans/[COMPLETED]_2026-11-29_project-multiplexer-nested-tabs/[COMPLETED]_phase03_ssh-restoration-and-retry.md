# Phase 03 — SSH restoration and retry

## Context and outcome

Saved layouts restore every local/SSH tile runtime eagerly, including several tiles targeting one project. Same-machine parallel SSH starts can fail, so same-host startup is queued and staggered while unrelated hosts remain parallel. Retry is deliberately bounded and error-aware.

**Done when:** a mixed local/SSH tile layout restores automatically; same-host tile runtimes start serially with a 1 s stagger; unrelated hosts are not serialized; transient failures receive three total attempts with 1 s/2 s retry delays; permanent failures are visible without retries or remote-state changes.

## Implemented files

- `vscode/src/vs/platform/multiplexer/common/projectRestore.ts` — typed failure categories and canonical scheduling contract.
- `vscode/src/vs/platform/multiplexer/electron-main/{projectRestoreScheduler,sshRestoreHostIdentity,multiplexerMainService,tileRetry,tileWorkbenchView}.ts` — eager FIFO restoration, bounded retries, safe identity discovery, retained-runtime retry and actual ready generations.
- `vscode/src/vs/platform/multiplexer/test/electron-main/{projectRestoreScheduler,sshRestoreHostIdentity,tileRetry}.test.ts` — focused behavioral coverage.
- `vscode/src/vs/workbench/electron-browser/multiplexer/{multiplexer.contribution,tileBackupActions}.ts` — per-tile status and explicit retry/profile recovery.
- Existing resolver error categories were sufficient; no localized-message classifier or alternate remote resolver API was introduced.
- Real desktop SSH acceptance uses the isolated `_review/multiplexer-native-proof/integration-ssh-probe.cjs` fixture, not a new permanent smoke harness. Evidence and exact limits are in the plan README and investigation ledger.

## Implementation

1. Derive a canonical host key from the parsed remote authority/resolver identity. Local projects use the local scheduler path and are not put on remote-host queues.
2. Restore all saved tile descriptors immediately. Each host has an independent FIFO queue; a tile runtime starts only after the previous same-host initial attempt settles and a 1 s start gap elapses. Different host queues run concurrently.
3. Attempt at most three times total. After transient failures on attempts 1 and 2, wait 1 s and 2 s respectively before the next attempt. Keep the per-host ordering and do not let a retry overlap another attempt to that host.
4. Retry only transient connection/setup failures established by the resolver. Authentication, permission, unknown-host configuration, invalid authority and cancelled shutdown are final. Preserve the original error and attempt number for diagnostics.
5. Publish `connecting`, `waiting`, `retrying`, `ready`, `reconnecting`, and `failed` to the owning tile. Show an explicit manual Retry after final failure; manual retry starts a fresh three-attempt operation only on user action.
6. Cancel pending waits on tile/shell close and dispose subscriptions. Closing one failed project must not cancel unrelated hosts.
7. Emit only non-secret attempt/failure/timing telemetry. Never record authority, username, key material, workspace path or connection token.

## Checks

- Fake-clock unit tests: FIFO per host, exact 1 s stagger, 1 s/2 s backoff, three-attempt ceiling, unrelated-host concurrency, permanent-error short circuit, manual retry, cancellation and crash disposal.
- Verify simultaneous same-host transient failures recover without overlap; a persistent auth failure performs exactly one attempt.
- Desktop smoke with one local project, two projects on one isolated SSH host, and one project on a second host. Inspect remote terminals/extensions and confirm each workspace resolves to its intended machine.
- Restart from the saved layout and repeat once after stopping the fixture to prove visible failure and manual recovery. No production remote host is modified.
