#!/usr/bin/env python3
"""Unit and pairwise-matrix tests for dev/custom-server-support/distribute.py."""

from __future__ import annotations

import hashlib
import io
import json
import os
import sys
import tarfile
import tempfile
import unittest
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import distribute as dist


COMMIT = "e646868227c3e3a9e3f24277c8c7220be42c0be7"
DESKTOP_VERSION = "1.143.17954-insider"
PKG_VERSION = "1.143.17954"


def _make_server_tar(path: Path, *, commit: str | None = COMMIT, include_product: bool = True, symlink_product: bool = False) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(path, "w:gz") as tf:
        if include_product:
            info = tarfile.TarInfo(name="vscodium-reh-linux-x64/product.json")
            if symlink_product:
                info.type = tarfile.SYMTYPE
                info.linkname = "/etc/passwd"
                tf.addfile(info)
            else:
                body = json.dumps({"commit": commit} if commit is not None else {}).encode("utf-8")
                info.size = len(body)
                tf.addfile(info, io.BytesIO(body))
        else:
            info = tarfile.TarInfo(name="vscodium-reh-linux-x64/bin/server")
            info.size = 4
            tf.addfile(info, io.BytesIO(b"data"))
    return dist.digest(path)


def _make_portable_editor(root: Path, *, with_data: bool = True, with_ssh: bool = True, desktop_version: str = DESKTOP_VERSION, commit: str = COMMIT, settings_raw: bytes | None = None) -> Path:
    editor = root / "editor"
    app = editor / "resources/app"
    app.mkdir(parents=True)
    (app / "product.json").write_text(json.dumps({"commit": commit, "version": desktop_version}), encoding="utf-8")
    (app / "package.json").write_text(json.dumps({"version": desktop_version}), encoding="utf-8")
    exe_name = "VSCodium - Insiders.exe" if os.name == "nt" else "codium-insiders"
    (editor / exe_name).write_bytes(b"stub-exe")
    if with_data:
        ext_dir = editor / "data/extensions"
        ext_dir.mkdir(parents=True)
        if with_ssh:
            (ext_dir / "jeanp413.open-remote-ssh-0.6.2").mkdir()
        user_dir = editor / "data/user-data/User"
        user_dir.mkdir(parents=True)
        if settings_raw is not None:
            (user_dir / "settings.json").write_bytes(settings_raw)
    return editor


