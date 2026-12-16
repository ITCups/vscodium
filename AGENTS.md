# AGENTS.md — vscodium

**Evolving Document:** This file evolves as the project progresses. Confirm material changes with the user before rewriting existing rules.

---

## Session Start

- Load the `lessons-learned` skill and read the user and project root lesson catalogs if present.
- Before any ssh/API call to a remote device, API, or host, load `live-system-safety` and check target notes if present.

---

## Project Goal

Custom VSCodium Insiders build checkout with the opt-in **Project Multiplexer** desktop layout, matching Linux x64 Remote-SSH server packaging (`dev/custom-server-support/`), and Project Hub Release Store publishing (`scripts/publish_hub_release.py`).

---

## Project Structure

```text
vscodium/
├── prepare_assets.sh             # Top-level asset packaging (Windows/Linux/macOS + REH server + CLI)
├── version.sh                    # BUILD_SOURCEVERSION derivation from RELEASE_VERSION
├── build/
│   ├── windows/prepare_assets.sh # Windows setup EXE, portable ZIP, MSI packaging
│   └── linux/prepare_assets.sh   # Linux TAR, DEB, RPM packaging
├── dev/custom-server-support/    # Offline Linux x64 server VSIX companion & distribute.py
├── scripts/
│   ├── publish_hub_release.py    # Conflict-guarded Project Hub release publisher (stdlib Python 3.10+)
│   └── test_publish_hub_release.py # Unit tests for publish_hub_release.py
├── docs/
│   ├── usage.md                  # Project Multiplexer usage
│   └── troubleshooting.md        # Custom-build Remote SSH & troubleshooting
├── assets/                       # Ignored local build outputs (desktop/server archives, VSIX)
└── _review/                      # Ignored local verification receipts and proofs
```

---

## Publishing Releases to Project Hub

**Standard rollout rule:** After rebuilding `VSCode-win32-x64`, publish the new desktop build to Project Hub (`python scripts/publish_hub_release.py --package-win32-zip --auto-bump-patch`) so installed VSCodium instances fetch and apply it via the Project Hub auto-updater extension. Do not recommend manual local directory swaps (`_review/swap-multiplexer-install.ps1`) as the default update path unless the user explicitly requests a manual local swap.

VSCodium Insiders client and remote-server builds are published to Project Hub (`slug: vscodium`) via `scripts/publish_hub_release.py`:

- **Artifact mapping (3-part SemVer `X.Y.Z`):**
  - `win32_x64_setup` → `vscodium-<X.Y.Z>-win32-x64-setup.exe`
  - `win32_x64` → `vscodium-<X.Y.Z>-win32-x64.zip`
  - `linux_x64` → `vscodium-<X.Y.Z>-linux-x64.tar.gz`
  - `server_linux_x64` → `vscodium-<X.Y.Z>-server-linux-x64.tar.gz`
- **Version normalization:** Prerelease suffixes (`-insider`) are stripped; 4-part upstream versions `A.B.C.D` (with `D < 100000`) map monotonically to `A.B.<C * 100000 + D>`, or override explicitly with `--version X.Y.Z`.
- **Mandatory pre-flight guards:**
  1. Every artifact must be non-empty and `<= 512 MiB` (Project Hub upload limit).
  2. Embedded VS Code `commit` SHA is read from `product.json` (or `--commit`) and passed as `--git-commit` to `phub release publish vscodium ...`. Any included `server_linux_x64` tarball is inspected without extraction to verify its internal `product.json` `commit` matches.
  3. Git upstream check aborts if local `HEAD` is behind `@{u}`.
  4. `phub release info vscodium --json` monotonic guard aborts if the server is ahead overall or already has the same version for any artifact key being published (unless `--verify-only` with matching SHA-256). Multi-machine builds (e.g., Windows client on workstation, Linux server on home server) can publish different artifact keys for the same `X.Y.Z`.

### Common Commands

```bash
# Run unit tests for the publisher
python -m unittest discover -s scripts -v

# Dry-run packaging VSCode-win32-x64 into a root-layout ZIP with .hub-release.json and monotonic patch bump
python scripts/publish_hub_release.py --package-win32-zip --auto-bump-patch --dry-run --skip-git-fetch

# Package and publish to Project Hub (auto-bumps X.Y.Z patch when base version is already published)
python scripts/publish_hub_release.py --package-win32-zip --auto-bump-patch

# Dry-run against existing local assets/ and VSCode-win32-x64/resources/app/product.json
python scripts/publish_hub_release.py --dry-run

# Publish existing assets/ to Project Hub
python scripts/publish_hub_release.py
```

### Client/Server Commit Parity

Remote-SSH server directories (`~/.vscodium-server-insiders/bin/<commit>/` or `~/.vscodium-working-area-server/bin/<commit>/`) are keyed by the exact `commit` SHA in `product.json`. Never publish or install a mismatched server archive. Use `ai-agents`'s `skills/hub-sync/scripts/vscodium_sync.py` to verify manifest `git_commit` parity against local `product.json` before applying remote-server updates.
