# Investigation: Remote SSH server installation returns HTTP 404

- Started: 2026-11-30.
- Scope: diagnosis only; no client configuration or remote-host changes.
- Symptom: Open Remote SSH 0.6.2 authenticates to homeserver but cannot install the Linux x64 server.

## Findings

1. The supplied log proves public-key authentication succeeded: Linux/bash and x64 detection completed. The earlier OpenSSH-agent connection warning is nonfatal on this attempt.
2. The fatal operation is downloading `vscodium-reh-linux-x64-1.143.17954-insider.tar.gz` from the upstream VSCodium Insiders release tag `1.143.17954-insider`; the supplied log records HTTP 404.
3. Local `VSCode-win32-x64/resources/app/product.json:463-479` embeds that exact download template, version and source-base commit `e646868227c3e3a9e3f24277c8c7220be42c0be7`.
4. A read-only GitHub API request to `https://api.github.com/repos/VSCodium/vscodium-insiders/releases/tags/1.143.17954-insider` also returned HTTP 404. This independently establishes that the configured public release is currently unavailable; it does not establish whether it ever existed.
5. The previous multiplexer investigation, lines 114 and 128-144, explicitly records that the custom build's SSH checks used a separately matched, isolated source-built server. No upstream release or production server deployment was claimed. That fixture was retained inactive, not installed into the normal Remote SSH server location.

## Diagnosis and disposition

The custom desktop package advertises an unavailable upstream server release. Normal Remote SSH bootstrap therefore fails before server startup. No evidence implicates homeserver authentication, architecture, or missing Linux libraries in this failure.

A repair requires distributing a real matching Linux x64 remote server for this custom desktop build and configuring its download source, or deliberately replacing the custom desktop with a published desktop/server pair. Merely changing the version to a nearby release, skipping validation, or rewriting product.json commit values does not prove compatibility.

## Evidence ledger

| Assumption | Observation | Learning |
|---|---|---|
| Missing archive is a client distribution issue | Supplied download 404; local product embeds exact URL; GitHub release API returns 404 | Configured public release unavailable; no additional SSH retry needed |
| Previous SSH acceptance meant normal bootstrap worked | Existing record identifies isolated source-built fixture and no production deployment | Prior proof did not cover this normal download path |

## Verification limits

No SSH connection, installation, configuration change, or server-start attempt performed in this investigation. Diagnosis complete; repair not implemented. Document is intentionally open because no fix was deployed or verified.
