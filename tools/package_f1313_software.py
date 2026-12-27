#!/usr/bin/env python3
"""Package Software 1.3.13 from local files without publishing.

Put the previous release assets and SHA256SUMS.txt in releases/1.3.12.
Run from the repository root with the TINIBROWSER cc65 toolchain on PATH.
    python demos/appletini_demos/appletini_webserver/build_tinibrowser.py
    python tools/package_f1313_software.py
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "demos/appletini_demos/appletini_webserver"
sys.path.insert(0, str(WEB))
from build_tinibrowser import data_fork
from mono_disk import extract

# Published checksum file for 1.3.12, including the updated GSLA disk.
PREVIOUS_SUMS = "e9ce78158a0b5be593ffb9ff0b788edc0ee0f25bae6bac13ef05e9ab359a06d5"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked(data, expected, name):
    if digest(data) != expected:
        raise ValueError(f"Unexpected SHA-256 for {name}")
    return data


def checksums(data):
    return {name: sha for sha, name in (line.split(None, 1) for line in
            data.decode("ascii").splitlines() if line and not line.startswith("#"))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", type=Path, default=ROOT / "releases/1.3.12")
    parser.add_argument("--output", type=Path, default=ROOT / "releases/1.3.13")
    args = parser.parse_args()
    out = args.output.resolve()
    if out == args.previous.resolve():
        parser.error("Use a separate directory for the new release")
    out.mkdir(parents=True, exist_ok=True)
    previous = checksums(checked((args.previous / "SHA256SUMS.txt").read_bytes(),
                                 PREVIOUS_SUMS, "1.3.12/SHA256SUMS.txt"))
    catalog = checksums((ROOT / "SHA256SUMS").read_bytes())
    records = {}

    def tracked(path):
        return checked(path.read_bytes(), catalog[path.relative_to(ROOT).as_posix()], path)

    def save(name, data):
        path = out / name
        path.write_bytes(data)
        sha = digest(data)
        checked(path.read_bytes(), sha, name)
        records[name] = {"bytes": len(data), "sha256": sha}
        if sha == previous.get(name):
            records[name]["unchanged_from"] = "1.3.12"

    demo_zip = WEB.parent / "Appletini_Demos.zip"
    tracked(demo_zip)
    with zipfile.ZipFile(demo_zip) as archive:
        name = "Appletini_Demos.po"
        demo = checked(archive.read(name), checksums(archive.read("SHA256SUMS.txt"))[name], name)
    browser = tracked(WEB / "TINIBROWSER.po")
    installer = WEB / "build/tinibrowser/TINIBROWSER.zip"
    with zipfile.ZipFile(installer) as archive:
        if archive.testzip() or archive.read("TINIBROWSER.po") != browser:
            raise ValueError("Rebuild the installer from the matching browser sources")
        for name in ("BROWSER.SYSTEM", "TINI.WEB", "TINI.NET"):
            payload = archive.read(name)
            if name == "BROWSER.SYSTEM":
                payload, address = data_fork(payload)
                if address != 0x2000:
                    raise ValueError("Invalid BROWSER.SYSTEM load address")
            if extract(browser, name) != payload or extract(demo, name) != payload:
                raise ValueError(f"Browser disks and installer disagree on {name}")
    save("Appletini-Demos.po", demo)
    save("TINIBROWSER.po", browser)
    save("TINIBROWSER.zip", installer.read_bytes())
    save("AppletiniCP.po", tracked(ROOT / "utilities/gs_control_panel/AppletiniCP.po"))
    for name, sha in previous.items():
        if name not in records:
            save(name, checked((args.previous / name).read_bytes(), sha, name))

    sums = "".join(f"{record['sha256']}  {name}\n" for name, record in sorted(records.items()))
    save("SHA256SUMS.txt", sums.encode("ascii"))
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    manifest = {"release": "Software 1.3.13", "head_commit": head, "assets": records}
    (out / "RELEASE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"{out}  {len(records)} assets including checksums  {head}")


if __name__ == "__main__":
    main()
