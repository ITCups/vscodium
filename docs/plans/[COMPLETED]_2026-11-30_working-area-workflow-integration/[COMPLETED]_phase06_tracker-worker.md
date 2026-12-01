# Phase 06 — Agent Tracker relay worker contract

- **Status:** done; implemented, independently reviewed, parent verified and committed locally as `ac22bb7`; not deployed.
- **Mode:** implement after parent review and launch/relay schema freeze.
- **Repository:** agent-tracker; resolve current checkout at dispatch.
- **Parent:** [Working-area integration](README.md).

## Objective and scope

Validate and relay the exact supported launch intent from a phone to an online authorized desktop. Own app/appapi.py OpenIn/post_open, relevant existing API/relay tests, owning API docs and CHANGELOG.md. Discover existing contract conventions before changes. Do not edit Notifier, Project Hub, VSCodium or this plan; do not take unrelated tracker feature work.

## Evidence and caution

The inspected OpenIn action literal allows vscode/vscode_claude/resume, whereas Notifier's current source sends Codex variants. Reconcile relevant current branch/source identities before changing this API; deployment may differ. Do not infer live behavior from the planning checkout or resurrect removed actions to satisfy historical wording tests.

## Required behavior

Carry frozen version/editor/destination/focus/provider/placement fields plus exact slug/machine/path and existing authenticated sender/desktop target. Explicitly allow OMP/AGY identities only where the contract permits; reject unknown agents and arbitrary executable/command text before relay. Preserve device authorization, desktop eligibility, offline 409 and existing bounded input validation. Do not execute providers or connect to a host on the server.

Migrate all owned producer/consumer references discovered in this repo; coordinate external consumers through main. Retain ordinary supported project opens. Removed Codex/Claude requests must not silently become a fresh OMP/AGY session. Unknown-version or unsupported-action responses must be actionable and unambiguous to Notifier.

## Checks and handoff

Do not close, terminate, restart, reload or disrupt existing VSCodium instances: the owner is working in them. Never send synthetic relay launches to the owner's active receiver/windows; use task-owned isolated fixtures. Ask main to obtain permission if a necessary step requires the owner's instances closed.

Skip repeated builds/lint/tests/formatters mid-flight; run one focused final check pass. Exercise actual route validation plus bus forwarding, target authorization/eligibility/offline behavior, exact metadata retention and rejected malformed/unsupported intents without side effects. No source-text/wiring-only tests. No server deployment/restart, database mutation, worker spawning, commits or cross-repo writes. Any proposed eventual live change needs target notes, source/runtime reconciliation and recovery/undo recorded by main before rollout.

Return changed paths/source identity, exact schema/version, examples, check commands/results, docs and compatibility/rollout requirements. Parent owns integration and authorized release; server acceptance alone does not prove receiving app launch.

## Completion evidence

Parent ran 126 focused launch/open/socket tests successfully (tracker run 3629), including actual socket termination before supervisor cleanup. Independent final review confirmed that disconnect-gap repair; no residual findings in repaired paths.

Real loopback Uvicorn HTTP/WebSocket smoke with temporary database passed authenticated negotiation, exact Unicode/path forwarding, provider rejection, one compatible receiver, disconnect withdrawal/offline rejection and unchanged legacy plain delivery. No real desktop/editor/agent launched. Receipt: `_review/working-area-integration-smoke/relay-network-result.json` in the parent project.

Phase 07 still owns Notifier/native installed integration and any authorized rollout. Relay acceptance is not runtime readiness or agent startup.
