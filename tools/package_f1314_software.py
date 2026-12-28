#!/usr/bin/env python3
"""Package Software 1.3.14 from local files without publishing.

Put the previous release assets and SHA256SUMS.txt in releases/1.3.13.
Run from the repository root at the release commit.
    python tools/package_f1314_software.py
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PANEL = Path("utilities/a2d_control_panel/AppletiniA2D.po")

# Published SHA256SUMS.txt for the 20 downloads in Software 1.3.13.
PREVIOUS_SUMS = "b37bd9496b6add11fedb8a2473b331916531cf68650abfb0dd270678ba80e40c"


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
    parser.add_argument("--previous", type=Path, default=ROOT / "releases/1.3.13")
    parser.add_argument("--output", type=Path, default=ROOT / "releases/1.3.14")
    args = parser.parse_args()
    out = args.output.resolve()
    if out == args.previous.resolve():
        parser.error("Use a separate directory for the new release")
    previous = checksums(checked((args.previous / "SHA256SUMS.txt").read_bytes(),
                                 PREVIOUS_SUMS, "1.3.13/SHA256SUMS.txt"))

    # Read both files from the commit recorded in the local manifest.
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()

    def committed(name):
        return subprocess.check_output(["git", "cat-file", "blob", f"{head}:{name}"], cwd=ROOT)

    catalog = checksums(committed("SHA256SUMS"))
    panel = checked(committed(PANEL.as_posix()), catalog[PANEL.as_posix()], PANEL)
    out.mkdir(parents=True, exist_ok=True)
    records = {}

    def save(name, data):
        path = out / name
        path.write_bytes(data)
        sha = digest(data)
        checked(path.read_bytes(), sha, name)
        records[name] = {"bytes": len(data), "sha256": sha}
        if sha == previous.get(name):
            records[name]["unchanged_from"] = "1.3.13"

    save(PANEL.name, panel)
    for name, sha in previous.items():
        save(name, checked((args.previous / name).read_bytes(), sha, name))

    sums = "".join(f"{record['sha256']}  {name}\n" for name, record in sorted(records.items()))
    save("SHA256SUMS.txt", sums.encode("ascii"))
    manifest = {"release": "Software 1.3.14", "head_commit": head, "assets": records}
    (out / "RELEASE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"{out}  {len(records)} assets including checksums  {head}")


if __name__ == "__main__":
    main()
