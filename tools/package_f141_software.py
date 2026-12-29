#!/usr/bin/env python3
"""Package Software 1.4.1 from the release commit without publishing.

Put the Software 1.4.0 downloads and SHA256SUMS.txt in releases/1.4.0.
Run python tools/package_f141_software.py from the repository root.
"""
import argparse
import json
from pathlib import Path
import subprocess

from package_f140_software import ROOT, checked, checksums, digest

PREVIOUS_SUMS = "7a94cc9213b7bfb268a1fefd9e8902883591f5411a5b2bb6eddb5f67092ba47f"
REPLACEMENTS = {
    "DOOM-GS.hdv": "demos/doom_gs/DOOM.hdv",
    "Pinball-Construction-Set.hdv": "demos/pinball_construction_set/dist/Appletini-PCS.hdv",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", type=Path, default=ROOT / "releases/1.4.0")
    parser.add_argument("--output", type=Path, default=ROOT / "releases/1.4.1")
    args = parser.parse_args()
    out = args.output.resolve()
    if out == args.previous.resolve():
        parser.error("Use a separate directory for the new release")
    previous = checksums(checked((args.previous / "SHA256SUMS.txt").read_bytes(),
                                 PREVIOUS_SUMS, "1.4.0/SHA256SUMS.txt"))
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()

    def committed(name):
        return subprocess.check_output(["git", "cat-file", "blob", f"{head}:{name}"], cwd=ROOT)

    catalog = checksums(committed("SHA256SUMS"))
    out.mkdir(parents=True, exist_ok=True)
    records = {}

    def save(name, data):
        path = out / name
        path.write_bytes(data)
        sha = digest(data)
        checked(path.read_bytes(), sha, name)
        records[name] = {"bytes": len(data), "sha256": sha}

    for name, old_sha in previous.items():
        if name in REPLACEMENTS:
            source = REPLACEMENTS[name]
            if catalog[source] == old_sha:
                raise ValueError(f"Expected a new disk for {name}")
            save(name, checked(committed(source), catalog[source], source))
        else:
            save(name, checked((args.previous / name).read_bytes(), old_sha, name))
            records[name]["unchanged_from"] = "1.4.0"

    sums = "".join(f"{record['sha256']}  {name}\n" for name, record in sorted(records.items()))
    save("SHA256SUMS.txt", sums.encode("ascii"))
    manifest = {"release": "Software 1.4.1", "head_commit": head, "assets": records}
    (out / "RELEASE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"{out}  {len(records)} assets including checksums  {head}")


if __name__ == "__main__":
    main()
