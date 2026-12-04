# Investigation: automatic custom Remote SSH server distribution

- Started: 2026-12-03.
- Scope: reusable local/Project Hub distribution and isolation, not a rollout to unnamed remote hosts.
- Symptom: custom desktop advertises an unpublished upstream server URL; the previous per-host preinstallation does not cover new hosts.
- Live changes: matching server installed on owner-selected `homeserver` under the new private root; companion installed/configured in the workstation's portable Working Area profile; private Project Hub VSIX published. Other hosts excluded.

## Findings and decision

- Prior evidence: [HTTP 404 investigation]([RESOLVED]_2026-11-30_remote-ssh-install-404--unpublished-custom-build.md).
- Open Remote SSH 0.6.2 supports `localServerDownload=always` only through its native backend; the ssh2 installer hardcodes downloads off. Its native path requests `_workbench.downloadResource` and copies the resulting archive through SCP.
- `vscode/src/vs/platform/download/common/downloadService.ts` explicitly copies `file:` resources to the requested temporary file. No HTTP daemon or custom SSH extension fork is needed.
- `remote.SSH.serverInstallPath` sets an explicit `--server-data-dir`, isolating binaries, remote extensions and state rather than only the commit directory.
- Project Hub release store accepts VSIX packages, not raw server tarballs, and requires authentication. A genuine companion extension containing the server archive can use the existing authenticated publishing/install workflow without making downloads public or giving credentials to remote hosts.
- Chosen design: companion extension shipped only in the Working Area profile; require matching desktop commit/version, configure native/local transfer and a private server root, expose the archive with a local file URL. Package the previously verified Linux x64 REH artifact with its recorded SHA-256. Unsupported target archives fail rather than substituting another architecture.

## Acceptance and evidence ledger

| Assumption | Experiment | Result |
|---|---|---|
| Existing download API can copy local archives | Final real extension-host proof `proof-7abde4891a8e405ebaf938a83597843d/proof-result.json` under `_review/server-distribution` | 10 checks pass, including actual archive download, missing ARM archive failure, checksum rejection, and non-destructive settings restoration |
| Hub can distribute server assets unchanged | Read `project_hub:docs/reference/releases.md` | VSIX accepted, raw tarballs rejected; companion packaging chosen |
| Missing remote server can bootstrap from the desktop | Owner-selected homeserver root absent in preflight; actual native resolver run `proof-7369d546a4644ba39587070d535d2e56/proof-result.json` | First-install, real SSH/tunnel/server connection, remote product read, and remote workspace stat pass |
| Default installation remains separate | Postflight stock product SHA-256 equals preflight; custom `bin`, `data` and `extensions` directories observed | Stock product unchanged; no stock process stopped |
| Hub publication delivers exact package bytes | `_review/server-distribution/publish-receipt.json` | Published download SHA-256 matches `fb42c41eaf13bbea87aed903a38263fbbde185f5881e4fd65b578776a7c5d9c8`; 98,280,530 bytes; no pruned releases |
| Installed workstation settings select the working transport | Final reconnect using a copy of the actual installed profile's settings, `proof-0934aa1a57fd47babe88f6c7828dc4ca/proof-result.json` | Native resolver and server-backed remote filesystem pass again; owned private-desktop process exits 0 without timeout |
| Installed VSIX payload equals tested source | Installed `extension.cjs` equals source; installed archive hashed against manifest | Code matches; archive SHA-256 `5a3ccabeaced1d736a042e07b3f9e164e355dc601d815781df9c50b4ebd29003` |

Initial smoke infrastructure failures were isolated: missing SSH configuration schema in the fixture, normalized extension API version (`1.143.1` rather than exact product version), then stale immutable configuration snapshot assertions. The fixture now loads the actual SSH manifest; validation reads exact product version+commit; assertions reacquire configuration snapshots. None established failure of file-based transport. A policy-helper outage prevented execution/editing until the owner requested retry; no guard bypass.

Both tracker-wrapped operations reported shell-backend timeouts after their children completed. Reconciled the exact session's journals: remote proof run `98b4506f-cd96-4e94-8160-53c28a0e4954` and install/publication run `56b9473d-c2f8-44bb-82bc-b75d5ebbc349` record child exit code 0; proof cleanup also reports exit 0 without timeout. These operations were not repeated.

