# Working Area Launch Contract 1

- **Status:** frozen for implementation 2026-11-30; main owns amendments.
- **Parent:** [Implementation plan](README.md).
- **Implementation state:** local source adapters and packaged/installed VSCodium integration complete; phase07 records native and installed evidence and explicit verification limits. Notifier/tracker deployment was not performed. Historical implementation checkpoints do not supersede the completed parent plan.

## Native extension interface

Commands `workbench.action.workingArea.capabilities` (no arguments) and `workbench.action.workingArea.open` (one request object). Capability result: `{version:1,destinations:['workingArea','newWindow','newInstance'],agents:['omp','agy'],terminalLocations:['default','project']}`. Detect command availability; ordinary VS Code keeps host-native opening and exposes explicit external VSCodium actions.

## Request

```json
{"version":1,"requestId":"28fe261e-81c4-4af6-b01e-890bd7e33340","targets":[{"workspaceUri":"file:///projects/example"}],"destination":"workingArea","focus":"activate"}
```

Required: version exactly 1; requestId UUID; targets array 1–128 objects; destination `workingArea | newWindow | newInstance`; focus `activate | preserve`. Each target requires workspaceUri (absolute file URI or vscode-remote URI with SSH authority), optional nonempty profileId, optional resourceUri of the same authority/scheme. Workspace URI is the exact requested folder/worktree, not a guessed parent. ResourceUri opens an exact file where applicable. Reject unknown fields, malformed URIs, unsupported values and mismatched authorities before side effects. Bound UTF-8 request to 64 KiB; URI strings to 8192 characters; profile IDs to 256. Never accept shell commands, credentials, environment overrides or executable arguments.

For an authoritative untyped Project Hub path with no file/directory metadata, retain the registered checkout as workspaceUri and put the exact requested path in resourceUri. The owning native file service determines whether it is a file (open that editor) or directory (launch that exact workspace). Never guess from an extension or silently substitute a parent directory. Known folder/checkouts may directly supply their exact workspaceUri.

Optional agent: `{"provider":"omp","location":"project"}`. Provider `omp | agy`; location `default | project`. Default follows terminal.integrated.defaultLocation; project selects nested Terminal tab, not global tile. Agent requests require exactly one target. Each explicit agent action creates a dedicated terminal/session in that runtime, never typing into an unrelated busy shell. Resolve existing provider/shell setup on target machine; missing tools fail explicitly. External links retain native protocol/workspace trust and external-action confirmation, especially for agent execution; never bypass those checks to allow arbitrary websites to start agents.

workingArea appends/reuses exact workspace+authority+profile, creating shell if absent. newWindow opens standalone without replacement; newInstance intentionally duplicates within working area. Preserve focus keeps launcher active, including Ctrl-click. Concurrent append ownership mutations serialize. requestId correlates delivery, not project identity; no hidden automatic retry of uncertain agent starts.

Remote target example: `{"workspaceUri":"vscode-remote://ssh-remote+example-host/worktrees/example"}`. Do not decode URI escapes twice.

## External transport

`<product-urlProtocol>://working-area/open?request=<encodeURIComponent(JSON.stringify(request))>`; installed custom Insiders protocol is `vscodium-insiders`, standard VSCodium uses its actual product protocol. Do not append windowId=_blank or hijack VS Code registration. Desktop clients launch the OS handler; main implements native routing/trust.

Native result: `{version:1,requestId,status:'accepted',targets:[{workspaceUri,tileId?}]}` after ownership mutation acceptance; command failures reject with actionable errors. OS URL acceptance is only handoff, not project-ready/SSH-connected/agent-started proof. VSCodium reports later failures in owning runtime. No unauthenticated callback server.

## Companion checkout rules

project-hub retains checkout/machine/alias selection. Server editor choices support `vscodium` and `vscodium-insiders` alongside VS Code. Basic `<scheme>://file/...` and `<scheme>://vscode-remote/...` remain standalone links; launch-intent adapters build the working-area route from a resolved target. Update server and fallback fixtures together. Never silently parse-fail a VSCodium route into a different editor/action.

## Phone relay

POST /api/app/open retains slug, machine, target_device, path and existing standard open action. Optional `launch` object is exactly `{version:1,editor:'vscodium'|'vscodium-insiders',destination,focus,agent?}` with the same enums/bounds. No target URI/executable: receiving desktop resolves exact slug/machine/path, creates a fresh requestId and builds native request. Validate agent provider/location. Reject launch objects conflicting with legacy coding-agent actions. Forward launch unchanged after validation. Notifier must carry intent through exact-folder and project-only dispatch. Plain supported VS Code requests retain behavior; removed Codex/Claude choices never silently become OMP/AGY. Reconcile actual source/runtime before deployment; planning checkout is not deployed-state proof.

Amendment: editor also accepts `vscode | vscode-insiders` only with destination `newWindow` and no agent. Standard VS Code URL handlers cannot guarantee preserve-focus; the desktop rejects that choice before OS handoff with an actionable alternative. Do not silently change editor, launch normally despite preserve, or restore focus afterward as a substitute.

## Modifiers

Capable VSCodium/explicit external VSCodium actions: plain append/reuse activates; Ctrl preserves launcher focus; Alt selects standalone, else Shift selects remembered full menu action, else primary. Ctrl independently controls focus. Memory includes editor/destination/provider/terminal location, not path/credentials. Plain remains primary after menu selection. Ordinary VS Code keeps host-native defaults; touch devices use explicit menus.

## Consumers and safety

Three worker briefs plus this contract are standalone assignments. No private IPC or alternative schema. Main communicates amendments before frozen fields change. Test only isolated task-created profiles/receivers; never send synthetic protocol/relay launches to owner's active VSCodium instances or close/reload/disrupt them. Ask owner before any necessary closure.

## Relay capability amendment

Before a phone sends `launch`, require authenticated side-effect-free `GET /api/app/open/capabilities?target_device=N` returning `{launchVersions:[1],desktopLaunchVersions:[1]}`. Missing/unsupported server or target capability produces an upgrade/offline error and no launch request: old servers may silently ignore unknown fields and otherwise execute the wrong legacy action.

Each authenticated desktop socket advertises `{t:'launchCapabilities',versions:[1]}` on connection and reconnect; server stores it and acknowledges the same shape on that socket. No advertisement means no launch capability. Disconnect/worker termination withdraws it synchronously, before supervisor cleanup.

Relay POST rechecks live capability and enqueues atomically on the socket event loop. Send a launch to exactly one latest-connected compatible target socket, never legacy siblings. Success returns `{sent:true,launchVersion:1}`; regular legacy POST responses stay unchanged. Capability negotiation and relay acceptance do not prove native runtime readiness, SSH connection or agent startup. Never retry uncertain agent starts automatically.
