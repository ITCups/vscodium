"""Build/publish the offline-server VSIX; optionally install in an explicit portable editor.

Uses Python's standard library. The only child is the inspected Electron-as-Node
extension-management CLI, never a shell or the desktop-launch CLI branch.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
META = json.loads((HERE / "package.json").read_text(encoding="utf-8"))
DIST = META["serverDistribution"]
OUTPUT = ROOT / "assets" / f"vscodium-{META['version']}.vsix"


REQUIRED_SSH_VERSION = DIST.get("requiredSshExtensionVersion", "0.6.2")
CLI_INSTALL_TIMEOUT_SECONDS = 180


def digest(file):
    value = hashlib.sha256()
    with Path(file).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def atomic_json(file, value):
    file.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=file.name + ".", suffix=".tmp", dir=str(file.parent))
    temporary = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(value, indent=2) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        temporary.replace(file)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def verify_archives():
    for platform, archive in DIST["archives"].items():
        file = ROOT / archive["source"]
        if digest(file) != archive["sha256"]:
            raise RuntimeError(f"Checksum mismatch: {file}")
        # Read identity without extracting executable files onto the build machine.
        with tarfile.open(file, "r:gz") as tar:
            products = []
            for member in tar.getmembers():
                clean_parts = [p for p in Path(member.name).parts if p not in (".", "")]
                if len(clean_parts) in (1, 2) and clean_parts[-1] == "product.json":
                    products.append(member)
            if len(products) != 1:
                raise RuntimeError(f"Expected one top-level server product.json: {platform}")
            if not products[0].isfile():
                raise RuntimeError(f"Server product.json is not a regular readable file: {platform}")
            extracted = tar.extractfile(products[0])
            if extracted is None:
                raise RuntimeError(f"Server product.json is not a regular readable file: {platform}")
            product = json.load(extracted)
            if product.get("commit") != DIST["commit"]:
                raise RuntimeError(f"Wrong server source commit: {platform}")


def build():
    verify_archives()
    dependencies = ",".join(META["extensionDependencies"])
    manifest = f'''<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011">
<Metadata><Identity Language="en-US" Id="{META['name']}" Version="{META['version']}" Publisher="{META['publisher']}"/>
<DisplayName>{escape(META['displayName'])}</DisplayName><Description xml:space="preserve">{escape(META['description'])}</Description><Tags/><Categories>Other</Categories><GalleryFlags>Public</GalleryFlags>
<Properties><Property Id="Microsoft.VisualStudio.Code.Engine" Value="{META['engines']['vscode']}"/><Property Id="Microsoft.VisualStudio.Code.ExtensionDependencies" Value="{dependencies}"/><Property Id="Microsoft.VisualStudio.Code.ExtensionKind" Value="ui"/><Property Id="Microsoft.VisualStudio.Code.ExecutesCode" Value="true"/></Properties></Metadata>
<Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation><Dependencies/>
<Assets><Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/></Assets></PackageManifest>'''
    types = '''<?xml version="1.0" encoding="utf-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="json" ContentType="application/json"/><Default Extension="cjs" ContentType="application/javascript"/><Default Extension="gz" ContentType="application/octet-stream"/><Default Extension="txt" ContentType="text/plain"/><Default Extension="vsixmanifest" ContentType="text/xml"/></Types>'''
    def add(package, name, source=None, text=None, stored=False):
        info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED
        info.external_attr = 0o644 << 16
        if source is not None:
            with Path(source).open("rb") as stream, package.open(info, "w") as target:
                shutil.copyfileobj(stream, target, 1024 * 1024)
        else:
            package.writestr(info, text)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=OUTPUT.name + ".", suffix=".tmp", dir=str(OUTPUT.parent))
    os.close(fd)
    temporary = Path(tmp_name)
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as package:
            add(package, "extension.vsixmanifest", text=manifest)
            add(package, "[Content_Types].xml", text=types)
            for name in ("package.json", "extension.cjs"):
                add(package, "extension/" + name, source=HERE / name)
            add(package, "extension/LICENSE.txt", source=ROOT / "LICENSE")
            for platform, archive in DIST["archives"].items():
                add(package, f"extension/servers/{DIST['commit']}/{platform}.tar.gz", source=ROOT / archive["source"], stored=True)
        temporary.replace(OUTPUT)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    print(f"Built {OUTPUT} ({OUTPUT.stat().st_size} bytes), sha256={digest(OUTPUT)}")


def install(editor):
    editor = editor.resolve(strict=True)
    app = editor / "resources/app"
    product = json.loads((app / "product.json").read_text(encoding="utf-8"))
    version = json.loads((app / "package.json").read_text(encoding="utf-8"))["version"]
    if product.get("commit") != DIST["commit"] or version != DIST["desktopVersion"]:
        raise RuntimeError("Selected desktop does not match this server package")
    data = editor / "data"
    if not data.is_dir():
        raise RuntimeError("Only an existing portable editor is supported; refusing to alter a shared profile")
    extensions = data / "extensions"
    if not list(extensions.glob(f"jeanp413.open-remote-ssh-{REQUIRED_SSH_VERSION}*")):
        raise RuntimeError(f"Install Open Remote SSH {REQUIRED_SSH_VERSION} in this portable editor first")
    settings_file = data / "user-data/User/settings.json"
    # Deliberately refuse JSONC instead of rewriting comments or unrelated settings.
    original_settings = settings_file.read_bytes() if settings_file.exists() else None
    current = json.loads(original_settings.decode("utf-8-sig")) if original_settings is not None else {}
    desired = dict(DIST["sshSettings"])
    extension = extensions / f"{META['publisher']}.{META['name']}-{META['version']}"
    desired["serverDownloadUrlTemplate"] = (extension / "servers").as_uri() + "/${commit}/${os}-${arch}.tar.gz"
    existing = current.get("remote.SSH.serverInstallPath")
    if existing and existing != desired["serverInstallPath"]:
        raise RuntimeError("Existing host-specific server paths require review; no settings changed")
    env = dict(os.environ, ELECTRON_RUN_AS_NODE="1", VSCODE_CLI_ENCODING="utf8")
    for key in ("VSCODE_DEV", "VSCODE_IPC_HOOK_CLI", "NODE_OPTIONS"):
        env.pop(key, None)
    executable = editor / ("VSCodium - Insiders.exe" if os.name == "nt" else "codium-insiders")
    if not executable.is_file():
        raise RuntimeError(f"Expected editor executable not found: {executable}")
    subprocess.run(
        [str(executable), str(app / "out/cli.js"), "--install-extension", str(OUTPUT), "--force", "--extensions-dir", str(extensions), "--user-data-dir", str(data / "user-data")],
        env=env,
        check=True,
        timeout=CLI_INSTALL_TIMEOUT_SECONDS,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    if (settings_file.read_bytes() if settings_file.exists() else None) != original_settings:
        raise RuntimeError("Settings changed during extension installation; companion installed but SSH settings were not overwritten")
    backup = data / f"user-data/User/globalStorage/{META['publisher']}.{META['name']}/settings-backup.json"
    wrote_backup = False
    if not backup.exists() and any(current.get("remote.SSH." + key) != value for key, value in desired.items()):
        previous = {key: {"present": "remote.SSH." + key in current, "value": current.get("remote.SSH." + key)} for key in desired}
        atomic_json(backup, {"previous": previous, "applied": desired})
        wrote_backup = True
    try:
        for key, value in desired.items():
            current["remote.SSH." + key] = value
        atomic_json(settings_file, current)
    except Exception:
        if wrote_backup:
            backup.unlink(missing_ok=True)
        raise
    print(f"Installed and configured {extension}; restore record: {backup}")
    print("Existing editor windows were not reloaded. Reconnect after reloading the Working Area window.")


def hub_client():
    config_dir = Path(os.environ.get("PHUB_CONFIG_DIR", str(Path.home() / ".config/project-hub")))
    config = json.loads((config_dir / "client.json").read_text(encoding="utf-8-sig"))
    url = os.environ.get("PHUB_URL", config["url"]).rstrip("/")
    if urllib.parse.urlparse(url).scheme != "https":
        raise RuntimeError("Publishing requires HTTPS")
    key = Path(os.environ.get("PHUB_KEY_FILE", str(Path.home() / ".config/itcups-auth/key"))).read_text(encoding="utf-8-sig").strip()
    # Never follow authenticated redirects to another endpoint/host.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None
    proxy = config.get("proxy", "")
    opener = urllib.request.build_opener(NoRedirect(), urllib.request.ProxyHandler({"http": proxy, "https": proxy} if proxy else {}))
    def request(method, route, body=None):
        headers = {"Authorization": "Bearer " + key}
        if body is not None:
            if isinstance(body, (bytes, bytearray)):
                length = len(body)
            elif hasattr(body, "fileno"):
                length = os.fstat(body.fileno()).st_size
            else:
                raise TypeError("Request body must be bytes or a file object")
            headers.update({"Content-Type": "application/octet-stream", "Content-Length": str(length)})
        req = urllib.request.Request(url + route, data=body, method=method, headers=headers)
        return opener.open(req, timeout=180)
    return url, request


def publish():
    url, request = hub_client()
    output_sha = digest(OUTPUT)
    try:
        with request("GET", "/downloads/vscodium.json") as response:
            old = json.load(response)
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
        old = {"versions": [], "files": {}}
    versions = old["versions"]
    if META["version"] not in versions and len(versions) >= 3:
        raise RuntimeError("Publishing would prune remote releases; refusing destructive retention")
    for file in old["files"].values():
        if file["name"] == OUTPUT.name:
            if file["sha256"] == output_sha:
                print("Identical package is already published")
                return
            raise RuntimeError("Refusing to overwrite an existing published package")
    if META["version"] in versions:
        raise RuntimeError("Refusing to replace a retained historical release; inspect its files first")
    with OUTPUT.open("rb") as body:
        with request("PUT", f"/api/releases/vscodium/{OUTPUT.name}?sha256={output_sha}", body) as response:
            result = json.load(response)
    with request("GET", "/downloads/vscodium/" + OUTPUT.name) as response:
        actual = hashlib.sha256()
        for chunk in iter(lambda: response.read(1024 * 1024), b""):
            actual.update(chunk)
    if actual.hexdigest() != output_sha:
        raise RuntimeError("Published download checksum mismatch")
    receipt = {"url": url + "/downloads/vscodium/" + OUTPUT.name, "sha256": actual.hexdigest(), "size": OUTPUT.stat().st_size, "pruned": result.get("pruned", [])}
    atomic_json(ROOT / "_review/server-distribution/publish-receipt.json", receipt)
    print(json.dumps(receipt, indent=2))


def publish_via_hub_script():
    """Delegate VSIX publishing to scripts/publish_hub_release.py so --git-commit and multi-artifact guards stay unified."""
    script = ROOT / "scripts/publish_hub_release.py"
    cmd = [
        sys.executable,
        str(script),
        "--vsix",
        str(OUTPUT),
        "--version",
        str(META["version"]),
        "--commit",
        str(DIST["commit"]),
    ]
    subprocess.run(cmd, check=True, timeout=600)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", type=Path, metavar="PORTABLE_EDITOR")
    parser.add_argument("--publish", action="store_true", help="Publish VSIX via unified scripts/publish_hub_release.py (phub --git-commit)")
    parser.add_argument("--publish-legacy-http", action="store_true", help="Legacy direct HTTPS PUT publisher")
    args = parser.parse_args()
    build()
    if args.install:
        install(args.install)
    if args.publish:
        publish_via_hub_script()
    elif args.publish_legacy_http:
        publish()


if __name__ == "__main__":
    main()