class DistributeTests(unittest.TestCase):
    def _patch_env(self, root: Path, tar_rel: str, sha: str):
        meta = json.loads((Path(__file__).resolve().parent / "package.json").read_text(encoding="utf-8"))
        meta = json.loads(json.dumps(meta))
        meta["serverDistribution"]["archives"]["linux-x64"] = {"source": tar_rel, "sha256": sha}
        (root / "LICENSE").write_text("MIT License\n", encoding="utf-8")
        output = root / "assets" / f"vscodium-{meta['version']}.vsix"
        return mock.patch.multiple(
            dist,
            ROOT=root,
            META=meta,
            DIST=meta["serverDistribution"],
            OUTPUT=output,
            REQUIRED_SSH_VERSION=meta["serverDistribution"].get("requiredSshExtensionVersion", "0.6.2"),
        ), output

    def test_verify_archives_guards(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rel = "assets/server.tar.gz"
            sha = _make_server_tar(root / rel, commit=COMMIT)
            patcher, _ = self._patch_env(root, rel, sha)
            with patcher:
                dist.verify_archives()

            # Checksum mismatch
            patcher_bad, _ = self._patch_env(root, rel, "0" * 64)
            with patcher_bad, self.assertRaisesRegex(RuntimeError, "Checksum mismatch"):
                dist.verify_archives()

            # Wrong commit
            sha_wrong = _make_server_tar(root / rel, commit="1" * 40)
            patcher_wrong, _ = self._patch_env(root, rel, sha_wrong)
            with patcher_wrong, self.assertRaisesRegex(RuntimeError, "Wrong server source commit"):
                dist.verify_archives()

            # Missing product.json
            sha_missing = _make_server_tar(root / rel, include_product=False)
            patcher_missing, _ = self._patch_env(root, rel, sha_missing)
            with patcher_missing, self.assertRaisesRegex(RuntimeError, "Expected one top-level"):
                dist.verify_archives()

            # Non-regular symlink product.json (extractfile returns None)
            sha_sym = _make_server_tar(root / rel, symlink_product=True)
            patcher_sym, _ = self._patch_env(root, rel, sha_sym)
            with patcher_sym, self.assertRaisesRegex(RuntimeError, "not a regular readable file"):
                dist.verify_archives()

    def test_build_vsix_valid_xml_deterministic_and_tmp_cleanup(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rel = "assets/server.tar.gz"
            sha = _make_server_tar(root / rel, commit=COMMIT)
            patcher, output = self._patch_env(root, rel, sha)
            with patcher:
                dist.META["displayName"] = "Working Area <Server> & Tools"
                dist.build()
                self.assertTrue(output.is_file())
                # No lingering temp files
                self.assertEqual([p.name for p in output.parent.glob("*.tmp")], [])
                with zipfile.ZipFile(output, "r") as zf:
                    names = set(zf.namelist())
                    self.assertIn("extension.vsixmanifest", names)
                    self.assertIn("[Content_Types].xml", names)
                    self.assertIn("extension/package.json", names)
                    self.assertIn("extension/extension.cjs", names)
                    self.assertIn(f"extension/servers/{COMMIT}/linux-x64.tar.gz", names)
                    manifest_xml = zf.read("extension.vsixmanifest").decode("utf-8")
                    types_xml = zf.read("[Content_Types].xml").decode("utf-8")
                    self.assertIn("<DisplayName>Working Area &lt;Server&gt; &amp; Tools</DisplayName>", manifest_xml)
                    self.assertNotIn("<DisplayName>Working Area <Server>", manifest_xml)
                    self.assertIn('ContentType="application/json"', types_xml)
                    try:
                        ET.fromstring(manifest_xml)
                        ET.fromstring(types_xml)
                    except ImportError:
                        pass  # MSYS2 Python may lack pyexpat DLL
                    # Archive entry stored uncompressed
                    srv_info = zf.getinfo(f"extension/servers/{COMMIT}/linux-x64.tar.gz")
                    self.assertEqual(srv_info.compress_type, zipfile.ZIP_STORED)

    def test_install_guards_and_backup_ordering(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rel = "assets/server.tar.gz"
            sha = _make_server_tar(root / rel, commit=COMMIT)
            patcher, output = self._patch_env(root, rel, sha)
            with patcher:
                dist.build()

                # Non-portable editor rejected
                no_data = _make_portable_editor(root / "no_data", with_data=False)
                with self.assertRaisesRegex(RuntimeError, "portable editor"):
                    dist.install(no_data)

                # Wrong desktop version rejected
                wrong_ver = _make_portable_editor(root / "wrong_ver", desktop_version="1.0.0")
                with self.assertRaisesRegex(RuntimeError, "does not match"):
                    dist.install(wrong_ver)

                # Missing Open Remote SSH 0.6.2 rejected
                no_ssh = _make_portable_editor(root / "no_ssh", with_ssh=False)
                with self.assertRaisesRegex(RuntimeError, "Install Open Remote SSH"):
                    dist.install(no_ssh)

                # JSONC settings refused without modification
                jsonc = _make_portable_editor(root / "jsonc", settings_raw=b"// comment\n{}\n")
                with self.assertRaises(json.JSONDecodeError):
                    dist.install(jsonc)

                # Conflicting serverInstallPath rejected
                conflict = _make_portable_editor(
                    root / "conflict",
                    settings_raw=json.dumps({"remote.SSH.serverInstallPath": {"host-a": "/opt/srv"}}).encode("utf-8"),
                )
                with self.assertRaisesRegex(RuntimeError, "Existing host-specific"):
                    dist.install(conflict)

                # Failed CLI install must NOT leave settings-backup.json behind
                cli_fail = _make_portable_editor(
                    root / "cli_fail",
                    settings_raw=json.dumps({"remote.SSH.connectionBackend": "ssh2"}).encode("utf-8"),
                )
                with mock.patch.object(dist.subprocess, "run", side_effect=RuntimeError("cli boom")):
                    with self.assertRaisesRegex(RuntimeError, "cli boom"):
                        dist.install(cli_fail)
                backup_path = cli_fail / "data/user-data/User/globalStorage/itcups.vscodium-custom-server/settings-backup.json"
                self.assertFalse(backup_path.exists(), "settings-backup.json must not be seeded when CLI install fails")

                # TOCTOU settings edit during CLI install must abort AND not leave backup seed
                toctou = _make_portable_editor(
                    root / "toctou",
                    settings_raw=json.dumps({"remote.SSH.connectionBackend": "ssh2"}).encode("utf-8"),
                )
                def _mutate_settings(*args, **kwargs):
                    (toctou / "data/user-data/User/settings.json").write_text('{"other": 1}', encoding="utf-8")
                    return mock.Mock(returncode=0)
                with mock.patch.object(dist.subprocess, "run", side_effect=_mutate_settings):
                    with self.assertRaisesRegex(RuntimeError, "Settings changed during extension installation"):
                        dist.install(toctou)
                toctou_backup = toctou / "data/user-data/User/globalStorage/itcups.vscodium-custom-server/settings-backup.json"
                self.assertFalse(toctou_backup.exists())

                # Happy path: writes settings + backup seed + passes timeout + sanitizes env
                ok_editor = _make_portable_editor(
                    root / "ok",
                    settings_raw=json.dumps({"remote.SSH.connectionBackend": "ssh2"}).encode("utf-8"),
                )
                with mock.patch.dict(os.environ, {"VSCODE_DEV": "1", "NODE_OPTIONS": "--inspect"}), mock.patch.object(
                    dist.subprocess, "run", return_value=mock.Mock(returncode=0)
                ) as run_mock:
                    dist.install(ok_editor)
                run_mock.assert_called_once()
                call_env = run_mock.call_args.kwargs["env"]
                self.assertEqual(call_env["ELECTRON_RUN_AS_NODE"], "1")
                self.assertNotIn("VSCODE_DEV", call_env)
                self.assertNotIn("NODE_OPTIONS", call_env)
                self.assertEqual(run_mock.call_args.kwargs["timeout"], dist.CLI_INSTALL_TIMEOUT_SECONDS)
                updated = json.loads((ok_editor / "data/user-data/User/settings.json").read_text(encoding="utf-8"))
                self.assertEqual(updated["remote.SSH.connectionBackend"], "native")
                self.assertEqual(updated["remote.SSH.serverInstallPath"], {"*": "~/.vscodium-working-area-server"})
                ok_backup = ok_editor / "data/user-data/User/globalStorage/itcups.vscodium-custom-server/settings-backup.json"
                self.assertTrue(ok_backup.is_file())
                seed = json.loads(ok_backup.read_text(encoding="utf-8"))
                self.assertEqual(seed["previous"]["connectionBackend"], {"present": True, "value": "ssh2"})

    def test_hub_client_https_and_no_redirect_and_publish_guards(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg_dir = root / "cfg"
            cfg_dir.mkdir()
            key_file = root / "key"
            key_file.write_text("secret-token\n", encoding="utf-8")

            # Non-HTTPS rejected
            (cfg_dir / "client.json").write_text(json.dumps({"url": "http://127.0.0.1:9"}), encoding="utf-8")
            with mock.patch.dict(os.environ, {"PHUB_CONFIG_DIR": str(cfg_dir), "PHUB_KEY_FILE": str(key_file)}):
                with self.assertRaisesRegex(RuntimeError, "Publishing requires HTTPS"):
                    dist.hub_client()

            # Valid HTTPS hub_client installs NoRedirect so 302 redirects never forward Bearer auth
            (cfg_dir / "client.json").write_text(json.dumps({"url": "https://hub.invalid"}), encoding="utf-8")
            captured_handlers = []
            real_build_opener = urllib.request.build_opener
            def _capture_opener(*handlers):
                captured_handlers.extend(handlers)
                return real_build_opener(*handlers)
            with mock.patch.dict(os.environ, {"PHUB_CONFIG_DIR": str(cfg_dir), "PHUB_KEY_FILE": str(key_file)}), mock.patch.object(
                urllib.request, "build_opener", side_effect=_capture_opener
            ):
                hub_url, _ = dist.hub_client()
            self.assertEqual(hub_url, "https://hub.invalid")
            redirect_handlers = [h for h in captured_handlers if isinstance(h, urllib.request.HTTPRedirectHandler)]
            self.assertEqual(len(redirect_handlers), 1)
            dummy_req = urllib.request.Request("https://hub.invalid/downloads/vscodium.json", headers={"Authorization": "Bearer secret"})
            self.assertIsNone(
                redirect_handlers[0].redirect_request(dummy_req, io.BytesIO(), 302, "Found", {}, "https://evil.invalid/steal"),
                "NoRedirect must refuse redirects instead of forwarding Bearer auth",
            )

            # Publish guard matrix with stubbed hub_client
            rel = "assets/server.tar.gz"
            sha = _make_server_tar(root / rel, commit=COMMIT)
            patcher, output = self._patch_env(root, rel, sha)
            with patcher:
                dist.build()
                vsix_bytes = output.read_bytes()
                vsix_sha = dist.digest(output)

                def _fake_resp(payload: bytes):
                    cm = mock.MagicMock()
                    cm.__enter__.return_value = io.BytesIO(payload)
                    cm.__exit__.return_value = False
                    return cm

                # 1. Pruning refusal when 3 versions already exist
                def _req_prune(method, route, body=None):
                    return _fake_resp(json.dumps({"versions": ["1.0.0", "1.0.1", "1.0.2"], "files": {}}).encode())
                with mock.patch.object(dist, "hub_client", return_value=("https://hub.invalid", _req_prune)):
                    with self.assertRaisesRegex(RuntimeError, "prune remote releases"):
                        dist.publish()

                # 2. Identical already published -> idempotent no-op
                def _req_same(method, route, body=None):
                    return _fake_resp(json.dumps({
                        "versions": [PKG_VERSION],
                        "files": {"vsix": {"name": output.name, "sha256": vsix_sha}},
                    }).encode())
                with mock.patch.object(dist, "hub_client", return_value=("https://hub.invalid", _req_same)):
                    dist.publish()

                # 3. Different SHA for same filename -> overwrite refusal
                def _req_diff(method, route, body=None):
                    return _fake_resp(json.dumps({
                        "versions": [PKG_VERSION],
                        "files": {"vsix": {"name": output.name, "sha256": "0" * 64}},
                    }).encode())
                with mock.patch.object(dist, "hub_client", return_value=("https://hub.invalid", _req_diff)):
                    with self.assertRaisesRegex(RuntimeError, "Refusing to overwrite"):
                        dist.publish()

                # 4. First publish after 404 -> PUT + GET verify + receipt written
                def _req_first(method, route, body=None):
                    if method == "GET" and route == "/downloads/vscodium.json":
                        raise urllib.error.HTTPError(route, 404, "Not Found", {}, None)
                    if method == "PUT":
                        self.assertEqual(body.read(), vsix_bytes)
                        return _fake_resp(json.dumps({"pruned": []}).encode())
                    if method == "GET" and route == f"/downloads/vscodium/{output.name}":
                        return _fake_resp(vsix_bytes)
                    raise AssertionError(f"Unexpected request {method} {route}")
                with mock.patch.object(dist, "hub_client", return_value=("https://hub.invalid", _req_first)):
                    dist.publish()
                receipt = json.loads((root / "_review/server-distribution/publish-receipt.json").read_text(encoding="utf-8"))
                self.assertEqual(receipt["sha256"], vsix_sha)

                # 5. Download checksum mismatch after upload raises
                def _req_corrupt_dl(method, route, body=None):
                    if method == "GET" and route == "/downloads/vscodium.json":
                        raise urllib.error.HTTPError(route, 404, "Not Found", {}, None)
                    if method == "PUT":
                        body.read()
                        return _fake_resp(json.dumps({"pruned": []}).encode())
                    return _fake_resp(b"corrupted-download")
                with mock.patch.object(dist, "hub_client", return_value=("https://hub.invalid", _req_corrupt_dl)):
                    with self.assertRaisesRegex(RuntimeError, "Published download checksum mismatch"):
                        dist.publish()

    def test_publish_via_hub_script_delegates_to_unified_publisher(self) -> None:
        with mock.patch.object(dist.subprocess, "run", return_value=mock.Mock(returncode=0)) as run_mock:
            dist.publish_via_hub_script()
        run_mock.assert_called_once()
        cmd = run_mock.call_args.args[0]
        self.assertEqual(Path(cmd[1]).name, "publish_hub_release.py")
        self.assertIn("--vsix", cmd)
        self.assertEqual(cmd[cmd.index("--vsix") + 1], str(dist.OUTPUT))
        self.assertIn("--version", cmd)
        self.assertEqual(cmd[cmd.index("--version") + 1], str(dist.META["version"]))
        self.assertIn("--commit", cmd)
        self.assertEqual(cmd[cmd.index("--commit") + 1], str(dist.DIST["commit"]))
        self.assertTrue(run_mock.call_args.kwargs.get("check"))
        self.assertGreater(run_mock.call_args.kwargs.get("timeout", 0), 0)


if __name__ == "__main__":
    unittest.main()
