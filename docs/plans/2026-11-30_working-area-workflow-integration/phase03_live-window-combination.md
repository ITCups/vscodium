# Phase 03 — Whole live window combine and detach

- **Status:** pending; owner main session.
- **Parent:** [Working-area integration](README.md).
- **Depends on:** Phase 02 runtime/surface ownership and lifecycle.

## Goal

Move an entire live project from one supported VSCodium window into the working area, retaining its internal editor groups, unsaved files, terminal processes, native views, remote connection, profile and extension state. Detach it back to a standalone window.

## Scope

Native window registration/configuration, lifecycle/backup ownership and multiplexer hosting discovered from vscode/src/vs/platform/multiplexer/electron-main/{multiplexerMainService,multiplexerWindow,tileWorkbenchView}.ts and their window-service references. Workbench command/menu/project-handle controls. Do not guess a DOM move is sufficient for a BrowserWindow-owned workbench.

## Steps

- Add Combine into Working Area command/menu and a draggable project handle. The OS title bar remains normal window movement, not a fake app drop source.
- Validate source/destination installation/session compatibility and exact project identity. If a matching live project/profile already exists, refuse combine and leave both unchanged; explain that the owner must close one first. Do not merge buffers or automatically close the duplicate.
- Implement transactional ownership transfer with explicit prepare/commit/cancel and recovery for participant loss. Transfer real window/runtime identity, native services, backups and live surfaces; close source host only after successful handoff.
- Preserve dirty checks, transfer/start leases and trust/profile/authority. Unsupported cross-installation/isolated-process sources report their limitation without reopening a copy as success.
- Add Detach Project into Window, retaining internal layout and sessions. Define host-empty behavior using existing safe native window conventions; no accidental application exit or unrelated-window closure.

## Acceptance

Combine a real source with dirty editors, multiple groups and a running terminal; preserve bytes/selections/process identity and a real view. Verify duplicate rejection, cancel/failure with unchanged source and no lost backup, and successful detach roundtrip. Exercise native focus/chrome/IPC ownership after both moves. No completion claim based solely on serialization/reopening a folder.
