#!/usr/bin/env python3
"""Regression tests verifying custom VSCodium patches layer cleanly over upstream patches."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PATCHES_DIR = REPO_ROOT / "patches"
VSCODE_DIR = REPO_ROOT / "vscode"

TEMPLATE_VARS = {
    "!!APP_NAME!!": "VSCodium",
    "!!APP_NAME_LC!!": "vscodium",
    "!!ASSETS_REPOSITORY!!": "VSCodium/vscodium",
    "!!BINARY_NAME!!": "codium",
    "!!GH_REPO_PATH!!": "VSCodium/vscodium",
    "!!GLOBAL_DIRNAME!!": "vscodium-insiders",
    "!!ORG_NAME!!": "VSCodium",
    "!!RELEASE_VERSION!!": "1.143.1",
    "!!TUNNEL_APP_NAME!!": "codium-tunnel",
}

CUSTOM_PATCHES = [
    PATCHES_DIR / "90-project-multiplexer.patch",
    PATCHES_DIR / "91-vscodium-internal-links.patch",
    PATCHES_DIR / "93-working-area-terminals.patch",
    PATCHES_DIR / "94-working-area-ctrl-tab.patch",
    PATCHES_DIR / "95-working-area-startup-history.patch",
    PATCHES_DIR / "96-working-area-starter-chrome.patch",
    PATCHES_DIR / "97-working-area-clicks-history.patch",
    PATCHES_DIR / "98-working-area-machine-tint.patch",
    PATCHES_DIR / "99-working-area-compact-sashes.patch",
    PATCHES_DIR / "windows" / "92-build-nls-bounded-reads.patch",
    PATCHES_DIR / "100-session-aware-window-project-recovery.patch",
]


def _find_git() -> str:
    if os.name == "nt":
        native = Path(r"C:\Program Files\Git\cmd\git.exe")
        if native.is_file():
            return str(native)
    found = shutil.which("git")
    if not found:
        raise RuntimeError("git executable not found on PATH")
    return found


def _run_git(cwd: Path, *args: str, input_bytes: bytes | None = None, check: bool = True) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [_find_git(), "-C", str(cwd), *args],
        input=input_bytes,
        capture_output=True,
        check=check,
    )


def _strip_diff_prefix(raw_path: str) -> str:
    cleaned = raw_path.strip().split("\t")[0]
    if cleaned == "/dev/null":
        return ""
    if len(cleaned) > 2 and cleaned[1] == "/" and cleaned[0] in "abciow":
        return cleaned[2:]
    return cleaned


def _touched_files(patch_text: str) -> list[str]:
    paths: list[str] = []
    seen: set[str] = set()
    for line in patch_text.splitlines():
        if line.startswith(("--- ", "+++ ")):
            candidate = _strip_diff_prefix(line[4:])
            if candidate and candidate not in seen:
                seen.add(candidate)
                paths.append(candidate)
        elif line.startswith("diff --git "):
            m = re.match(r"diff --git (\S+) (\S+)$", line)
            if m:
                for grp in (m.group(1), m.group(2)):
                    candidate = _strip_diff_prefix(grp)
                    if candidate and candidate not in seen:
                        seen.add(candidate)
                        paths.append(candidate)
    return paths


def _diff_git_targets(patch_text: str) -> list[str]:
    targets: list[str] = []
    for line in patch_text.splitlines():
        if line.startswith("diff --git a/"):
            m = re.match(r"diff --git a/(.*) b/(.*)$", line)
            if m:
                targets.append(m.group(2).strip())
    return targets


def _apply_patch_sequence(
    patch_files: list[Path],
    *,
    quality: str = "insider",
    extra_extract_paths: set[str] | None = None,
) -> Path:
    """Materialize needed HEAD files from vscode/ into a temp repo and apply patches in order."""
    all_paths: set[str] = set(extra_extract_paths or ())
    for pf in patch_files:
        all_paths.update(_touched_files(pf.read_text(encoding="utf-8", errors="replace")))

    head_files = set(
        _run_git(VSCODE_DIR, "ls-tree", "-r", "--name-only", "HEAD")
        .stdout.decode("utf-8", errors="replace")
        .splitlines()
    )
    extract_paths = sorted(all_paths & head_files)

    stage = Path(tempfile.mkdtemp(prefix="vscodium-patch-test-"))
    try:
        batch_input = "".join(f"HEAD:{p}\n" for p in extract_paths).encode("utf-8")
        res = _run_git(VSCODE_DIR, "cat-file", "--batch", input_bytes=batch_input)
        buf = res.stdout
        pos = 0
        for rel in extract_paths:
            nl = buf.index(b"\n", pos)
            header = buf[pos:nl].decode("utf-8", errors="replace").strip()
            pos = nl + 1
            if header.endswith("missing"):
                continue
            size = int(header.split()[2])
            data = buf[pos : pos + size]
            pos += size + 1
            dest = stage / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)

        _run_git(stage, "init", "-q")
        _run_git(stage, "config", "core.autocrlf", "false")

        overlay_dir = REPO_ROOT / "src" / quality
        if overlay_dir.is_dir():
            for src_file in overlay_dir.rglob("*"):
                if src_file.is_file():
                    dest = stage / src_file.relative_to(overlay_dir)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src_file, dest)
        shutil.copy2(REPO_ROOT / "LICENSE", stage / "LICENSE.txt")

        vars_map = dict(TEMPLATE_VARS)
        if quality == "stable":
            vars_map["!!GLOBAL_DIRNAME!!"] = "vscodium"

        tmp_patch = stage / ".tmp-apply.patch"
        for pf in patch_files:
            txt = pf.read_text(encoding="utf-8", errors="replace")
            for k, v in vars_map.items():
                txt = txt.replace(k, v)
            tmp_patch.write_bytes(txt.encode("utf-8"))
            r = _run_git(stage, "apply", "--ignore-whitespace", str(tmp_patch), check=False)
            if r.returncode != 0:
                err = r.stderr.decode("utf-8", errors="replace")
                raise AssertionError(
                    f"Patch {pf.relative_to(REPO_ROOT)} failed to apply in {quality} sequence:\n{err}"
                )
        tmp_patch.unlink(missing_ok=True)
        return stage
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise


class PatchHygieneTests(unittest.TestCase):
    def test_custom_patches_exist_use_lf_and_have_unique_file_entries(self) -> None:
        for patch_path in CUSTOM_PATCHES:
            self.assertTrue(patch_path.is_file(), f"Missing patch: {patch_path}")
            raw = patch_path.read_bytes()
            self.assertNotIn(b"\r\n", raw, f"Patch contains CRLF line endings: {patch_path}")
            targets = _diff_git_targets(raw.decode("utf-8"))
            self.assertEqual(
                len(targets),
                len(set(targets)),
                f"Duplicate diff --git entries in {patch_path}",
            )

    def test_custom_patches_include_previously_uncaptured_files_and_do_not_overlap(self) -> None:
        p90_files = set(_touched_files((PATCHES_DIR / "90-project-multiplexer.patch").read_text(encoding="utf-8")))
        p91_files = set(_touched_files((PATCHES_DIR / "91-vscodium-internal-links.patch").read_text(encoding="utf-8")))
        p92_files = set(
            _touched_files((PATCHES_DIR / "windows" / "92-build-nls-bounded-reads.patch").read_text(encoding="utf-8"))
        )

        for required in (
            "src/vs/platform/test/electron-main/workbenchTestServices.ts",
            "src/vs/workbench/browser/parts/editor/auxiliaryEditorPart.ts",
            "src/vs/workbench/services/editor/common/editorGroupsService.ts",
        ):
            self.assertIn(required, p90_files)

        self.assertEqual(p92_files, {"build/next/nls-plugin.ts"})
        self.assertEqual(p90_files & p91_files, set())
        self.assertEqual(p90_files & p92_files, set())
        self.assertEqual(p91_files & p92_files, set())


class PatchLayeringApplyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not (VSCODE_DIR / ".git").exists():
            raise unittest.SkipTest("vscode/.git checkout not present")
        upstream = json.loads((REPO_ROOT / "upstream" / "insider.json").read_text(encoding="utf-8"))
        head_sha = _run_git(VSCODE_DIR, "rev-parse", "HEAD").stdout.decode("utf-8").strip()
        if head_sha != upstream["commit"]:
            raise unittest.SkipTest(
                f"vscode HEAD ({head_sha}) does not match upstream/insider.json ({upstream['commit']})"
            )

    def test_windows_insider_patch_sequence_applies_cleanly_and_matches_custom_vscode_files(self) -> None:
        patch_files = (
            sorted(PATCHES_DIR.glob("*.patch"), key=lambda path: int(path.name.split("-", 1)[0]) if path.name.split("-", 1)[0].isdigit() else 0)
            + sorted((PATCHES_DIR / "insider").glob("*.patch"))
            + sorted((PATCHES_DIR / "windows").glob("*.patch"))
            + sorted((PATCHES_DIR / "user").glob("*.patch"))
        )
        stage = _apply_patch_sequence(patch_files, quality="insider")
        try:
            custom_files: set[str] = set()
            for cp in CUSTOM_PATCHES:
                custom_files.update(_touched_files(cp.read_text(encoding="utf-8")))

            mismatches: list[str] = []
            for rel in sorted(custom_files):
                clean_text = (stage / rel).read_text(encoding="utf-8").replace("\r\n", "\n")
                vscode_text = (VSCODE_DIR / rel).read_text(encoding="utf-8").replace("\r\n", "\n")
                if clean_text != vscode_text:
                    mismatches.append(rel)
            self.assertEqual(mismatches, [], f"Custom files drifted between patches/ and vscode/: {mismatches}")
        finally:
            shutil.rmtree(stage, ignore_errors=True)

    def test_linux_insider_patch_sequence_applies_cleanly(self) -> None:
        patch_files = (
            sorted(PATCHES_DIR.glob("*.patch"), key=lambda path: int(path.name.split("-", 1)[0]) if path.name.split("-", 1)[0].isdigit() else 0)
            + sorted((PATCHES_DIR / "insider").glob("*.patch"))
            + sorted((PATCHES_DIR / "linux").glob("*.patch"))
            + sorted((PATCHES_DIR / "user").glob("*.patch"))
        )
        stage = _apply_patch_sequence(patch_files, quality="insider")
        shutil.rmtree(stage, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
