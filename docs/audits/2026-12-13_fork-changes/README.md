# Audit: Fork-only changes (`upstream/master..HEAD`)

- **Date:** 2026-12-13
- **Scope:** Fork-only changes in `R:\Dev\Personal\vscodium` after merging `upstream/master` (`822731d`) into `master` (`1f7f7c5`): `patches/90-project-multiplexer.patch` (15,143 lines) and its applied files in `vscode/src/`, `dev/custom-server-support/`, `scripts/publish_hub_release.py`, `scripts/test_publish_hub_release.py`, and fork documentation (`AGENTS.md`, `README.md`, `docs/usage.md`, `docs/troubleshooting.md`, `release_notes.md`, `docs/plans/`, `docs/investigations/`). Unmodified upstream VSCodium/VS Code files were excluded.
- **Commit:** `1f7f7c5` (`master`)
- **Domains:** docs-tracking, architecture, code-health, security, testing, reliability, docs-ops
- **Status:** partial
- **Assessment:** completed
- **Assessment-scope:** scoped
- **Started:** 2026-12-12T19:13:00Z
- **Completed:** 2026-12-12T19:27:00Z
- **Verification:** mixed
- **Verification-limits:** Static read-only multi-specialist inspection across all 44 fork-changed files plus spot-checking of every high-severity finding in source; exercised `git apply --reverse --check ..\patches\90-project-multiplexer.patch` (exit 0 — zero drift against `vscode/`) and `python -m unittest discover -s scripts -v` (7/7 pass, 0.066s). Did not execute `vscode/` TypeScript/Electron tests, `dev/custom-server-support/proof.cjs`, live `phub` uploads, or remote SSH probes in this audit pass (deferred to the subsequent `project-testing` session).

## Executive Summary

Merging `upstream/master` (`822731d`) into local `master` (`1f7f7c5`) succeeded with zero conflicts, and `patches/90-project-multiplexer.patch` matches the current `vscode/` tree with zero drift. Across our fork-only additions, the security foundations (Electron sandbox, protocol-handler schema validation, cross-runtime symlink blocking, HTTPS/`NoRedirect` in `distribute.py`) are thoughtful, but the audit confirmed **26 actionable findings** (**0 Critical, 12 High, 11 Medium, 3 Low**).

The highest-urgency risks cluster around five concrete runtime/security defects in the Project Multiplexer & Working Area implementation: (1) `workbench.action.workingArea.open` lets any installed extension open arbitrary workspaces and launch `omp`/`agy` terminals without the protocol-handler confirmation gate (`F-001`), (2) `CrossRuntimeFileTransfer` permanently deadlocks tile/window close when interactive pickers exceed 60 s or `release()` fails (`F-002`), (3) `LifecycleMainService.closeForTransfer` permanently wedges window close/quit on `prepareUnload()` throw or renderer failure (`F-003`), (4) a single truncated `.pending` file in `ProjectCombinationJournal` bricks recovery for all checkpoints (`F-004`), (5) pre-capture/capture failures in `commitProject` always fail cleanup `'cancel'` and write un-clearable `recoveryRequired` records (`F-005`), and (6) QuickInput/Dialogs triggered from a `HostedSurface` render inside a hidden `WebContentsView` (`F-006`). Significant test-harness and guard gaps also exist in `electron-main` runners (`F-007`), `distribute.py` (`F-008`), multiplexer orchestrators (`F-009`), and `publish_hub_release.py` (`F-010`, `F-015`).

## Report Index

- [domain_security.md](domain_security.md) — Security (`F-001`, `F-014`, `F-015`, `F-024`)
- [domain_reliability.md](domain_reliability.md) — Reliability & Concurrency (`F-002`, `F-003`, `F-004`, `F-005`, `F-006`, `F-012`, `F-016`, `F-017`, `F-018`, `F-019`)
- [domain_architecture.md](domain_architecture.md) — Architecture & Code Health (`F-010`, `F-011`, `F-020`, `F-021`, `F-026`)
- [domain_testing.md](domain_testing.md) — Testing & Coverage (`F-007`, `F-008`, `F-009`, `F-013`, `F-022`)
- [domain_docs.md](domain_docs.md) — Docs Tracking & Ops (`F-023`, `F-025`)

## Findings Summary

