<!-- order: 25 -->

# Usage

## Table of Contents

- [Sign in with GitHub](#signin-github)
- [Project Multiplexer](#project-multiplexer)
- [Accounts authentication](https://github.com/VSCodium/vscodium/blob/master/docs/accounts-authentication.md)
- [How do I run VSCodium in portable mode?](#portable)
- [How do I fix the default file manager?](#file-manager)
- [How do I press and hold a key and have it repeat in VSCodium?](#press-and-hold)
- [How do I open VSCodium from the terminal?](#terminal-support)
   - [From Linux .tar.gz](#from-linux-targz)

## <a id="signin-github"></a>Sign in with GitHub

In VSCodium, `Sign in with GitHub` is using a Personal Access Token.<br />
Follow the documentation https://docs.github.com/en/github/authenticating-to-github/creating-a-personal-access-token to create your token.<br />
Select the scopes dependending on the extension which needs access to GitHub. (GitLens requires the `repo` scope.)

### Linux

If you are getting the error `Writing login information to the keychain failed with error 'The name org.freedesktop.secrets was not provided by any .service files'.`, you need to install the package `gnome-keyring`.

## <a id="portable"></a>How do I run VSCodium in portable mode?
You can follow the [Portable Mode instructions](https://code.visualstudio.com/docs/editor/portable) from the Visual Studio Code website.
- **Windows** / **Linux** : the instructions can be followed as written.
- **macOS** : portable mode is enabled by the existence of a specially named folder. For Visual Studio Code that folder name is `code-portable-data`. For VSCodium, that folder name is `codium-portable-data`. So to enable portable mode for VSCodium on Mac OS, follow the instructions outlined in the [link above](https://code.visualstudio.com/docs/editor/portable), but create a folder named `codium-portable-data` instead of `code-portable-data`.

## <a id="file-manager"></a>How do I fix the default file manager (Linux)?

In some cases, VSCodium becomes the file manager used to open directories (instead of apps like Dolphin or Nautilus).<br />
It's due to that no application was defined as the default file manager and so the system is using the latest capable application.

To set the default app, create the file `~/.config/mimeapps.list` with the content like:
```
[Default Applications]
inode/directory=org.gnome.Nautilus.desktop;
```

You can find your regular file manager with the command:
```
> grep directory /usr/share/applications/mimeinfo.cache
inode/directory=codium.desktop;org.gnome.Nautilus.desktop;
```

## <a id="press-and-hold"></a>How do I press and hold a key and have it repeat in VSCodium (Mac)?

This is a common question for Visual Studio Code and the procedure is slightly different in VSCodium because the `defaults` path is different.

```bash
$ defaults write com.vscodium ApplePressAndHoldEnabled -bool false
```

## <a id="terminal-support"></a>How do I open VSCodium from the terminal?

For macOS and Windows:
- Go to the command palette (View | Command Palette...)
- Choose `Shell command: Install 'codium' command in PATH`.

![](https://user-images.githubusercontent.com/2707340/60140295-18338a00-9766-11e9-8fda-b525b6f15c13.png)

This allows you to open files or directories in VSCodium directly from your terminal:

```bash
~/in-my-project $ codium . # open this directory
~/in-my-project $ codium file.txt # open this file
```

Feel free to alias this command to something easier to type in your shell profile (e.g. `alias code=codium`).

On Linux, when installed with a package manager, `codium` has been installed in your `PATH`.

### <a id="from-linux-targz"></a>From Linux .tar.gz

When the archive `VSCodium-linux-<arch>-<version>.tar.gz` is extracted, the main entry point for VSCodium is `./bin/codium`.

## <a id="project-multiplexer"></a>Project Multiplexer

When there is no session to restore, launching the desktop app without a target or choosing **New Window** opens a Working Area. **Project Hub** is selected; **Atlas** shares the tile but does not request access until selected. Opening a project from the Start Page adds a project tile without replacing the pages. Direct file, folder, workspace and link opens do not add starter pages.

Drag a page tab to reorder it, drag it to an edge to split, or drop it on the other page’s header to regroup. **Split** and **Merge** do the same without dragging. Use the arrow keys to navigate, Alt+Arrow to reorder, and Delete to close a focused tab. Restoring a saved window respects its page order, splits, selection and closed pages. Use the Project Hub commands to open a closed page again.

Use **+ Project** to choose project folders. When you select Project Hub or Atlas, Explorer continues to show the last active project. Focus another project to switch the file tree. Keyboard focus stays on a page tab after Alt+Arrow, so you can continue navigating without clicking.

**File → Open Recent** and the **Open Recent** picker separate **Recently Closed Working Areas** from **Recently Closed Standalone Windows**. Each list keeps its own ten most recent windows per profile. Even a one-project Working Area stays in the first list. Entries show the close time; a Working Area shows its project count, up to three names and how many more it contained. Search the picker for any project name, including those beyond the preview. Independent terminals and extra views do not count as projects.

Empty windows are excluded from window history. Individual project tile closes have separate history: **Working Area: Reopen Closed Tile** restores the latest closed tile, with **Ctrl+Shift+T** as a fallback when no closed editor remains. Choosing a window restores its arrangement in a new window. Successful recovery removes the entry; failed recovery leaves it for retry. Automatic session restore removes matching entries. **Clear Recently Opened** clears both window lists.

Closing a window or tile silently backs up dirty files and untitled editors by default (`multiplexer.hotExitOnClose`). Opening the project again restores its saved files, editor positions, terminal split/tab layout, directories, recent scrollback and active agent bindings. Missing files are skipped with one warning; unavailable SSH projects retain their saved state for retry.

Use **Open Project Multiplexer** from the Command Palette to select project folders, or launch explicitly:

```sh
codium --project-multiplexer /path/to/project-a /path/to/project-b
codium --project-multiplexer
```

The second command restores the saved layout. Multiple independent Working Area windows are supported and persisted per host window. By default, standard folder/workspace opens route into the active Working Area when triggered from a Working Area window and stay standalone from standalone windows (`multiplexer.openFoldersInWorkingArea: "whenInWorkingArea"`).

- Append projects with **+ Project** or **Add Projects to Working Area**. Select recent folders or Browse for multiple folders. Opening an existing workspace reuses its runtime when URI, remote authority and profile match; **Open another instance** is explicit.
- Standard folder and workspace opens (**File → Open Folder**, **Open Recent**, Welcome, `vscode.openFolder`, plain CLI opens) are controlled by the application-scoped setting `multiplexer.openFoldersInWorkingArea`:
  - `"whenInWorkingArea"` *(default)*: routes standard folder/workspace opens into the active Working Area when triggered from a Working Area tile or host, while keeping standard standalone behavior from standalone windows.
  - `"always"`: routes standard folder/workspace opens into the Working Area regardless of caller window (including cold-start CLI folder opens), except explicit standalone reuse (`forceReuseWindow`).
  - `"off"`: never routes standard opens into the Working Area (opens triggered from a Working Area create a new standalone window without repurposing the Working Area host or tiles).
  - Explicit **New Window** actions (`forceNewWindow` / `forceNewWindowForWorkspace` / `--new-window`) always open a standalone window under all modes.
- Drag a tile's title handle onto any pane's **edges** to split (left/right/above/below), onto a pane's **center** to swap positions, or onto the working area's **outer rim** to create a full-width row or full-height column across existing splits. A live ghost preview with an action badge (`Split`, `Full-width`, `Full-height`, `Swap`) shows the exact resulting footprint before drop. Drag independent per-branch sashes to resize adjacent columns or rows without affecting unrelated rows/columns, and double-click any sash to equalize that split branch. Tile headers keep **Add** (`+` / `+ Add`), a **`⋮` kebab menu** (**Add Projects…**, **Layout…**, **Transfer Files…**, **Detach to Separate Window**), and **Close** (`×`) directly accessible; on narrow/portrait tiles (`< 440px`), headers automatically switch to a compact `44px` two-tier layout (full machine name and tags on the top micro-bar, full project name and controls below) so project names stay readable. Saved v1 track-grid layouts automatically migrate to the v2 split-tree format on load.
- The focused tile supplies the shared sidebar and top menu. Each project has an independent workbench, extension host and settings/profile context. File, terminal and view surfaces retain their owning project's runtime; they do not start another project or shell merely to display existing content elsewhere. Separate project instances do not share unsaved buffers.
- Working Area tile headers and Project Area tab bars (`Files`/`Terminal`/`Output`/`Ports`/`Problems`, open file tabs, and nested terminal pane tabs) support per-machine subtle color tinting, a segmented `[machine | project]` capsule with machine and project icons, and compact icon-first project tag chips (`+N` overflow on narrow tiles; High Contrast themes keep borders/capsules without background washes). Configure via application-scoped settings:
  - `multiplexer.machineTint.enabled` *(default `true`)* and `multiplexer.machineTint.strength` (`0–100`, default `45`).
  - `multiplexer.machineTint.syncSource`: `"projectHub"` *(default — syncs machine colors through the Project Hub extension)* or `"off"` *(manual colors only)*. Existing `"agentTrackerAtlas"` settings use Project Hub automatically.
  - `multiplexer.machineTint.colors`: manual per-machine `#rgb`/`#rrggbb` overrides (or `"none"` to opt a machine out; manual entries override synced colors). Use **Working Area: Set Machine Tint Color…** or **Working Area: Sync Machine Colors** from the Command Palette, and toggle tag chips with `multiplexer.machineTint.showTags`.
- Project tiles contain **Files**, **Terminal**, **Output**, **Ports** and **Problems**. Only Files has a second row of file tabs. Non-file extension panels (such as WebviewPanels, Settings, Extensions, and Integrated Browser tabs) open as closable upper-level tabs beside Files/Terminal/Output/Ports/Problems instead of inside Files. Each project remembers its last opened built-in tab (`Files`, `Terminal`, `Output`, `Ports`, or `Problems`) per workspace; new project windows open on **Terminal** by default. Switching utilities retains terminal sessions; native channel/instance controls remain available.
- In **Files**, click **+ New File** when no editors are open, or **+** beside the file tabs to start another untitled file. You can type immediately and choose a name and location on Save. Closing the last file hides the tab row and brings back **+ New File**.
- Use **Ctrl+Alt+Arrow** for spatial navigation and **Ctrl+Alt+1…9** for visual-order selection.
- Tap **Ctrl+Tab** to return to the last tab you used in this project. Tap again to switch back. Keep **Ctrl** held for 200 ms or press **Tab** again to show a row of recent tabs centered over the Working Area. **Tab** steps toward older visits, **Shift+Tab** reverses, and both wrap. Release **Ctrl** to focus the selection or press **Esc** to cancel. Highlighting a terminal does not acknowledge its alerts.
- Each visited file, terminal session (including splits), utility such as Ports, and extension or browser tab has its own entry. Separate tiles owned by the project participate in place. Other projects, windows, closed tabs and background opens are excluded. With no previous visit, nothing switches. After restart, only reliably matched returning items retain their order; the shortcut never reopens a tab or starts a shell.
- Trust dialogs, Quick Pick, Notification Center, overlapping context menus/`ContextView` dropdowns, and menubar dropdowns elevate cleanly above sibling tiles until dismissal. Non-modal notification toasts anchor inside their owning tile's visible bounds (clamped to narrow tile widths) so they are never hidden behind sibling projects and never block clicks on other tiles.
- Geometry, content, active tile, profiles and editor state persist. Saved runtimes start eagerly. Same-host SSH starts are serialized with a one-second interval after settlement. Declared transient startup failures retry after one and two seconds; permanent failures require manual Retry. SSH resolver extensions can perform additional internal connection attempts.
- Closing a tile or shell checks every affected runtime's unsaved state. An unavailable/crashed renderer requires explicit native approval; it is never treated as clean.
- **Copy Files to Another Tile** and **Move Files to Another Tile** require explicit source, destination and replacement confirmation. Move retains the original under a reported recovery path; replacement retains the prior destination. These operations do not merge directories or silently delete uncertain data. Use **File Transfer Recoveries** to inspect receipts and retained paths.
- **Recover Retained Tile Backup** reopens retained unsaved data. Legacy backups without known authority require the original runtime and explicit confirmation. A deleted profile requires an existing replacement; **Select Profile and Retry Failed Tile** changes the profile without changing the tile/workspace identity.

SSH requires a compatible remote resolver extension and its working SSH configuration/trust. The multiplexer does not install credentials, bypass host verification or change remote services. Each project runtime consumes its own workbench/extension-host resources; its surfaces share those services.

### Terminals, files and extension views

Inside a working-area project:

- Drag an existing terminal tab inside a project's **Terminal** tab to split panes (local edges, self-pane edge split when a pane has 2+ tabs, or full-width/full-height outer rims) or drop onto a pane center to stack as tabs; each terminal pane provides its own compact tab bar with `+`, **Split Right**, and **Split Down** controls plus smooth live sash resizing and double-click branch equalization. Drag a terminal tab outside the **Terminal** tab onto another tile or onto the working-area header to promote it into an independent source-owned Working Area tile. Cross-project center drops are rejected rather than moving a session into the wrong runtime.
- **Move Terminal to Working Area** promotes the existing session without changing its project owner. **New Terminal** and **New Terminal Tile in Working Area** instead open an independent tile in the focused machine account’s home directory. Closing the source project leaves the new tile running. An SSH failure offers tile retry, not a local replacement shell.
- **New Terminal Tab** (`Ctrl+K Ctrl+Shift+T`, `Cmd+K Cmd+Shift+T` on macOS) adds a tab to the last active pane. **Split Terminal** splits the largest pane, preferring the active pane on ties. The new shell goes right or below according to available columns and rows relative to 80×24. An empty view gets one shell. Both commands reveal Terminal and inherit the destination shell’s directory, falling back to the project root or independent account’s home.
- These Terminal menu, Command Palette and keyboard actions use the current Working Area’s last focused tile. A separate nonterminal panel routes tabs and splits to its owner; without an owner they open an independent tile. An empty Working Area uses the local account. Standalone windows keep their native commands.
- The project's **Terminal** tab uses the same native terminal service and persists its multi-pane split layout, working directories, and scrollback across reloads, VSCodium restarts (closing a Working Area window, quitting, or restarting for updates), and Combine/Detach. Tracked `agy` and `omp` sessions (via OSC 6337) can also resume automatically in their revived tabs via `multiplexer.terminalPersistence.resumeAgents` (`"auto"` default: staggered, deduplicated `asess recover`, `"prompt"`: one-click Resume notification, or `"off"`). Agent launch menus offer **Default terminal location** or **Project Terminal**; the latter opens as a new tab in the active pane of the project's nested Terminal tab.
- **Open Active Editor as Working Tile** (and dragging file or upper-level panel tabs onto Working Area tile edges) promotes live files, terminals, Integrated Browser tabs, and extension panels into Working Area tiles. **Return to Project** returns its contents before removing the surface, while **Close** closes the tile directly. **Open Atlas** focuses its existing page wherever you placed it.
- **Move View to Working Area** selects a native or extension-contributed view. When the interface must be recreated, the warning explains the state risk; Cancel leaves it in place. The owning extension host is retained.

### Session recovery

Active `omp` and `agy` tabs persist their session ID, broker ID, background/foreground origin and input ownership. Recovery uses `asess recover --agent … --session …`: it reattaches a live broker before considering restart-and-resume, preserving read-only views and refusing uncertain ownership. Tabs explicitly exited before close retain **Ended** and scrollback without launching another agent. Explicitly detached tabs return as plain shells.

Opening a project also discovers running `asess` sessions with no attached views on that project's machine, with exact-directory matching: sibling `.worktrees/<topic>` sessions are never silently attached to the main checkout. Already bound or pending sessions are skipped. Discovery is headless and bounded; a missing or unavailable `asess` does not prevent opening the project. Integrations can disable discovery with `autoAttachDetached: false`.

A contested session opens read-only. **Read-only · Take over Input** in Project Terminal, the terminal context menu, and the standalone status-bar action explicitly transfer input to that view in place. The read-only indicator clears only when the running client confirms writable ownership through OSC.

**EditorBridge v2** advertises session recovery, project open and closed-history capabilities. Hub Notifier uses authenticated loopback requests to recover/focus exact sessions, open projects, list closed windows/tiles and reopen a selected history entry without OS URL-trust dialogs. Project Hub can invoke the equivalent `workbench.action.workingArea.launchSession`, `getClosedHistory` and `reopenClosedEntry` workbench commands. Unauthenticated external `vscodium-insiders://working-area/open` links carrying agent or session intent still require native approval. Native-host command argv is restricted to the fenced `omp-atlas-attach` protocol; arbitrary shell commands are rejected.

### Hub Notifier terminal attention & click-to-jump

When **Hub Notifier** desktop is running alongside VSCodium (same user session and matching elevation level), VSCodium connects automatically to Hub Notifier's authenticated loopback WebSocket bridge (`127.0.0.1`, discovered via `%LOCALAPPDATA%\hub_notifier\editor-bridge.json` on Windows or `$XDG_RUNTIME_DIR/hub-notifier/editor-bridge.json` on Linux) and correlates running `agy` and `omp` agent sessions to their exact terminal tabs via private `OSC 6337` escape sequences plus persistent `VSCODIUM_TERMINAL_ID` fallback:

- **Visual indicators (13-state two-tier taxonomy, `violet-async-distinct` + `softened-amber`):**
  - Exact 14 observable states (`approval` `!`, `question` `?`, `review` `◎`, `fail` `✗`, `limit` `⊘`, `done` `✓`, `stall` `⏳`, `work` spinner, `delegated` `⇄` Electric Indigo-Periwinkle `#818cf8`, `waiting_bg` `◌` / CSS clock-hand violet/indigo, `starting` dim spinner, `aborted` `■`, `idle` dot, `ended` `⏹`) roll into ~6 color families in VSCodium chrome while keeping exact sub-state glyphs, pills, and hover tooltips (including `wait_summary` breakdown for `Delegated` and `Waiting for processes`, e.g. `2 delegated (hub-notifier · #01a2b128), 1 council`).
  - Nested Project Area terminal tabs show shaped semantic icons (including crisp CSS 12:15 clock hands inside the `14px` `#a78bfa` violet circle for `waiting_bg`), a 2px top accent bar (subtle muted strips on `aborted` and `ended`), subtle semantic tab fills, and rich hover tooltips; split panes highlight their perimeter with the highest-priority terminal state and pulse unfocused `Needs input` panes.
  - The Project Area **Terminal** utility tab displays a priority counter badge (`! 1`, `? 1`, `◎ 1`, `✗ 1`, `⊘ 1`, `✓ 1`, `⏳ 1`, `◌ 1`, `↻ 1`) so alerts stay visible while editing in **Files**.
  - Working Area project tile headers and promoted standalone terminal tiles display a full 2px border accent, a right-edge semantic header wash (preserving the left machine-tint capsule and rail, with violet/indigo `#a78bfa` for `Waiting for processes` to stay distinct from Teal Remote-SSH tint), and a clickable priority pill beside **Layout**/**Close** that jumps straight to that tile's highest-priority terminal. High Contrast themes keep crisp borders, icons, and pills without background washes.
  - Standalone VSCodium windows show matching per-terminal status accents on bottom-panel terminal list rows and a clickable status-bar counter item (also available via Command Palette: **Terminal: Focus Highest-Priority Agent Terminal**).
- **Click-to-jump from Hub Notifier:** Clicking a session toast or feed row focuses its exact Working Area tile, **Terminal** utility, split pane and terminal tab. If it is not open, authenticated recovery restores the project and recovers that session in its nested **Project Terminal**. A success acknowledgement requires an OSC-confirmed session binding, not merely an opened window.
- **Latched focus calming & lifecycle rules:**
  - **Needs input (`approval` / `question` / `review`):** Focusing the terminal immediately latches pulsing off for that prompt across all surfaces (tab, split pane, Working Area tile outer border, and standalone row) even after clicking away, stepping amber chrome down to a softened static amber (`~50%` opacity) and dismissing Hub Notifier's floating desktop popup without clearing the open ask. A Working Area tile's outer border stops pulsing only once every `Needs input` terminal inside that tile has been focused. Pulsing resumes only when a new prompt arrives (`attention_since` advances).
  - **Unseen outcomes (`done` / `fail` / `limit`):** Persist indefinitely (no 5-minute auto-expiry) until ~1.5 seconds of focused dwell or a keypress in VSCodium, which transitions them to `Idle` in VSCodium, Hub Notifier, `agent-tracker`, and `agy`/`omp` CLI statuslines. If a turn finishes while that terminal is *already* focused, the badge stays visible until your next keypress or a blur→refocus dwell.
  - **`aborted` & `ended`:** `Ctrl+C` aborts stay `■ Aborted` until your next prompt/keypress. Clean `omp` CLI exits emit `OSC 6337 state=exit` and leave a sticky `⏹ Ended` badge on the open tab until re-attach or close (`agy` CLI lacks a `SessionEnd` hook and transitions via `agent-tracker` process-end instead); persistent broker detaches (`state=detach`) clear the binding back to a plain shell.
- **Settings & opt-out:** Toggle terminal attention chrome via `multiplexer.terminalAttention.enabled` *(application-scoped, default `true`)*. Set `VSCODIUM_AGENT_OSC=0` in a terminal environment to disable `OSC 6337` emission. If Hub Notifier is closed, VSCodium stays silent with no error popups and reconnects automatically when Hub Notifier restarts.

Project Hub in a capable build is caller-aware: if the exact project (URI, remote authority and profile) is already open in any window or Working Area tile, clicking focuses it; otherwise, clicks inside a Working Area add a tile to *that* Working Area, clicks in an empty window adopt *that* empty window in-place as a new independent Working Area, and clicks in a workspace-bearing standalone window replace the workspace in-place (with Ctrl-click opening a new background standalone window and Shift-click opening a new standalone window). Alt-click always opens a standalone window. OMP/AGY actions require the selected executable on the target machine and never fall back to another provider. Hub Notifier exposes equivalent explicit launch choices; phone relays require a connected desktop advertising version 1 launch capabilities. Acceptance acknowledges dispatch, not completed remote connection or agent startup.

External working-area links disclose the registered project and any different exact requested file/directory before opening. If that path is a directory it becomes the project folder; agent approval names both targets. Standalone opening creates a distinct window rather than reusing a matching existing project window.

### Combine and detach

Use **Combine Project Window into Working Area**, drag an ordinary project's **Project** handle from its status bar into a Working Area host, or drag a project tile's header directly from one Working Area window into another Working Area window (splitting at the hovered pane edge or outer rim; auxiliary surface tiles belong to their owning project and move with it rather than independently). If the status bar is hidden, use the Command Palette command. **Detach Project into Separate Window** reverses the destination. Only windows in the same supported running VSCodium installation/process participate; dragging an OS title bar or another installation is not a lossless transfer.

Existing BrowserWindow contents cannot move live through Electron's current hosting API. The feature therefore asks before recreation: editor groups, dirty text and selections are verified at the destination before source close; supported native terminals retain their original processes, but terminal displays and extension interfaces are recreated. Undo/debugging/transient UI state is not promised. Duplicate live projects and unsupported custom terminals/editors abort cleanly without leaving a close veto stuck. If a Remote-SSH server lacks `$beginTerminalTransfer` (older/stock server), transfer rolls back cleanly and offers an explicit **Move & Recreate Terminals** confirmation (preserving editors, dirty buffers, and terminal split layout/CWDs) alongside a reminder to update the remote server for lossless terminal moves. Ordinary dirty-close Cancel keeps the source open.

Group topology and split weights are restored; a smaller destination viewport enforces the editor's minimum group sizes. The resulting layout is sealed during handoff rather than requiring impossible pixel proportions.

Both sides of text-diff and side-by-side editors are checked, including unsaved text. A changed editor, newly loaded model or selection during handoff can veto source close; the source and protected copy remain available rather than accepting stale data. Detach reserves terminal startup until handoff settles, so restoring the window does not create a replacement default shell.

An interrupted operation retains native terminal ownership and protected editor checkpoints. Use **Recover Project Handoff and Unsaved Editors** for coordinated recovery; generation-loss recovery opens protected dirty text as distinct untitled editors rather than attaching a replacement process to an old identity.

### Local Windows build

The side-by-side installation uses the **VSCodium - Working Area** Start Menu shortcut and `%LOCALAPPDATA%/Programs/VSCodium Insiders - Working Area`. Its portable `data` directory keeps settings, shared storage and extensions separate from existing VSCodium windows; existing profiles/windows are not migrated or restarted. Project Hub and Open Remote SSH are included. Automatic product, extension and Hub updates are disabled in this custom profile so an upstream update does not replace the unpublished feature build.

The `vscodium-insiders` URL command points to this installation for external project launches. The old **VSCodium Insiders** shortcut and Multiplexer installation remain available; use the new shortcut for these features. No Notifier/tracker server deployment is implied by installing the editor.

### Project Hub–backed auto-updates (Windows)

User-writable Windows x64 folder installations (`VSCodium Insiders - Multiplexer`) can update automatically from Project Hub's release store (`/downloads/vscodium.json`) via the `itcups.project-hub` extension:

- Controlled by the application-scoped setting `projectHub.editorAutoUpdate`: `"auto"` *(default: background download, SHA-256 verify, and stage, then prompt **Restart to Update**)*, `"notify"` *(ask before downloading)*, or `"off"`.
- Run **Project Hub: Check for VSCodium Update** (`projectHub.checkForEditorUpdates`) from the Command Palette at any time.
- Installed version and commit parity are tracked in `.hub-release.json` beside `VSCodium - Insiders.exe` (falling back to normalized `resources/app/product.json`). If a new build changes the embedded VS Code `commit` SHA, the Restart prompt notes whether a matching Linux Remote-SSH server (`server_linux_x64`) is published on Project Hub.
- Clicking **Restart to Update** triggers a clean quit and runs a detached headless swap helper staged in `%TEMP%` that waits up to 60 seconds for all target processes to exit (aborting cleanly without force-killing if a dirty-editor prompt is cancelled), swaps atomically with automatic rollback on error, retains the latest 1 `.bak-*` rollback directory, and relaunches VSCodium.
- Disabled automatically in stock VS Code, `VSCODE_DEV=1` runs, Inno Setup (`unins000.exe`) installs, and read-only system directories (`Program Files`, `Windows`).
