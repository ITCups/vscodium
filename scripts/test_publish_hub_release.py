#!/usr/bin/env python3
"""Unit tests for scripts/publish_hub_release.py."""

from __future__ import annotations

import io
import json
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import publish_hub_release as pub


def _make_server_tarball(path: Path, commit: str, version: str = "1.143.17954-insider") -> None:
    payload = json.dumps({"commit": commit, "version": version}).encode("utf-8")
    with tarfile.open(path, "w:gz") as tf:
        info = tarfile.TarInfo(name="vscodium-reh-linux-x64/product.json")
        info.size = len(payload)
        tf.addfile(info, io.BytesIO(payload))


def _make_win32_build_dir(root: Path, commit: str, version: str = "1.143.17954-insider") -> Path:
    build = root / "VSCode-win32-x64"
    (build / "resources/app/out/vs/workbench").mkdir(parents=True, exist_ok=True)
    (build / "VSCodium - Insiders.exe").write_bytes(b"MZ-dummy-exe")
    (build / "resources/app/product.json").write_text(
        json.dumps({"commit": commit, "version": version}),
        encoding="utf-8",
    )
    (build / "resources/app/out/mainImpl.js").write_text("// mainImpl\n", encoding="utf-8")
    (build / "resources/app/out/vs/workbench/workbench.desktop.main.js").write_text(
        "// workbench\n", encoding="utf-8"
    )
    return build


