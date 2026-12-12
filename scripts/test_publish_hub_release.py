#!/usr/bin/env python3
"""Unit tests for scripts/publish_hub_release.py."""

from __future__ import annotations

import io
import json
import sys
import tarfile
import tempfile
import unittest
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

            # Missing upstream @{u} raises when fetch=True, returns behind=0 when fetch=False
            seq_no_upstream = [
                mock.Mock(returncode=0, stdout="deadbeef1234\n", stderr=""),
                mock.Mock(returncode=0, stdout="", stderr=""),
                mock.Mock(returncode=128, stdout="", stderr="fatal: no upstream configured"),
            ]
            with mock.patch.object(pub.subprocess, "run", side_effect=seq_no_upstream):
                with self.assertRaisesRegex(RuntimeError, "Could not compare HEAD"):
                    pub.check_git_upstream(root, fetch=True)

            seq_skip_fetch = [
                mock.Mock(returncode=0, stdout="deadbeef1234\n", stderr=""),
                mock.Mock(returncode=128, stdout="", stderr="fatal: no upstream"),
            ]
            with mock.patch.object(pub.subprocess, "run", side_effect=seq_skip_fetch):
                self.assertEqual(pub.check_git_upstream(root, fetch=False), ("deadbeef1234", 0))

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


if __name__ == "__main__":
    unittest.main()
