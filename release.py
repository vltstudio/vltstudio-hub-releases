"""Build the updater feed only from a complete, verified release."""
import base64
import datetime
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

tag = sys.argv[1]
if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
    raise ValueError("Invalid version")
root = Path("bundles")
platforms = {
    "windows-x86_64": "-setup.exe",
    "linux-x86_64": ".AppImage",
    "darwin-x86_64": ".app.tar.gz",
    "darwin-aarch64": ".app.tar.gz",
}
base = f"https://github.com/vltstudio/vltstudio-hub-releases/releases/download/{tag}/"
feed = {
    "version": tag[1:],
    "pub_date": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "platforms": {},
}
files = set()
checksums = []
with tempfile.TemporaryDirectory() as work:
    key = Path(work) / "key.pub"
    key.write_bytes(base64.b64decode("dW50cnVzdGVkIGNvbW1lbnQ6IG1pbmlzaWduIHB1YmxpYyBrZXk6IDJEN0I5RkQxNUE0QjQ0QTAKUldTZ1JFdGEwWjk3TGVMTmRjNkVZZjNjU2kzM2J1SmpjWHoxc2srcVluN3pMMEZmR2hmNXh6eGwK"))
    for platform, updater in platforms.items():
        for suffix in ([updater, ".dmg"] if platform.startswith("darwin") else [updater]):
            file = root / f"VLTStudio-Hub-{tag}-{platform}{suffix}"
            sig = file.with_name(file.name + ".sig")
            if not all(p.is_file() and not p.is_symlink() for p in (file, sig)):
                raise ValueError(f"Missing package or signature for {file}")
            files.update((file, sig))
            encoded = sig.read_text().strip()
            signature = Path(work) / "signature"
            signature.write_bytes(base64.b64decode(encoded, validate=True))
            subprocess.run(["minisign", "-Vm", str(file), "-p", str(key),
                            "-x", str(signature), "-l"], check=True)
            trusted = signature.read_text().splitlines()[2]
            if "version:" + tag[1:] not in trusted.split("\t"):
                raise ValueError(f"Signature version mismatch for {file}")
            checksums.append(f"{hashlib.sha256(file.read_bytes()).hexdigest()}  {file.name}")
            if suffix == updater:
                feed["platforms"][platform] = {"url": base + file.name, "signature": encoded}

if files != set(root.iterdir()):
    raise ValueError("Unexpected files")
(root / "latest.json").write_text(json.dumps(feed, indent=2) + "\n")
(root / "SHA256SUMS.txt").write_text("\n".join(checksums) + "\n")