| ID | Domain | Severity | Confidence | Urgency | Status | Summary | Promoted-to |
|---|---|---|---|---|---|---|---|
| F-001 | security | high | confirmed | high | open | `workbench.action.workingArea.open` exposes unconfirmed cross-workspace opening and `omp`/`agy` execution to any extension (`agent` & `outsideResource` gated in `c19feb0`; cross-workspace open kept open for Project Hub UX decision) | — |
| F-002 | reliability | high | confirmed | high | resolved | `CrossRuntimeFileTransfer` permanently deadlocks tile/window close when pickers exceed 60 s or `release()` fails | `c19feb0` |
| F-003 | reliability | high | confirmed | high | resolved | `LifecycleMainService.closeForTransfer` permanently locks window close/quit on `prepareUnload()` throw or renderer failure | `c19feb0` |
| F-004 | reliability | high | confirmed | high | resolved | Single truncated `.pending` or corrupt file in `ProjectCombinationJournal` bricks crash recovery for all operations | `c19feb0` |
| F-005 | reliability | high | confirmed | high | resolved | Pre-capture/capture failure in `commitProject` always fails cleanup `'cancel'` and writes un-clearable `recoveryRequired` backup | `c19feb0` |
| F-006 | reliability | high | confirmed | high | resolved | QuickInput and custom modal Dialogs opened from a `HostedSurface` are immediately hidden by `MultiplexerWindow` | `c19feb0` |
| F-007 | testing | high | confirmed | high | open | Electron-main unit tests (`ipc.electron.test.ts`, `multiplexerOverlay.test.ts`) are silently skipped or unloadable in standard runners | — |
| F-008 | testing | high | confirmed | high | resolved | Zero automated tests for `dev/custom-server-support/distribute.py` (201 LOC) | `c19feb0` |
| F-009 | testing | high | confirmed | high | open | Core multiplexer orchestrators and multi-phase state machines (~4,400+ LOC) have zero automated tests | — |
| F-010 | architecture | medium | confirmed | high | open | Two competing, mutually incompatible Project Hub publishers target `vscodium` (`publish_hub_release.py` vs `distribute.py`) | — |
| F-011 | architecture | high | confirmed | normal | open | Core workbench services/editor parts import feature-layer `contrib/projectArea`; `CommandService` inverts dependency on `IEditorService` | — |
| F-012 | reliability | high | confirmed | normal | resolved | Combining into Working Area (`detach: false`) omits `projectTransferPending`, failing restore after source terminals detach | `c19feb0` |
| F-013 | testing | high | confirmed | normal | resolved | `dev/custom-server-support/proof.cjs` references missing `proof.py`, never calls `activate()`, and skips pre-existing restore check | `c19feb0` |
| F-014 | security | medium | confirmed | normal | open | Plaintext unsaved editor contents and live `TerminalTransferSnapshot.token` secrets persist indefinitely in `ProjectCombinationJournal` (nested `transfer.token` scrubbing fixed; plaintext retention open) | — |
| F-015 | security | medium | confirmed | normal | resolved | `scripts/publish_hub_release.py` guard gaps: `--verify-only` fails open on missing `sha256`, prefix SHA check, silent `git fetch` failure, missing `git_commit` parity & timeouts | `c19feb0` |
| F-016 | reliability | medium | confirmed | normal | open | Hosted surface defects: closed `WebContentsView` leak, partial `mount()` leak, broken `activate` focus & overlay focus steal, bad transfer picker fixed in `c19feb0`; duplicate header Return/Close buttons open | — |
| F-017 | reliability | medium | confirmed | normal | open | Unbounded memory retention of closed windows, unsaved editor buffers (`projectOperations`, `transferCloses`), pending launches, and disposed `DisposableStore`s | — |
| F-018 | reliability | medium | confirmed | normal | open | Cross-runtime transfer 5x–7x sequential I/O amplification, `openRead`/`close` leak, unbounded SSH `HostQueue` starvation, and sync SSH config I/O | — |
| F-019 | reliability | medium | confirmed | normal | resolved | `distribute.py` & `extension.cjs` install/activation hazards: premature backup seed, missing timeout, fixed `.tmp`, seed error aborts command registration, upgrade rollback corruption | `c19feb0` |
| F-020 | code-health | medium | confirmed | normal | open | Half-finished migration leaves ~150+ LOC of dead non-project `TileWorkbenchView` plumbing and unhandled `kind: 'editors'` in `WorkingAreaSurfaces.mount()` | — |
| F-021 | architecture | medium | confirmed | normal | open | God coordinators (`MultiplexerMainService` 786 LOC, `ProjectCombinationContribution` 462 LOC) and 4x redundant `MultiplexerClient` instances with double IPC round-trips | — |
| F-022 | testing | medium | confirmed | normal | open | Coverage & assertion gaps in `scripts/test_publish_hub_release.py` (resolved in `c19feb0`, 12 tests) and patched VS Code test suites (`ptyService`, `crossRuntimeFileTransfer`, `projectEditorState`, `commandService`, `windowsStateHandler` remain open) | — |
| F-023 | docs-tracking | medium | confirmed | normal | open | Open investigation `docs/investigations/2026-12-01_modal-dialog-covered-and-unreadable-project-chrome--working-area/` lacks `[FIX-PENDING]_` prefix despite merged/installed fix | — |
| F-024 | security | low | confirmed | low | open | Private Project Hub hostname, tokenized `pages.itcups-forge.ru/p/...` review links, internal SSH alias, and personal paths committed in fork docs | — |
| F-025 | docs-ops | low | confirmed | low | open | `docs/troubleshooting.md` TOC omits fork sections, `AGENTS.md` omits `vscode/` fork test commands, and plan README has minor spacing typos | — |
| F-026 | code-health | low | confirmed | low | open | `patches/90-project-multiplexer.patch` bundles unrelated policy/issue-reporter hunks and duplicates drifting tile-header/placement UI logic | — |
