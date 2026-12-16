#!/usr/bin/env python3
"""Stage and publish VSCodium Insiders client/server release artifacts to Project Hub.

Maps VSCodium Insiders build outputs to Project Hub's 3-part SemVer naming convention:
  - win32_x64_setup  -> vscodium-<X.Y.Z>-win32-x64-setup.exe
  - win32_x64        -> vscodium-<X.Y.Z>-win32-x64.zip
  - linux_x64        -> vscodium-<X.Y.Z>-linux-x64.tar.gz
  - server_linux_x64 -> vscodium-<X.Y.Z>-server-linux-x64.tar.gz

Version normalization:
  Project Hub's release store expects 3-part numeric SemVer (`X.Y.Z`).
  - Prerelease/build suffixes (`-insider`, `-insider-custom-...`, `+...`) are stripped.
  - 3-part numeric versions (`1.143.17954`) are preserved verbatim.
  - 4-part upstream versions (`A.B.C.D`, e.g. `1.96.2.25010`) map monotonically to
    `A.B.<C * 100000 + D>` (for `D < 100000`), or can be overridden via `--version X.Y.Z`.

Safety guards:
  - Verifies every artifact is non-empty and <= 512 MiB (Project Hub upload limit).
  - Extracts the embedded VS Code `commit` SHA from `product.json` (or `--commit`) and
    verifies any included `server_linux_x64` tarball's internal `product.json` matches
    that exact commit SHA before uploading.
  - Checks Git upstream (`HEAD..@{u}`) and aborts if local branch is behind upstream.
  - Checks `phub release info vscodium --json` (or `--server-manifest`) to enforce
    monotonic versions per `(project, artifact_key)` while allowing multi-machine builds
    to publish different artifact keys for the same `X.Y.Z`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_SLUG = "vscodium"
MAX_BYTES = 512 * 1024 * 1024  # 512 MiB Project Hub Release Store cap
SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
NUMERIC_VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:\.(\d+))?(?:[-+].*)?$")
HEX_COMMIT_RE = re.compile(r"^[0-9a-f]{7,40}$", re.IGNORECASE)
HEX_FULL_COMMIT_RE = re.compile(r"^[0-9a-f]{40}$", re.IGNORECASE)
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
HTTP_404_RE = re.compile(
    r"(?:\bhttp\s*404\b|\bstatus(?:\s+code)?[:=\s]+404\b|\b404\s+not\s+found\b|\bno\s+releases?\s+found\b)",
    re.IGNORECASE,
)
GIT_TIMEOUT_SECONDS = 60
PHUB_INFO_TIMEOUT_SECONDS = 60
PHUB_PUBLISH_TIMEOUT_SECONDS = 600

# Maps Project Hub artifact_key -> filename suffix after `vscodium-<X.Y.Z>`
ARTIFACT_SUFFIXES: dict[str, str] = {
    "win32_x64_setup": "-win32-x64-setup.exe",
    "win32_x64": "-win32-x64.zip",
    "linux_x64": "-linux-x64.tar.gz",
    "server_linux_x64": "-server-linux-x64.tar.gz",
    "vsix": ".vsix",
}

DEFAULT_PRODUCT_JSON_CANDIDATES: tuple[str, ...] = (
    "VSCode-win32-x64/resources/app/product.json",
    "VSCode-linux-x64/resources/app/product.json",
    "vscode/product.json",
    "product.json",
)

HUB_RELEASE_FILENAME = ".hub-release.json"
DEFAULT_WIN32_BUILD_DIR = "VSCode-win32-x64"
WIN32_ZIP_COMPRESSLEVEL = 6
WIN32_REQUIRED_FILES: tuple[str, ...] = (
    "VSCodium - Insiders.exe",
    "resources/app/product.json",
    "resources/app/out/mainImpl.js",
    "resources/app/out/vs/workbench/workbench.desktop.main.js",
)
FILE_ATTRIBUTE_REPARSE_POINT = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)


@dataclass(frozen=True)
class StagedArtifact:
    artifact_key: str
    source_path: Path
    staged_path: Path
    size: int
    sha256: str


def parse_version(raw: str) -> tuple[int, int, int]:
    m = SEMVER_RE.fullmatch(raw.strip())
    if not m:
        raise ValueError(f"Invalid SemVer version: {raw!r} (expected X.Y.Z)")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def normalize_version(raw: str) -> str:
    """Normalize an upstream VSCodium/Insiders version string into 3-part numeric `X.Y.Z`."""
    cleaned = raw.strip()
    m = NUMERIC_VERSION_RE.fullmatch(cleaned)
    if not m:
        raise ValueError(
            f"Cannot normalize version {raw!r} to X.Y.Z; pass --version X.Y.Z explicitly."
        )
    major, minor, patch = int(m.group(1)), int(m.group(2)), int(m.group(3))
    fourth = m.group(4)
    if fourth is None:
        return f"{major}.{minor}.{patch}"
    build_num = int(fourth)
    if build_num >= 100000:
        raise ValueError(
            f"4th version segment {build_num} in {raw!r} exceeds 99999; "
            "pass --version X.Y.Z explicitly to preserve monotonic ordering."
        )
    return f"{major}.{minor}.{patch * 100000 + build_num}"


def suggest_next_patch(version: str) -> str:
    major, minor, patch = parse_version(version)
    return f"{major}.{minor}.{patch + 1}"


def auto_bump_patch(
    base_version: str,
    manifest: dict[str, Any] | None,
    artifact_keys: set[str] | list[str] | tuple[str, ...],
) -> str:
    """Bump patch Z monotonically when Project Hub already has base_version (or newer on same X.Y).

    Fails closed if the server manifest has a higher major.minor than base_version.
    """
    b_maj, b_min, b_pat = parse_version(base_version)
    if not manifest:
        return f"{b_maj}.{b_min}.{b_pat}"

    server_versions: list[tuple[int, int, int]] = []
    overall_raw = str(manifest.get("version") or "").strip()
    if overall_raw:
        server_versions.append(parse_version(overall_raw))

    files = manifest.get("files") or {}
    for key in artifact_keys:
        entry = files.get(key)
        if not entry:
            continue
        srv_key_raw = str(entry.get("version") or "").strip()
        if srv_key_raw:
            server_versions.append(parse_version(srv_key_raw))

    if not server_versions:
        return f"{b_maj}.{b_min}.{b_pat}"

    for s_maj, s_min, s_pat in server_versions:
        if (s_maj, s_min) > (b_maj, b_min):
            raise ValueError(
                f"Cannot --auto-bump-patch: server version {s_maj}.{s_min}.{s_pat} has higher "
                f"major.minor than base version {base_version}."
            )

    same_xy_patches = [s_pat for s_maj, s_min, s_pat in server_versions if (s_maj, s_min) == (b_maj, b_min)]
    if not same_xy_patches:
        return f"{b_maj}.{b_min}.{b_pat}"

    max_srv_patch = max(same_xy_patches)
    if max_srv_patch >= b_pat:
        return f"{b_maj}.{b_min}.{max_srv_patch + 1}"
    return f"{b_maj}.{b_min}.{b_pat}"


def _is_reparse_point(path: Path) -> bool:
    if path.is_symlink():
        return True
    try:
        st = os.lstat(path)
    except OSError:
        return False
    attrs = getattr(st, "st_file_attributes", 0)
    return bool(attrs & FILE_ATTRIBUTE_REPARSE_POINT)


def package_win32_zip(
    source_dir: Path,
    out_zip: Path,
    *,
    version: str,
    commit: str,
    max_bytes: int = MAX_BYTES,
    compresslevel: int = WIN32_ZIP_COMPRESSLEVEL,
) -> Path:
    """Package a built Windows x64 VSCodium directory into a root-layout ZIP with .hub-release.json."""
    parse_version(version)
    clean_commit = commit.strip()
    if not HEX_FULL_COMMIT_RE.fullmatch(clean_commit):
        raise ValueError(f"Expected full 40-char commit SHA for .hub-release.json, got {commit!r}")

    if not source_dir.is_dir():
        raise FileNotFoundError(f"Windows build directory not found: {source_dir}")
    if _is_reparse_point(source_dir):
        raise ValueError(f"Refusing to package reparse point / symlink build root: {source_dir}")

    for rel_req in WIN32_REQUIRED_FILES:
        req_path = source_dir / rel_req
        if _is_reparse_point(req_path) or not req_path.is_file():
            raise ValueError(f"Build directory {source_dir} is missing required file: {rel_req}")

    entries: list[tuple[Path, str]] = []
    for root, dirs, files in os.walk(source_dir, topdown=True, followlinks=False):
        root_path = Path(root)
        dirs.sort()
        files.sort()
        for dname in dirs:
            dpath = root_path / dname
            if _is_reparse_point(dpath):
                rel = dpath.relative_to(source_dir).as_posix()
                raise ValueError(f"Refusing to package symlink/reparse point directory: {rel}")
        for fname in files:
            fpath = root_path / fname
            rel = fpath.relative_to(source_dir).as_posix()
            if _is_reparse_point(fpath):
                raise ValueError(f"Refusing to package symlink/reparse point file: {rel}")
            if rel == HUB_RELEASE_FILENAME:
                continue
            entries.append((fpath, rel))

    out_zip.parent.mkdir(parents=True, exist_ok=True)
    tmp_zip = out_zip.with_name(out_zip.name + ".tmp")
    if tmp_zip.exists() or tmp_zip.is_symlink():
        tmp_zip.unlink()

    sidecar = {
        "schema_version": 1,
        "app": PROJECT_SLUG,
        "artifact_key": "win32_x64",
        "version": version,
        "git_commit": clean_commit,
        "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }

    try:
        with zipfile.ZipFile(
            tmp_zip,
            mode="w",
            compression=zipfile.ZIP_DEFLATED,
            compresslevel=compresslevel,
        ) as zf:
            for fpath, rel in entries:
                zf.write(fpath, arcname=rel)
            zf.writestr(HUB_RELEASE_FILENAME, json.dumps(sidecar, indent=2) + "\n")
        validate_artifact_size(tmp_zip, max_bytes=max_bytes)
        os.replace(tmp_zip, out_zip)
    except Exception:
        if tmp_zip.exists():
            try:
                tmp_zip.unlink()
            except OSError:
                pass
        raise
    return out_zip


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_phub() -> str:
    found = shutil.which("phub")
    if found:
        return found
    local_bin = Path.home() / ".local" / "bin" / ("phub.exe" if os.name == "nt" else "phub")
    if local_bin.is_file():
        return str(local_bin)
    return "phub"


def find_git() -> str:
    if os.name == "nt":
        for env_key in ("ProgramFiles", "ProgramFiles(x86)"):
            base = os.environ.get(env_key)
            if base:
                candidate = Path(base) / "Git" / "cmd" / "git.exe"
                if candidate.is_file():
                    return str(candidate)
    found = shutil.which("git")
    return found or "git"


def _resolve_upstream_ref(git_bin: str, repo_root: Path) -> str | None:
    """Resolve the upstream tracking ref for HEAD without using `@{u}` braces.

    MSYS2's `git.exe` applies brace expansion to raw Windows argv (`HEAD..@{u}` -> `HEAD..@u`).
    Using `symbolic-ref` + `for-each-ref --format=%(upstream)` avoids `{}` completely.
    """
    sym_r = subprocess.run(
        [git_bin, "-C", str(repo_root), "symbolic-ref", "-q", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
        timeout=GIT_TIMEOUT_SECONDS,
    )
    head_ref = (sym_r.stdout or "").strip()
    if sym_r.returncode != 0 or not head_ref:
        return None
    up_r = subprocess.run(
        [git_bin, "-C", str(repo_root), "for-each-ref", "--format=%(upstream)", head_ref],
        capture_output=True,
        text=True,
        check=False,
        timeout=GIT_TIMEOUT_SECONDS,
    )
    if up_r.returncode != 0:
        return None
    upstream = (up_r.stdout or "").strip()
    return upstream or None


def check_git_upstream(repo_root: Path, *, fetch: bool = True) -> tuple[str, int]:
    """Return (HEAD sha, commits behind upstream)."""
    git_bin = find_git()
    head_r = subprocess.run(
        [git_bin, "-C", str(repo_root), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
        timeout=GIT_TIMEOUT_SECONDS,
    )
    head_sha = head_r.stdout.strip()
    if fetch:
        fetch_r = subprocess.run(
            [git_bin, "-C", str(repo_root), "fetch", "--quiet"],
            capture_output=True,
            text=True,
            check=False,
            timeout=GIT_TIMEOUT_SECONDS,
        )
        if fetch_r.returncode != 0:
            detail = (fetch_r.stderr or fetch_r.stdout or "").strip() or f"exit {fetch_r.returncode}"
            raise RuntimeError(
                f"git fetch failed ({detail}); fix upstream connectivity or pass --skip-git-fetch."
            )
    upstream_ref = _resolve_upstream_ref(git_bin, repo_root)
    if not upstream_ref:
        if fetch:
            raise RuntimeError(
                "Could not compare HEAD against upstream (no upstream tracking branch configured); "
                "configure an upstream tracking branch or pass --skip-git-fetch."
            )
        return head_sha, 0
    rev_r = subprocess.run(
        [git_bin, "-C", str(repo_root), "rev-list", "--count", f"HEAD..{upstream_ref}"],
        capture_output=True,
        text=True,
        check=False,
        timeout=GIT_TIMEOUT_SECONDS,
    )
    if rev_r.returncode != 0:
        if fetch:
            detail = (rev_r.stderr or rev_r.stdout or "").strip() or f"exit {rev_r.returncode}"
            raise RuntimeError(
                f"Could not compare HEAD against upstream {upstream_ref} ({detail}); "
                "configure an upstream tracking branch or pass --skip-git-fetch."
            )
        return head_sha, 0
    behind = int((rev_r.stdout or "0").strip() or "0")
    return head_sha, behind


def fetch_server_manifest(phub_bin: str) -> dict[str, Any] | None:
    r = subprocess.run(
        [phub_bin, "release", "info", PROJECT_SLUG, "--json"],
        capture_output=True,
        text=True,
        check=False,
        timeout=PHUB_INFO_TIMEOUT_SECONDS,
    )
    if r.returncode != 0:
        err_text = (r.stderr or "").strip()
        if HTTP_404_RE.search(err_text):
            return None
        raise RuntimeError(f"phub release info failed: {(err_text or r.stdout).strip()}")
    return json.loads(r.stdout)


def read_product_metadata(product_json: Path) -> tuple[str | None, str | None]:
    """Return (commit, version) from a VS Code / VSCodium product.json."""
    data = json.loads(product_json.read_text(encoding="utf-8"))
    commit = str(data.get("commit") or "").strip() or None
    version = str(data.get("version") or "").strip() or None
    return commit, version


def read_server_tarball_product(tar_path: Path) -> dict[str, Any]:
    """Read top-level product.json from a VSCodium REH server .tar.gz without extracting."""
    with tarfile.open(tar_path, "r:gz") as tf:
        matches = []
        for member in tf.getmembers():
            parts = Path(member.name).parts
            # Support both `./product.json` / `product.json` and `<topdir>/product.json`
            clean_parts = [p for p in parts if p not in (".", "")]
            if len(clean_parts) in (1, 2) and clean_parts[-1] == "product.json":
                matches.append(member)
        if len(matches) != 1:
            raise ValueError(
                f"Expected exactly one top-level product.json in {tar_path.name}, found {len(matches)}"
            )
        if not matches[0].isfile():
            raise ValueError(f"{matches[0].name} in {tar_path.name} is not a regular file")
        extracted = tf.extractfile(matches[0])
        if extracted is None:
            raise ValueError(f"Could not read {matches[0].name} from {tar_path.name}")
        return json.loads(extracted.read().decode("utf-8"))


def resolve_commit_and_version(
    repo_root: Path,
    *,
    explicit_commit: str | None = None,
    explicit_version: str | None = None,
    product_json: Path | None = None,
) -> tuple[str, str]:
    """Resolve (vscode_commit_sha, normalized_X_Y_Z_version)."""
    commit = explicit_commit.strip() if explicit_commit else None
    raw_version = explicit_version.strip() if explicit_version else None

    if product_json is not None:
        p_commit, p_version = read_product_metadata(product_json)
        commit = commit or p_commit
        raw_version = raw_version or p_version
    else:
        for rel in DEFAULT_PRODUCT_JSON_CANDIDATES:
            candidate = repo_root / rel
            if candidate.is_file():
                p_commit, p_version = read_product_metadata(candidate)
                commit = commit or p_commit
                raw_version = raw_version or p_version
                if commit and raw_version:
                    break

    if not commit or not raw_version:
        dist_pkg = repo_root / "dev/custom-server-support/package.json"
        if dist_pkg.is_file():
            data = json.loads(dist_pkg.read_text(encoding="utf-8"))
            dist = data.get("serverDistribution") or {}
            commit = commit or (str(dist.get("commit") or "").strip() or None)
            raw_version = raw_version or (str(data.get("version") or "").strip() or None)

    if not raw_version:
        vscode_pkg = repo_root / "vscode/package.json"
        if vscode_pkg.is_file():
            data = json.loads(vscode_pkg.read_text(encoding="utf-8"))
            raw_version = str(data.get("version") or "").strip() or None

    if not commit:
        upstream_insider = repo_root / "upstream/insider.json"
        if upstream_insider.is_file():
            data = json.loads(upstream_insider.read_text(encoding="utf-8"))
            commit = str(data.get("commit") or "").strip() or None

    if not commit:
        raise ValueError(
            "Could not determine embedded VS Code commit SHA from product.json; "
            "pass --product-json or --commit explicitly."
        )
    if not HEX_COMMIT_RE.fullmatch(commit):
        raise ValueError(f"Invalid commit SHA {commit!r} (expected 7-40 hex chars)")
    if not raw_version:
        raise ValueError(
            "Could not determine VSCodium version; pass --version or --product-json explicitly."
        )
    return commit, normalize_version(raw_version)


def discover_assets(assets_dir: Path) -> dict[str, Path]:
    """Auto-discover VSCodium Insiders client/server artifacts from `assets/`."""
    if not assets_dir.is_dir():
        return {}

    buckets: dict[str, list[Path]] = {k: [] for k in ARTIFACT_SUFFIXES}
    for entry in sorted(assets_dir.iterdir()):
        if not entry.is_file():
            continue
        name = entry.name
        lower = name.lower()
        if lower.endswith(".exe") and ("setup-x64-" in lower or "-win32-x64-setup.exe" in lower):
            buckets["win32_x64_setup"].append(entry)
        elif lower.endswith(".zip") and "-win32-x64" in lower:
            buckets["win32_x64"].append(entry)
        elif lower.endswith(".tar.gz") and "-reh-linux-x64-" in lower:
            buckets["server_linux_x64"].append(entry)
        elif lower.endswith("-server-linux-x64.tar.gz"):
            buckets["server_linux_x64"].append(entry)
        elif (
            lower.endswith(".tar.gz")
            and "-linux-x64" in lower
            and "-reh-" not in lower
            and "-cli-" not in lower
        ):
            buckets["linux_x64"].append(entry)

    resolved: dict[str, Path] = {}
    for key, matches in buckets.items():
        if not matches:
            continue
        if len(matches) > 1:
            names = ", ".join(p.name for p in matches)
            raise ValueError(
                f"Ambiguous auto-discovered files for {key}: {names}. "
                f"Pass the explicit flag for {key} instead."
            )
        resolved[key] = matches[0]
    return resolved


def validate_artifact_size(path: Path, *, max_bytes: int = MAX_BYTES) -> int:
    if not path.is_file():
        raise FileNotFoundError(f"Artifact not found: {path}")
    size = path.stat().st_size
    if size <= 0:
        raise ValueError(f"Artifact is empty: {path}")
    if size > max_bytes:
        limit_mib = max_bytes // (1024 * 1024)
        actual_mib = size / (1024 * 1024)
        raise ValueError(
            f"Artifact {path.name} is {actual_mib:.1f} MiB, exceeding Project Hub's {limit_mib} MiB limit"
        )
    return size


def check_server_version_guard(
    manifest: dict[str, Any] | None,
    version: str,
    staged: list[StagedArtifact],
    *,
    verify_only: bool = False,
    expected_commit: str | None = None,
) -> list[str]:
    """Return list of guard violation errors (empty list means safe to publish/verified)."""
    if not manifest:
        if verify_only:
            return [f"Verify-only failed: no published manifest found on Project Hub for {PROJECT_SLUG}."]
        return []

    errors: list[str] = []
    loc_v = parse_version(version)

    overall_raw = str(manifest.get("version") or "").strip()
    if overall_raw:
        srv_overall_v = parse_version(overall_raw)
        if srv_overall_v > loc_v:
            errors.append(
                f"Server latest version {overall_raw} is newer than local version {version}."
            )
        elif srv_overall_v == loc_v and expected_commit:
            srv_commit = str(manifest.get("git_commit") or "").strip()
            if srv_commit and srv_commit.lower() != expected_commit.strip().lower():
                errors.append(
                    f"Server manifest v{version} git_commit {srv_commit} does not match "
                    f"local commit {expected_commit}."
                )

    files = manifest.get("files") or {}
    for art in staged:
        entry = files.get(art.artifact_key)
        if not entry:
            if verify_only:
                errors.append(
                    f"Verify-only failed: artifact '{art.artifact_key}' is not published on Project Hub."
                )
            continue
        srv_key_raw = str(entry.get("version") or "").strip()
        if not srv_key_raw:
            if verify_only:
                errors.append(
                    f"Verify-only failed: server artifact '{art.artifact_key}' has no version metadata."
                )
            continue
        srv_key_v = parse_version(srv_key_raw)
        if srv_key_v > loc_v:
            errors.append(
                f"Server artifact '{art.artifact_key}' is already at {srv_key_raw} (> {version})."
            )
        elif srv_key_v < loc_v and verify_only:
            errors.append(
                f"Verify-only failed: server artifact '{art.artifact_key}' is at {srv_key_raw}, expected {version}."
            )
        elif srv_key_v == loc_v:
            if not verify_only:
                nxt = suggest_next_patch(version)
                errors.append(
                    f"Artifact '{art.artifact_key}' for version {version} is already published "
                    f"on Project Hub (409 guard). Bump version (e.g. to {nxt}) or pass --verify-only."
                )
            else:
                srv_sha = str(entry.get("sha256") or "").strip().lower()
                if not srv_sha or not SHA256_RE.fullmatch(srv_sha):
                    errors.append(
                        f"Verify-only failed: server artifact '{art.artifact_key}' v{version} "
                        f"is missing a valid SHA-256 digest ({srv_sha!r})."
                    )
                elif srv_sha != art.sha256.lower():
                    errors.append(
                        f"Verify-only SHA-256 mismatch for '{art.artifact_key}' v{version}: "
                        f"server={srv_sha} local={art.sha256}"
                    )
    return errors


def stage_artifacts(
    selected: dict[str, Path],
    version: str,
    stage_dir: Path,
    *,
    expected_commit: str,
    max_bytes: int = MAX_BYTES,
    verify_server_commit: bool = True,
) -> list[StagedArtifact]:
    parse_version(version)
    if not selected:
        raise ValueError("No VSCodium artifacts selected or discovered to publish.")

    stage_dir.mkdir(parents=True, exist_ok=True)
    staged: list[StagedArtifact] = []
    for key in ARTIFACT_SUFFIXES:
        src = selected.get(key)
        if src is None:
            continue
        src = src.resolve()
        size = validate_artifact_size(src, max_bytes=max_bytes)

        if key == "server_linux_x64" and verify_server_commit:
            srv_product = read_server_tarball_product(src)
            srv_commit = str(srv_product.get("commit") or "").strip()
            if not srv_commit or not HEX_FULL_COMMIT_RE.fullmatch(srv_commit):
                raise ValueError(
                    f"Server archive {src.name} product.json has invalid or missing 40-char 'commit': {srv_commit!r}"
                )
            if not HEX_FULL_COMMIT_RE.fullmatch(expected_commit.strip()):
                raise ValueError(
                    f"Expected client commit must be a full 40-char SHA for server parity checks: {expected_commit!r}"
                )
            if srv_commit.lower() != expected_commit.strip().lower():
                raise ValueError(
                    f"Server archive {src.name} commit {srv_commit} does not match "
                    f"expected client commit {expected_commit}"
                )

        target_name = f"{PROJECT_SLUG}-{version}{ARTIFACT_SUFFIXES[key]}"
        dst = stage_dir / target_name
        if dst.exists() or dst.is_symlink():
            dst.unlink()
        try:
            os.link(src, dst)
        except OSError:
            shutil.copy2(src, dst)
        digest = sha256_file(dst)
        staged.append(
            StagedArtifact(
                artifact_key=key,
                source_path=src,
                staged_path=dst,
                size=size,
                sha256=digest,
            )
        )
    return staged


def build_publish_command(
    phub_bin: str,
    staged: list[StagedArtifact],
    *,
    commit: str,
    notes_url: str | None = None,
) -> list[str]:
    cmd = [
        phub_bin,
        "release",
        "publish",
        PROJECT_SLUG,
        *(str(a.staged_path) for a in staged),
        "--git-commit",
        commit,
    ]
    if notes_url:
        cmd.extend(["--notes-url", notes_url])
    return cmd


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Stage and publish VSCodium Insiders client/server artifacts to Project Hub."
    )
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--assets-dir", type=Path, default=None, help="Directory to auto-discover build assets")
    parser.add_argument("--version", default=None, help="Release version (normalized to X.Y.Z)")
    parser.add_argument("--commit", default=None, help="Embedded VS Code commit SHA (defaults to product.json)")
    parser.add_argument("--product-json", type=Path, default=None, help="Path to client product.json")
    parser.add_argument("--win32-setup", type=Path, default=None, help="Windows x64 setup .exe path")
    parser.add_argument("--win32-zip", type=Path, default=None, help="Windows x64 portable .zip path")
    parser.add_argument(
        "--package-win32-zip",
        action="store_true",
        help="Package --win32-build-dir (default VSCode-win32-x64) into assets/vscodium-<X.Y.Z>-win32-x64.zip",
    )
    parser.add_argument(
        "--win32-build-dir",
        type=Path,
        default=None,
        help="Source directory for --package-win32-zip (defaults to <repo-root>/VSCode-win32-x64)",
    )
    parser.add_argument(
        "--auto-bump-patch",
        action="store_true",
        help="Query Project Hub manifest and bump patch Z when base version is already published on same X.Y",
    )
    parser.add_argument("--linux-tar", type=Path, default=None, help="Linux x64 desktop .tar.gz path")
    parser.add_argument("--server-linux-tar", type=Path, default=None, help="Linux x64 REH server .tar.gz path")
    parser.add_argument("--vsix", type=Path, default=None, help="Companion offline-server .vsix path")
    parser.add_argument("--dry-run", action="store_true", help="Stage and validate locally without uploading")
    parser.add_argument(
        "--skip-git-fetch",
        action="store_true",
        help="Skip git fetch / upstream check (for offline dry-runs)",
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Allow matching server version if SHA-256 matches (idempotent verification)",
    )
    parser.add_argument(
        "--server-manifest",
        type=Path,
        default=None,
        help="Read Project Hub manifest from a local JSON file instead of querying `phub release info`",
    )
    parser.add_argument(
        "--check-server",
        action="store_true",
        help="Also query `phub release info` during --dry-run",
    )
    parser.add_argument(
        "--no-verify-server-commit",
        action="store_true",
        help="Skip inspecting server tarball product.json commit parity",
    )
    parser.add_argument("--out-dir", type=Path, default=None, help="Keep staged artifacts in this directory")
    parser.add_argument("--notes-url", default=None, help="Optional https:// release notes URL")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON summary")
    args = parser.parse_args(argv)

    repo_root = args.repo_root.resolve()
    assets_dir = (args.assets_dir or (repo_root / "assets")).resolve()
    win32_build_dir = (args.win32_build_dir or (repo_root / DEFAULT_WIN32_BUILD_DIR)).resolve()

    if args.auto_bump_patch and args.version:
        print("ERROR: cannot combine --auto-bump-patch with --version.", file=sys.stderr)
        return 2
    if args.auto_bump_patch and args.verify_only:
        print("ERROR: cannot combine --auto-bump-patch with --verify-only.", file=sys.stderr)
        return 2
    if args.package_win32_zip and args.win32_zip:
        print("ERROR: cannot combine --package-win32-zip with --win32-zip.", file=sys.stderr)
        return 2

    effective_product_json = args.product_json.resolve() if args.product_json else None
    if effective_product_json is None and args.package_win32_zip:
        build_product = win32_build_dir / "resources/app/product.json"
        if build_product.is_file():
            effective_product_json = build_product

    try:
        commit, version = resolve_commit_and_version(
            repo_root,
            explicit_commit=args.commit,
            explicit_version=args.version,
            product_json=effective_product_json,
        )
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    explicit_map: dict[str, Path | None] = {
        "win32_x64_setup": args.win32_setup,
        "win32_x64": args.win32_zip,
        "linux_x64": args.linux_tar,
        "server_linux_x64": args.server_linux_tar,
        "vsix": args.vsix,
    }
    selected: dict[str, Path] = {k: v for k, v in explicit_map.items() if v is not None}
    if not selected and not args.package_win32_zip:
        try:
            selected = discover_assets(assets_dir)
        except ValueError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2

    if not selected and not args.package_win32_zip:
        print(
            f"ERROR: no VSCodium artifacts found in {assets_dir}; "
            "pass --package-win32-zip / --win32-setup / --win32-zip / --linux-tar / --server-linux-tar.",
            file=sys.stderr,
        )
        return 2

    selected_keys = set(selected.keys())
    if args.package_win32_zip:
        selected_keys.add("win32_x64")

    phub_bin = find_phub()
    manifest: dict[str, Any] | None = None
    if args.server_manifest is not None:
        manifest = json.loads(args.server_manifest.read_text(encoding="utf-8"))
    elif not args.dry_run or args.check_server or args.verify_only or args.auto_bump_patch:
        try:
            manifest = fetch_server_manifest(phub_bin)
        except RuntimeError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

    if args.auto_bump_patch:
        try:
            version = auto_bump_patch(version, manifest, selected_keys)
        except ValueError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

    try:
        repo_head, behind = check_git_upstream(repo_root, fetch=not args.skip_git_fetch)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, RuntimeError) as exc:
        print(f"ERROR: git check failed: {exc}", file=sys.stderr)
        return 1

    if behind > 0 and not args.dry_run:
        print(
            f"ERROR: local branch is behind upstream by {behind} commit(s); pull/rebase first.",
            file=sys.stderr,
        )
        return 1

    if args.package_win32_zip:
        out_zip = assets_dir / f"{PROJECT_SLUG}-{version}{ARTIFACT_SUFFIXES['win32_x64']}"
        try:
            packaged = package_win32_zip(win32_build_dir, out_zip, version=version, commit=commit)
        except (OSError, ValueError, zipfile.BadZipFile) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        selected["win32_x64"] = packaged

    tmp_ctx = None
    if args.out_dir:
        stage_dir = args.out_dir.resolve()
    else:
        tmp_ctx = tempfile.TemporaryDirectory(prefix="vscodium-hub-release-")
        stage_dir = Path(tmp_ctx.name)

    try:
        try:
            staged = stage_artifacts(
                selected,
                version,
                stage_dir,
                expected_commit=commit,
                verify_server_commit=not args.no_verify_server_commit,
            )
        except (OSError, ValueError, tarfile.TarError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

        guard_errors = check_server_version_guard(
            manifest, version, staged, verify_only=args.verify_only, expected_commit=commit
        )
        if guard_errors:
            for err in guard_errors:
                print(f"ERROR: {err}", file=sys.stderr)
            return 1

        cmd = build_publish_command(phub_bin, staged, commit=commit, notes_url=args.notes_url)
        summary = {
            "project": PROJECT_SLUG,
            "version": version,
            "vscode_commit": commit,
            "repo_head": repo_head,
            "behind_upstream": behind,
            "dry_run": args.dry_run,
            "verify_only": args.verify_only,
            "artifacts": [
                {
                    "artifact_key": a.artifact_key,
                    "name": a.staged_path.name,
                    "source": str(a.source_path),
                    "staged": str(a.staged_path),
                    "size": a.size,
                    "sha256": a.sha256,
                }
                for a in staged
            ],
            "command": cmd,
        }

        if args.as_json:
            print(json.dumps(summary, indent=2))
        else:
            print(
                f"Staged {PROJECT_SLUG} v{version} "
                f"(vscode commit {commit[:12]}, repo HEAD {repo_head[:12]}):"
            )
            for a in staged:
                mib = a.size / (1024 * 1024)
                print(f"  {a.staged_path.name:48} {mib:6.1f} MiB  sha256:{a.sha256}")

        if args.verify_only:
            if not args.as_json:
                print("Verify-only complete; server manifest matches local artifacts (nothing uploaded).")
            return 0

        if args.dry_run:
            if not args.as_json:
                print("Dry run complete; nothing uploaded.")
            return 0

        r = subprocess.run(cmd, check=False, timeout=PHUB_PUBLISH_TIMEOUT_SECONDS)
        return r.returncode
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
