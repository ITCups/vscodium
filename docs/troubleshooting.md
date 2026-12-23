<!-- order: 25 -->

# Troubleshooting

## Table of Contents

- [Linux](#linux)
   - [Fonts showing up as rectangles](#linux-fonts-rectangle)
   - [Text and/or the entire interface not appearing](#linux-rendering-glitches)
   - [Global menu workaround for KDE](#linux-kde-global-menu)
   - [Flatpak most common issues](#linux-flatpak-most-common-issues)
   - [Remote SSH doesn't work](#linux-remote-ssh)
      - [Custom-build server downloads return HTTP 404](#custom-build-remote-ssh)
   - [The window doesn't show up](#linux-no-window)
- [Windows](#windows)
   - [Group Policy Objects (GPOs) are ignored](#windows-gpo)
   - ["Open with VSCodium" missing from context menu](#windows-context-menu)
   - [Windows Defender flags the installer as malware](#windows-defender)
- [Project Multiplexer](#project-multiplexer)

## <a id="linux"></a>Linux

### <a id="linux-fonts-rectangle"></a>_Fonts showing up as rectangles_

The following command should help:

```
rm -rf ~/.cache/fontconfig
rm -rf ~/snap/codium/common/.cache
fc-cache -r
```

### <a id="linux-rendering-glitches"></a>_Text and/or the entire interface not appearing_

You have likely encountered [a bug in Chromium and Electron](microsoft/vscode#190437) when compiling Mesa shaders, which has affected all Visual Studio Code and VSCodium versions for Linux distributions since 1.82. The current workaround (see microsoft/vscode#190437) is to delete the GPU cache as follows:

```bash
rm -rf ~/.config/VSCodium/GPUCache
```

### <a id="linux-kde-global-menu"></a>_Global menu workaround for KDE_

Install these packages on Fedora:

- libdbusmenu-devel
- dbus-glib-devel
- libdbusmenu

On Ubuntu this package is called `libdbusmenu-glib4`.

Credits: [Gerson](https://gitlab.com/paulcarroty/vscodium-deb-rpm-repo/-/issues/91)

### <a id="linux-flatpak-most-common-issues"></a>_Flatpak most common issues_

- blurry screen with HiDPI on wayland run:
   ```bash
   flatpak override --user --nosocket=wayland com.vscodium.codium
   ```
- To execute commands on the host system, run inside the sandbox
   ```bash
   flatpak-spawn --host <COMMAND>
   # or
   host-spawn <COMMAND>
   ```
- Where is my X extension? AKA modify product.json
   TL;DR: use https://open-vsx.org/extension/zokugun/vsix-manager

- SDKs
   see [this](https://github.com/flathub/com.vscodium.codium?tab=readme-ov-file#sdks)

- If you have any other problems with the flatpak package try to look on the [FAQ](https://github.com/flathub/com.vscodium.codium?tab=readme-ov-file#faq) maybe the solution is already there or open an [issue](https://github.com/flathub/com.vscodium.codium/issues).

### <a id="linux-remote-ssh"></a>_Remote SSH doesn't work_

Use the VSCodium's compatible extension [Open Remote - SSH](https://open-vsx.org/extension/jeanp413/open-remote-ssh).

On the server, in the `sshd` config, `AllowTcpForwarding` need to be set to `yes`.

It might requires additional dependencies due to the OS/distro (alpine).

#### <a id="custom-build-remote-ssh"></a>Custom-build server downloads return HTTP 404

Successful public-key authentication followed by an archive download 404 is a distribution problem, not an SSH-agent problem. A custom desktop build needs a server built from the same patched source for the remote operating system/architecture, including its native dependencies. Do not skip commit validation or rewrite another release's commit.

The **VSCodium Working Area Server** companion (`itcups.vscodium-custom-server`) packages this checkout's matching Linux x64/glibc server in `assets/vscodium-1.143.17954.vsix`. It is a normal VSIX, distributable through Project Hub's authenticated release store; no Hub credentials or internet access are needed on the remote host.

On another matching custom desktop, install the VSIX and Open Remote SSH **0.6.2**, then run **Working Area Server: Configure Offline Remote SSH** from the Command Palette before connecting. The command verifies exact desktop product version/commit and the archive checksum before changing settings. It refuses to overwrite existing host-specific server-path overrides.

The native backend must use the SSH client/configuration containing your hosts and keys. If those belong to MSYS or another non-default SSH home, set `remote.SSH.path` and `remote.SSH.configFile` explicitly; configuring the server archive does not migrate SSH identities or trust. This workstation uses its existing MSYS SSH executable and config, without copying private keys.

Configured behavior:

- Native SSH backend, `localServerDownload=always`, strict validation and matching server version.
- A `file:` download template keyed by `${commit}`, `${os}` and `${arch}`. The workbench copies the local archive to a temporary file; native SCP transfers it only when the remote server is missing.
- Dedicated `~/.vscodium-working-area-server/bin/<commit>` binaries and separate `data`/`extensions`. Stock `.vscodium-server` and `.vscodium-server-insiders` installations are retained, not reused or overwritten.
- **Linux x64 with glibc only** for this package. Windows, macOS, ARM and Alpine require separately built matching artifacts. A missing architecture fails rather than falling back to x64.

Build the companion from the retained archive with Python:

```text
python dev/custom-server-support/distribute.py
```

The script also accepts `--install <portable-editor-directory>` to install and configure an existing Windows portable editor without launching/reloading a window, or `--publish` to upload the VSIX to Project Hub and verify its downloaded SHA-256. Publishing refuses known release pruning or replacement of a different current package. Existing SSH settings are preserved for **Working Area Server: Restore Previous SSH Settings**, which leaves later user edits and remote installations intact. Restore settings before uninstalling the companion.

Before using `--install` for a replacement companion version, restore the previous server settings first; it is a setup tool, not an automatic updater. SSH executable/config-file selections are independent environment settings and are not changed by the companion.

The source archive is `assets/vscodium-reh-linux-x64-1.143.17954-insider-custom-e6468682.tar.gz` (generated, not committed). Its original build/native-runtime proof is in the [distribution investigation](investigations/[RESOLVED]_2026-11-30_remote-ssh-install-404--unpublished-custom-build.md). The [automatic-bootstrap investigation](investigations/[RESOLVED]_2026-12-03_remote-ssh-bootstrap--custom-server-distribution.md) records actual editor first-install/connection verification on `<redacted-ssh-host>`, with the stock server product checksum unchanged. Future custom desktop builds need a newly built matching server package; never relabel another release's commit.


### <a id="linux-no-window"></a>_The window doesn't show up_

If you are under Wayland:

- try the command `codium --verbose`
- if you see an error like `:ERROR:ui/gl/egl_util.cc:92] EGL Driver message (Error) eglCreateContext: Requested version is not supported`
- try `codium --ozone-platform=x11`

## <a id="windows"></a>Windows

### <a id="windows-gpo"></a>_Group Policy Objects (GPOs) are ignored_

VSCodium uses its own policy-watcher library (`@vscodium/policy-watcher`) which reads GPO values from a **different registry path** than VS Code.

**VSCodium reads policies from:**

```
HKLM\SOFTWARE\Policies\VSCodium\VSCodium
```

**VS Code reads policies from:**

```
HKLM\SOFTWARE\Policies\Microsoft\VSCode
```

If you are deploying VSCodium in an enterprise environment via Group Policy:

1. Copy the `.admx` template file to `C:\Windows\PolicyDefinitions\`
2. Copy the `.adml` language file to `C:\Windows\PolicyDefinitions\en-US\`
3. Open `gpedit.msc` and configure policies under the VSCodium group
4. Verify the resulting registry key exists at `HKLM\SOFTWARE\Policies\VSCodium\VSCodium` (not `Microsoft\VSCodium`)

If you set policies manually via Registry Editor, make sure you create the key at the correct path:

```
HKLM\SOFTWARE\Policies\VSCodium\VSCodium\<PolicyName>  (REG_SZ or REG_DWORD)
```

For example, to set `Update: Mode` to `none`:

```
Registry key: HKLM\SOFTWARE\Policies\VSCodium\VSCodium
Value name:   update.mode
Value type:   REG_SZ
Value data:   none
```

Per-user policies are also supported under `HKCU\SOFTWARE\Policies\VSCodium\VSCodium` (machine policies take precedence).

### <a id="windows-context-menu"></a>_"Open with VSCodium" missing from context menu_

If the **"Open with VSCodium"** option does not appear after installation (even with the checkbox checked during setup):

1. **Run the installer again** and ensure _"Add 'Open with VSCodium' action to Windows Explorer file context menu"_ is checked.
2. **Windows 11 note**: Windows 11 hides most context menu entries behind **Shift + Right-click** ("Show more options"). VSCodium's entry may be present but hidden in the new condensed menu. Try Shift + Right-click to see the classic context menu.
3. If the entry still does not appear, you can add it manually via Registry Editor:

   ```
   Key:   HKEY_CLASSES_ROOT\*\shell\Open with VSCodium
   Value: (Default) = "Open with VSCodium"

   Key:   HKEY_CLASSES_ROOT\*\shell\Open with VSCodium\command
   Value: (Default) = "C:\Program Files\VSCodium\VSCodium.exe" "%1"
   ```

   Adjust the install path to match your actual installation directory.

### <a id="windows-defender"></a>_Windows Defender flags the installer as malware_

Some users report Windows Defender detecting the VSCodium installer as `Cinjo` or another threat. This is a **false positive** caused by the unsigned nature of certain build artifacts.

- Download VSCodium **only from the official [GitHub Releases page](https://github.com/VSCodium/vscodium/releases)**.
- Verify the SHA256/SHA512 checksum of the downloaded file against the `.sha256` or `.sha512` file published alongside each release.
- If Defender blocks the installer, add an exclusion for the downloaded file, run the install, then remove the exclusion.
- You can also report the false positive directly to Microsoft via the [Windows Defender Security Intelligence submission portal](https://www.microsoft.com/en-us/wdsi/filesubmission).

## <a id="project-multiplexer"></a>Project Multiplexer

- **Project Hub or Atlas unavailable:** enable the Project Hub extension in this profile. For Atlas, check the configured authentication service and sign in, then choose **Retry**. You can still add a project or close the unavailable page.
- **Recently closed window failed to reopen:** check the original profile, project paths, remote connection and trust, then retry from **Open Recent**. Terminal recovery preserves the arrangement, names and available working directories. A session must still be available and match the original ownership to reconnect; otherwise expect a fresh shell. History does not replay commands or keep a separate scrollback archive.

- **Tile stays connecting or fails:** inspect its original error and resolver output. Manual **Retry** starts a fresh operation; restarting VSCodium does not repair authentication, trust or missing resolver/server prerequisites. Remote resolver extensions may perform internal retries in addition to the multiplexer’s three-attempt transient budget.
- **SSH aliases use the same machine:** scheduling reads literal SSH configuration without executing `Match exec` or making discovery connections. Keep canonical `HostName` values consistent. Dynamic identity or DNS canonicalization is rejected rather than guessed.
- **Custom SSH client/home:** identity discovery uses the native user SSH home and `remote.SSH.configFile`. For MSYS or another client with different home/Include syntax, select an explicit matching configuration with literal `HostName` entries; those alternate path semantics are not inferred. Use the same scheduling configuration for participating tile profiles.
- **Deleted profile:** use **Select Profile and Retry Failed Tile**, or select an existing replacement during **Recover Retained Tile Backup**. Workspace/tile/backup ownership is retained.
- **Crashed tile or missing layout:** keep the retained backup and use **Recover Retained Tile Backup**. Unknown legacy authority requires the original project URI/host and explicit confirmation. Do not rename backup directories to force another runtime.
- **Copy/Move interrupted:** use **File Transfer Recoveries**. Preserve reported staging/source/prior-destination paths until their contents are checked; do not treat a recovery receipt as permission to delete data.
- **Resource usage:** each tile owns a renderer and extension runtime. A hidden 3440×1440 smoke on this workstation reached five local project tiles in about 8 s with about 3.0 GiB aggregate private bytes; nine mixed tiles used about 5.0 GiB. These are one-run observations, not a memory limit or performance guarantee.