class PublishHubReleaseTests(unittest.TestCase):
    def test_normalize_version(self) -> None:
        self.assertEqual(pub.normalize_version("1.143.17954"), "1.143.17954")
        self.assertEqual(pub.normalize_version("1.143.17954-insider"), "1.143.17954")
        self.assertEqual(pub.normalize_version("1.96.2.25010"), "1.96.225010")
        self.assertEqual(pub.normalize_version("1.96.2.25010-insider"), "1.96.225010")
        self.assertEqual(pub.normalize_version("1.96.0.25010"), "1.96.25010")
        with self.assertRaises(ValueError):
            pub.normalize_version("1.96.2.100000")
        with self.assertRaises(ValueError):
            pub.normalize_version("not-a-version")

    def test_discover_assets(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            assets = Path(td)
            (assets / "VSCodiumUserSetup-x64-1.143.17954.exe").write_bytes(b"exe")
            (assets / "VSCodium-win32-x64-1.143.17954.zip").write_bytes(b"zip")
            (assets / "VSCodium-linux-x64-1.143.17954.tar.gz").write_bytes(b"tar")
            (assets / "vscodium-reh-linux-x64-1.143.17954-insider-custom-e6468682.tar.gz").write_bytes(b"reh")
            (assets / "vscodium-cli-linux-x64-1.143.17954.tar.gz").write_bytes(b"cli")
            (assets / "vscodium-1.143.17954.vsix").write_bytes(b"vsix")

            found = pub.discover_assets(assets)
            self.assertEqual(set(found.keys()), {"win32_x64_setup", "win32_x64", "linux_x64", "server_linux_x64"})
            self.assertTrue(found["win32_x64_setup"].name.endswith(".exe"))
            self.assertTrue(found["win32_x64"].name.endswith(".zip"))
            self.assertTrue(found["linux_x64"].name.endswith("VSCodium-linux-x64-1.143.17954.tar.gz"))
            self.assertTrue(found["server_linux_x64"].name.startswith("vscodium-reh-linux-x64-"))

    def test_size_cap_enforced(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "big.zip"
            f.write_bytes(b"x" * 2048)
            self.assertEqual(pub.validate_artifact_size(f, max_bytes=4096), 2048)
            with self.assertRaisesRegex(ValueError, "exceeding Project Hub"):
                pub.validate_artifact_size(f, max_bytes=1024)

    def test_stage_verifies_server_tarball_commit(self) -> None:
        commit = "e646868227c3e3a9e3f24277c8c7220be42c0be7"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            srv = root / "vscodium-reh-linux-x64-1.143.17954-insider.tar.gz"
            _make_server_tarball(srv, commit)

            staged = pub.stage_artifacts(
                {"server_linux_x64": srv},
                "1.143.17954",
                root / "stage",
                expected_commit=commit.upper(),
            )
            self.assertEqual(len(staged), 1)
            self.assertEqual(staged[0].staged_path.name, "vscodium-1.143.17954-server-linux-x64.tar.gz")

            with self.assertRaisesRegex(ValueError, "does not match expected client commit"):
                pub.stage_artifacts(
                    {"server_linux_x64": srv},
                    "1.143.17954",
                    root / "stage2",
                    expected_commit="deadbeef00000000000000000000000000000000",
                )

    def test_version_guard_rules(self) -> None:
        art_srv = pub.StagedArtifact(
            artifact_key="server_linux_x64",
            source_path=Path("srv.tar.gz"),
            staged_path=Path("vscodium-1.143.17954-server-linux-x64.tar.gz"),
            size=100,
            sha256="a" * 64,
        )
        # Multi-machine cadence: Windows client already at 1.143.17954, Linux server not yet published -> OK
        manifest_other_key = {
            "version": "1.143.17954",
            "files": {
                "win32_x64_setup": {"version": "1.143.17954", "sha256": "b" * 64},
            },
        }
        self.assertEqual(pub.check_server_version_guard(manifest_other_key, "1.143.17954", [art_srv]), [])

        # Same artifact key already published at 1.143.17954 -> 409 guard error
        manifest_same_key = {
            "version": "1.143.17954",
            "files": {
                "server_linux_x64": {"version": "1.143.17954", "sha256": "a" * 64},
            },
        }
        errs = pub.check_server_version_guard(manifest_same_key, "1.143.17954", [art_srv])
        self.assertEqual(len(errs), 1)
        self.assertIn("409 guard", errs[0])

        # --verify-only passes when SHA-256 matches, fails when SHA-256 differs
        self.assertEqual(
            pub.check_server_version_guard(manifest_same_key, "1.143.17954", [art_srv], verify_only=True),
            [],
        )
        manifest_diff_sha = {
            "version": "1.143.17954",
            "files": {
                "server_linux_x64": {"version": "1.143.17954", "sha256": "c" * 64},
            },
        }
        errs_sha = pub.check_server_version_guard(
            manifest_diff_sha, "1.143.17954", [art_srv], verify_only=True
        )
        self.assertEqual(len(errs_sha), 1)
        self.assertIn("SHA-256 mismatch", errs_sha[0])

        # Server ahead overall -> error
        manifest_ahead = {
            "version": "1.143.17955",
            "files": {
                "win32_x64_setup": {"version": "1.143.17955", "sha256": "b" * 64},
            },
        }
        errs_ahead = pub.check_server_version_guard(manifest_ahead, "1.143.17954", [art_srv])
        self.assertEqual(len(errs_ahead), 1)
        self.assertIn("newer than local version", errs_ahead[0])

    def test_cli_dry_run_and_conflict_guard(self) -> None:
        commit = "e646868227c3e3a9e3f24277c8c7220be42c0be7"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            prod = root / "product.json"
            prod.write_text(json.dumps({"commit": commit, "version": "1.143.17954-insider"}), encoding="utf-8")
            srv = root / "vscodium-reh-linux-x64-1.143.17954-insider.tar.gz"
            _make_server_tarball(srv, commit)
            manifest = root / "manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "version": "1.143.17954",
                        "files": {
                            "server_linux_x64": {"version": "1.143.17954", "sha256": "0" * 64}
                        },
                    }
                ),
                encoding="utf-8",
            )

            with mock.patch.object(pub, "check_git_upstream", return_value=("1234567890ab", 0)):
                rc_ok = pub.main(
                    [
                        "--repo-root",
                        str(root),
                        "--product-json",
                        str(prod),
                        "--server-linux-tar",
                        str(srv),
                        "--dry-run",
                        "--skip-git-fetch",
                    ]
                )
                self.assertEqual(rc_ok, 0)

                rc_conflict = pub.main(
                    [
                        "--repo-root",
                        str(root),
                        "--product-json",
                        str(prod),
                        "--server-linux-tar",
                        str(srv),
                        "--server-manifest",
                        str(manifest),
                        "--dry-run",
                        "--skip-git-fetch",
                    ]
                )
                self.assertEqual(rc_conflict, 1)

    def test_verify_only_checks_manifest_and_never_uploads(self) -> None:
        commit = "e646868227c3e3a9e3f24277c8c7220be42c0be7"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            prod = root / "product.json"
            prod.write_text(json.dumps({"commit": commit, "version": "1.143.17954-insider"}), encoding="utf-8")
            srv = root / "vscodium-reh-linux-x64-1.143.17954-insider.tar.gz"
            _make_server_tarball(srv, commit)
            sha = pub.sha256_file(srv)

            manifest_match = root / "manifest_match.json"
            manifest_match.write_text(
                json.dumps(
                    {
                        "version": "1.143.17954",
                        "files": {
                            "server_linux_x64": {"version": "1.143.17954", "sha256": sha}
                        },
                    }
                ),
                encoding="utf-8",
            )
            manifest_missing = root / "manifest_missing.json"
            manifest_missing.write_text(
                json.dumps({"version": "1.143.17954", "files": {}}), encoding="utf-8"
            )

            with (
                mock.patch.object(pub, "check_git_upstream", return_value=("1234567890ab", 0)),
                mock.patch.object(pub.subprocess, "run") as run_mock,
            ):
                rc_ok = pub.main(
                    [
                        "--repo-root",
                        str(root),
                        "--product-json",
                        str(prod),
                        "--server-linux-tar",
                        str(srv),
                        "--server-manifest",
                        str(manifest_match),
                        "--verify-only",
                        "--skip-git-fetch",
                    ]
                )
                self.assertEqual(rc_ok, 0)
                run_mock.assert_not_called()

                rc_missing = pub.main(
                    [
                        "--repo-root",
                        str(root),
                        "--product-json",
                        str(prod),
                        "--server-linux-tar",
                        str(srv),
                        "--server-manifest",
                        str(manifest_missing),
                        "--verify-only",
                        "--skip-git-fetch",
                    ]
                )
                self.assertEqual(rc_missing, 1)
                run_mock.assert_not_called()

    def test_stage_rejects_short_prefix_and_missing_product_json(self) -> None:
        commit = "e646868227c3e3a9e3f24277c8c7220be42c0be7"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            srv_short = root / "short.tar.gz"
            _make_server_tarball(srv_short, commit[:8])
            with self.assertRaisesRegex(ValueError, "invalid or missing 40-char"):
                pub.stage_artifacts(
                    {"server_linux_x64": srv_short},
                    "1.143.17954",
                    root / "stage1",
                    expected_commit=commit,
                )

            srv_ok = root / "ok.tar.gz"
            _make_server_tarball(srv_ok, commit)
            with self.assertRaisesRegex(ValueError, "full 40-char SHA"):
                pub.stage_artifacts(
                    {"server_linux_x64": srv_ok},
                    "1.143.17954",
                    root / "stage2",
                    expected_commit=commit[:12],
                )

            srv_empty_tar = root / "no_product.tar.gz"
            with tarfile.open(srv_empty_tar, "w:gz") as tf:
                info = tarfile.TarInfo(name="vscodium-reh-linux-x64/README.txt")
                info.size = 2
                tf.addfile(info, io.BytesIO(b"hi"))
            with self.assertRaisesRegex(ValueError, "Expected exactly one top-level product.json"):
                pub.stage_artifacts(
                    {"server_linux_x64": srv_empty_tar},
                    "1.143.17954",
                    root / "stage3",
                    expected_commit=commit,
                )

    def test_verify_only_fails_closed_on_missing_or_malformed_sha256_and_commit_mismatch(self) -> None:
        commit = "e646868227c3e3a9e3f24277c8c7220be42c0be7"
        art_srv = pub.StagedArtifact(
            artifact_key="server_linux_x64",
            source_path=Path("srv.tar.gz"),
            staged_path=Path("vscodium-1.143.17954-server-linux-x64.tar.gz"),
            size=100,
            sha256="a" * 64,
        )
        # Missing sha256 in server manifest must FAIL under --verify-only
        manifest_no_sha = {
            "version": "1.143.17954",
            "git_commit": commit,
            "files": {"server_linux_x64": {"version": "1.143.17954"}},
        }
        errs = pub.check_server_version_guard(
            manifest_no_sha, "1.143.17954", [art_srv], verify_only=True, expected_commit=commit
        )
        self.assertTrue(any("missing a valid SHA-256" in e for e in errs), errs)

        # Malformed short sha256 must also fail
        manifest_bad_sha = {
            "version": "1.143.17954",
            "files": {"server_linux_x64": {"version": "1.143.17954", "sha256": "abc123"}},
        }
        errs_bad = pub.check_server_version_guard(
            manifest_bad_sha, "1.143.17954", [art_srv], verify_only=True, expected_commit=commit
        )
        self.assertTrue(any("missing a valid SHA-256" in e for e in errs_bad), errs_bad)

        # Missing manifest under verify_only must fail
        errs_none = pub.check_server_version_guard(None, "1.143.17954", [art_srv], verify_only=True)
        self.assertEqual(len(errs_none), 1)
        self.assertIn("no published manifest", errs_none[0])

        # Same-version multi-machine publish with mismatched git_commit must fail
        manifest_wrong_commit = {
            "version": "1.143.17954",
            "git_commit": "0" * 40,
            "files": {"win32_x64_setup": {"version": "1.143.17954", "sha256": "b" * 64}},
        }
        errs_commit = pub.check_server_version_guard(
            manifest_wrong_commit, "1.143.17954", [art_srv], expected_commit=commit
        )
        self.assertTrue(any("git_commit" in e for e in errs_commit), errs_commit)

    def test_git_upstream_and_fetch_manifest_guards(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # git fetch failure raises RuntimeError when fetch=True
            seq_fetch_fail = [
                mock.Mock(returncode=0, stdout="deadbeef1234\n", stderr=""),
                mock.Mock(returncode=128, stdout="", stderr="fatal: could not read from remote"),
            ]
            with mock.patch.object(pub.subprocess, "run", side_effect=seq_fetch_fail):
                with self.assertRaisesRegex(RuntimeError, "git fetch failed"):
                    pub.check_git_upstream(root, fetch=True)

            # Missing upstream tracking ref raises when fetch=True, returns behind=0 when fetch=False
            seq_no_upstream = [
                mock.Mock(returncode=0, stdout="deadbeef1234\n", stderr=""),
                mock.Mock(returncode=0, stdout="", stderr=""),
                mock.Mock(returncode=0, stdout="refs/heads/master\n", stderr=""),
                mock.Mock(returncode=0, stdout="\n", stderr=""),
            ]
            with mock.patch.object(pub.subprocess, "run", side_effect=seq_no_upstream):
                with self.assertRaisesRegex(RuntimeError, "Could not compare HEAD"):
                    pub.check_git_upstream(root, fetch=True)

            seq_skip_fetch = [
                mock.Mock(returncode=0, stdout="deadbeef1234\n", stderr=""),
                mock.Mock(returncode=1, stdout="", stderr=""),
            ]
            with mock.patch.object(pub.subprocess, "run", side_effect=seq_skip_fetch):
                self.assertEqual(pub.check_git_upstream(root, fetch=False), ("deadbeef1234", 0))

            # Upstream comparison avoids `@{u}` braces (immune to MSYS2 argv brace expansion)
            recorded_cmds: list[list[str]] = []
            seq_ok = [
                mock.Mock(returncode=0, stdout="deadbeef1234\n", stderr=""),
                mock.Mock(returncode=0, stdout="", stderr=""),
                mock.Mock(returncode=0, stdout="refs/heads/master\n", stderr=""),
                mock.Mock(returncode=0, stdout="refs/remotes/origin/master\n", stderr=""),
                mock.Mock(returncode=0, stdout="3\n", stderr=""),
            ]

            def _record_run(cmd: list[str], **_kwargs: object) -> mock.Mock:
                recorded_cmds.append(list(cmd))
                return seq_ok[len(recorded_cmds) - 1]

            with mock.patch.object(pub.subprocess, "run", side_effect=_record_run):
                self.assertEqual(pub.check_git_upstream(root, fetch=True), ("deadbeef1234", 3))
            self.assertEqual(recorded_cmds[-1][-1], "HEAD..refs/remotes/origin/master")
            for cmd in recorded_cmds:
                for arg in cmd:
                    self.assertNotIn("{", arg)
                    self.assertNotIn("}", arg)

            # fetch_server_manifest distinguishes HTTP 404 from unrelated stderr containing "404"
            with mock.patch.object(
                pub.subprocess,
                "run",
                return_value=mock.Mock(returncode=1, stdout="", stderr="HTTP 404 Not Found"),
            ):
                self.assertIsNone(pub.fetch_server_manifest("phub"))

            with mock.patch.object(
                pub.subprocess,
                "run",
                return_value=mock.Mock(returncode=1, stdout="", stderr="connection refused on port 14040"),
            ):
                with self.assertRaisesRegex(RuntimeError, "phub release info failed"):
                    pub.fetch_server_manifest("phub")

    def test_discover_ambiguity_size_empty_and_fallbacks(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            assets = root / "assets"
            assets.mkdir()
            (assets / "VSCodium-win32-x64-1.zip").write_bytes(b"a")
            (assets / "VSCodium-win32-x64-2.zip").write_bytes(b"b")
            with self.assertRaisesRegex(ValueError, "Ambiguous auto-discovered files"):
                pub.discover_assets(assets)

            empty_file = root / "empty.zip"
            empty_file.write_bytes(b"")
            with self.assertRaisesRegex(ValueError, "Artifact is empty"):
                pub.validate_artifact_size(empty_file)
            with self.assertRaises(FileNotFoundError):
                pub.validate_artifact_size(root / "missing.zip")

            # Fallback chain: dev/custom-server-support/package.json
            (root / "dev/custom-server-support").mkdir(parents=True)
            commit = "e646868227c3e3a9e3f24277c8c7220be42c0be7"
            (root / "dev/custom-server-support/package.json").write_text(
                json.dumps({"version": "1.143.17954", "serverDistribution": {"commit": commit}}),
                encoding="utf-8",
            )
            self.assertEqual(pub.resolve_commit_and_version(root), (commit, "1.143.17954"))

            with self.assertRaisesRegex(ValueError, "Invalid commit SHA"):
                pub.resolve_commit_and_version(root, explicit_commit="not-hex!", explicit_version="1.0.0")

    def test_cli_behind_upstream_blocks_publish_and_non_dry_run_invokes_phub(self) -> None:
        commit = "e646868227c3e3a9e3f24277c8c7220be42c0be7"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            prod = root / "product.json"
            prod.write_text(json.dumps({"commit": commit, "version": "1.143.17954-insider"}), encoding="utf-8")
            srv = root / "vscodium-reh-linux-x64-1.143.17954-insider.tar.gz"
            _make_server_tarball(srv, commit)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"version": "1.143.17953", "files": {}}), encoding="utf-8")

            # Behind upstream must abort non-dry-run publish
            with mock.patch.object(pub, "check_git_upstream", return_value=("1234567890ab", 2)):
                rc_behind = pub.main(
                    [
                        "--repo-root",
                        str(root),
                        "--product-json",
                        str(prod),
                        "--server-linux-tar",
                        str(srv),
                        "--server-manifest",
                        str(manifest),
                    ]
                )
                self.assertEqual(rc_behind, 1)

            # Up-to-date non-dry-run invokes phub release publish with --git-commit and --notes-url
            with (
                mock.patch.object(pub, "check_git_upstream", return_value=("1234567890ab", 0)),
                mock.patch.object(pub, "find_phub", return_value="phub"),
                mock.patch.object(pub.subprocess, "run", return_value=mock.Mock(returncode=0)) as run_mock,
            ):
                rc_pub = pub.main(
                    [
                        "--repo-root",
                        str(root),
                        "--product-json",
                        str(prod),
                        "--server-linux-tar",
                        str(srv),
                        "--server-manifest",
                        str(manifest),
                        "--notes-url",
                        "https://example.invalid/notes",
                        "--json",
                    ]
                )
                self.assertEqual(rc_pub, 0)
                run_mock.assert_called_once()
                cmd = run_mock.call_args.args[0]
                self.assertEqual(cmd[:4], ["phub", "release", "publish", "vscodium"])
                self.assertIn("--git-commit", cmd)
                self.assertIn(commit, cmd)
                self.assertIn("--notes-url", cmd)
                self.assertEqual(run_mock.call_args.kwargs.get("timeout"), pub.PHUB_PUBLISH_TIMEOUT_SECONDS)

            # Unified --vsix staging produces vscodium-<X.Y.Z>.vsix
            vsix = root / "companion.vsix"
            vsix.write_bytes(b"PK\x03\x04vsix")
            with mock.patch.object(pub, "check_git_upstream", return_value=("1234567890ab", 0)):
                rc_vsix = pub.main(
                    [
                        "--repo-root",
                        str(root),
                        "--product-json",
                        str(prod),
                        "--vsix",
                        str(vsix),
                        "--dry-run",
                        "--skip-git-fetch",
                    ]
                )
                self.assertEqual(rc_vsix, 0)

    def test_auto_bump_patch_rules(self) -> None:
        self.assertEqual(pub.auto_bump_patch("1.143.17954", None, ["win32_x64"]), "1.143.17954")
        self.assertEqual(
            pub.auto_bump_patch("1.143.17954", {"version": "1.143.17953", "files": {}}, ["win32_x64"]),
            "1.143.17954",
        )
        # Same version already on server -> bump +1
        self.assertEqual(
            pub.auto_bump_patch(
                "1.143.17954",
                {"version": "1.143.17954", "files": {"server_linux_x64": {"version": "1.143.17954"}}},
                ["win32_x64"],
            ),
            "1.143.17955",
        )
        # Server ahead on same X.Y -> server_Z + 1
        self.assertEqual(
            pub.auto_bump_patch(
                "1.143.17954",
                {"version": "1.143.17958", "files": {"win32_x64": {"version": "1.143.17958"}}},
                ["win32_x64"],
            ),
            "1.143.17959",
        )
        # Higher upstream minor -> base unchanged
        self.assertEqual(
            pub.auto_bump_patch("1.144.0", {"version": "1.143.17959", "files": {}}, ["win32_x64"]),
            "1.144.0",
        )
        # Server has higher X.Y -> fail closed
        with self.assertRaisesRegex(ValueError, "higher major.minor"):
            pub.auto_bump_patch("1.143.17954", {"version": "1.144.0", "files": {}}, ["win32_x64"])

    def test_package_win32_zip_layout_sidecar_and_guards(self) -> None:
        commit = "e646868227c3e3a9e3f24277c8c7220be42c0be7"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            build = _make_win32_build_dir(root, commit)
            # Stale sidecar inside build dir must be replaced cleanly
            (build / ".hub-release.json").write_text('{"version":"0.0.1"}', encoding="utf-8")
            out_zip = root / "assets" / "vscodium-1.143.17955-win32-x64.zip"

            result = pub.package_win32_zip(build, out_zip, version="1.143.17955", commit=commit)
            self.assertEqual(result, out_zip)
            self.assertTrue(out_zip.is_file())
            self.assertFalse(out_zip.with_name(out_zip.name + ".tmp").exists())

            with zipfile.ZipFile(out_zip, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("VSCodium - Insiders.exe", names)
                self.assertIn("resources/app/product.json", names)
                self.assertIn("resources/app/out/mainImpl.js", names)
                self.assertIn("resources/app/out/vs/workbench/workbench.desktop.main.js", names)
                self.assertIn(".hub-release.json", names)
                self.assertFalse(any(n.startswith("VSCode-win32-x64/") for n in names))
                sidecar = json.loads(zf.read(".hub-release.json").decode("utf-8"))
                self.assertEqual(sidecar["schema_version"], 1)
                self.assertEqual(sidecar["app"], "vscodium")
                self.assertEqual(sidecar["artifact_key"], "win32_x64")
                self.assertEqual(sidecar["version"], "1.143.17955")
                self.assertEqual(sidecar["git_commit"], commit)
                self.assertTrue(sidecar["built_at"].endswith("Z"))

            # Size cap violation cleans up .tmp
            capped_zip = root / "assets" / "capped.zip"
            with self.assertRaisesRegex(ValueError, "exceeding Project Hub"):
                pub.package_win32_zip(build, capped_zip, version="1.143.17955", commit=commit, max_bytes=32)
            self.assertFalse(capped_zip.exists())
            self.assertFalse(capped_zip.with_name(capped_zip.name + ".tmp").exists())

            # Reparse point / symlink rejection
            bad_file = build / "resources/app/out/mainImpl.js"
            with mock.patch.object(pub, "_is_reparse_point", side_effect=lambda p: p == bad_file):
                with self.assertRaisesRegex(ValueError, "missing required file|symlink/reparse point"):
                    pub.package_win32_zip(build, root / "assets/sym.zip", version="1.143.17955", commit=commit)

            extra_link = build / "extra_link.txt"
            extra_link.write_text("x", encoding="utf-8")
            with mock.patch.object(pub, "_is_reparse_point", side_effect=lambda p: p == extra_link):
                with self.assertRaisesRegex(ValueError, "symlink/reparse point"):
                    pub.package_win32_zip(build, root / "assets/sym2.zip", version="1.143.17955", commit=commit)
            extra_link.unlink()

            # Missing required file rejection
            (build / "VSCodium - Insiders.exe").unlink()
            with self.assertRaisesRegex(ValueError, "missing required file"):
                pub.package_win32_zip(build, root / "assets/missing.zip", version="1.143.17955", commit=commit)

    def test_cli_package_win32_zip_auto_bump_and_flag_conflicts(self) -> None:
        commit = "e646868227c3e3a9e3f24277c8c7220be42c0be7"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            build = _make_win32_build_dir(root, commit, version="1.143.17954-insider")
            # Pre-populate stale win32 ZIPs in assets/ to ensure --package-win32-zip avoids ambiguity errors
            assets = root / "assets"
            assets.mkdir()
            (assets / "vscodium-1.143.17953-win32-x64.zip").write_bytes(b"old1")
            (assets / "vscodium-1.143.17954-win32-x64.zip").write_bytes(b"old2")

            manifest = root / "manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "version": "1.143.17954",
                        "git_commit": commit,
                        "files": {
                            "server_linux_x64": {"version": "1.143.17954", "sha256": "a" * 64}
                        },
                    }
                ),
                encoding="utf-8",
            )

            # Incompatible flag combinations -> exit 2
            self.assertEqual(
                pub.main(["--repo-root", str(root), "--auto-bump-patch", "--version", "1.143.17955"]),
                2,
            )
            self.assertEqual(
                pub.main(["--repo-root", str(root), "--auto-bump-patch", "--verify-only"]),
                2,
            )
            self.assertEqual(
                pub.main(
                    [
                        "--repo-root",
                        str(root),
                        "--package-win32-zip",
                        "--win32-zip",
                        str(assets / "vscodium-1.143.17954-win32-x64.zip"),
                    ]
                ),
                2,
            )

            # End-to-end dry-run with --package-win32-zip --auto-bump-patch
            with (
                mock.patch.object(pub, "check_git_upstream", return_value=("1234567890ab", 0)),
                mock.patch.object(pub.subprocess, "run") as run_mock,
            ):
                rc = pub.main(
                    [
                        "--repo-root",
                        str(root),
                        "--win32-build-dir",
                        str(build),
                        "--server-manifest",
                        str(manifest),
                        "--package-win32-zip",
                        "--auto-bump-patch",
                        "--dry-run",
                        "--skip-git-fetch",
                    ]
                )
                self.assertEqual(rc, 0)
                run_mock.assert_not_called()

            out_zip = assets / "vscodium-1.143.17955-win32-x64.zip"
            self.assertTrue(out_zip.is_file())
            with zipfile.ZipFile(out_zip, "r") as zf:
                sidecar = json.loads(zf.read(".hub-release.json").decode("utf-8"))
                self.assertEqual(sidecar["version"], "1.143.17955")
                self.assertEqual(sidecar["git_commit"], commit)


if __name__ == "__main__":
    unittest.main()