Independent completion audit was unavailable: initial registration retained an erroneous missing-directory identity despite the directory's creation; explicit resume was rejected, and validation remains paused with ENOENT. No independent audit pass is claimed.

## Installed changes and recovery

- Added `itcups.vscodium-custom-server-1.143.17954` in `%LOCALAPPDATA%/Programs/VSCodium Insiders - Working Area/data/extensions`; no existing extension replaced and no owner editor restarted.
- The installer validates archive/desktop identity and applies SSH settings on disk. On other clients the companion's explicit Configure command does this; installation alone never changes another editor's settings. Existing values are saved for explicit restoration.
- Published [vscodium-1.143.17954.vsix](https://hub.itcups-forge.ru/downloads/vscodium/vscodium-1.143.17954.vsix) through the existing Hub API, using the existing local agent key. No credentials in the package, remote host, logs or Git. Publication pruned nothing; recovery is a corrected higher-version release, never deleting/replacing remote artifacts.
- Undo local setup: use companion disable command, then uninstall the companion extension. Existing remote installations are retained.
- Authorized remote change: create `/home/itcups/.vscodium-working-area-server` through the real native SSH resolver, with isolated binaries/extensions/data and auto-shutdown server behavior. Preflight found this root absent, Linux x86_64, and 48,266,044 KiB available in `/home`. Stock server product SHA-256 before rollout: `a9223dafe8dbcefd995c3002afb8c18c963a66a21ccc0497e5a75d3c809411a9`.
- Remote recovery: after clients disconnect and no process uses the custom root, rename `/home/itcups/.vscodium-working-area-server` to `/home/itcups/.vscodium-working-area-server.retained-01a23be1`; restore the desktop's saved SSH settings. No existing root is overwritten, no stock server stopped, no remote deletion.
- Verification desktop: new raw Electron process, private Win32 desktop never switched to, isolated profile/extensions, task-owned kill-on-close Job. Native SSH/SCP and any integrated terminal descendants inherit that private desktop; no owner window is reloaded or focused.
- Workstation environment configuration: previously absent `remote.SSH.path` → `S:/dev/dependencies/msys64/usr/bin/ssh.exe`, and absent `remote.SSH.configFile` → `S:/dev/dependencies/msys64/home/IT_Cups/.ssh/config`, selecting the existing client/aliases/keys used by the successful smoke. No key/trust-file copy. These are independent client-environment settings: undo by removing only these two values if they still equal those exact paths.
- Distribution settings recovery seed: `%LOCALAPPDATA%/Programs/VSCodium Insiders - Working Area/data/user-data/User/globalStorage/itcups.vscodium-custom-server/settings-backup.json`. The companion imports this record on activation; its Restore command restores only unchanged owned values. Restore before uninstall or scripted companion-version replacement.

## Verification limits

Real homeserver first-install and server-backed remote filesystem access passed. Stock server product unchanged. Other hosts/platforms were not deployed. Only the matching Linux x64 glibc archive exists; Windows/macOS/ARM/Alpine are unsupported. Owner windows were never reloaded or focused.

## Rollout

| Target | Deployment | Verification |
|---|---|---|
| homeserver | Isolated Linux x64 server installed automatically | Actual desktop first-install and later reconnect pass |
| Workstation Working Area portable profile | Companion and distribution/SSH-path settings installed | Installed payload hashes and actual settings reconnect pass; owner windows not reloaded |
| Project Hub vscodium release store | Matching companion VSIX published | Authenticated download hash matches; nothing pruned |
| Other machines/platforms | Not authorized/deployed | Excluded |

## How to check again

See [offline setup](../troubleshooting.md#custom-build-remote-ssh) and [implementation](../../dev/custom-server-support/distribute.py). For the local edge proof, execute `dev/custom-server-support/proof.cjs` through the real editor's `--extensionTestsPath` in an isolated profile, with Open Remote SSH 0.6.2 installed and `WORKING_AREA_SERVER_PROOF` pointing at a task directory containing the extracted VSIX as `server-extension/`. Never point this smoke at an owner profile. Reconnect to a named authorized Linux x64 host to exercise native SSH/SCP; verify the custom root and unchanged stock installation independently.

