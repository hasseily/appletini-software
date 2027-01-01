#!/usr/bin/env python3
"""Package SPEEDO and both control panels from HEAD for Software 1.4.1a.

Install ACME as described in diagnostics/speed_dashboard/README.md.
Place the 1.4.1 assets and SHA256SUMS.txt in releases/1.4.1.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from package_f140_software import ROOT, checked, checksums, digest

PREVIOUS_SUMS = "e0f051532ada7a7e16e1cb4ab4f1ee6e7a887968c9e335b447841ae08bbf9be9"
SPEEDO_SHA = "e207a47c9bfe108ab3adfab1a5c750ec89fc8cda8a18c1611121bf18c3fe468b"
PANELS = {
    "AppletiniA2D.po": "utilities/a2d_control_panel/AppletiniA2D.po",
    "AppletiniCP.po": "utilities/gs_control_panel/AppletiniCP.po",
}


def speedo(head):
    """Rebuild from committed sources, including the ProDOS master."""
    project = "diagnostics/speed_dashboard"
    master = "demos/fatdog_magic/assets/ProDOS_2_4_3.po"
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        files = subprocess.check_output(
            ["git", "ls-tree", "--name-only", "-r", head, "--", project, master],
            cwd=ROOT, text=True).splitlines()
        for name in files:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(subprocess.check_output(
                ["git", "cat-file", "blob", f"{head}:{name}"], cwd=ROOT))
        env = dict(os.environ, PRODOS_MASTER=str(root / master))
        subprocess.run([sys.executable, "-B", "tools/build.py"], cwd=root / project,
                       env=env, check=True)
        return checked((root / project / "build/SPEEDO.po").read_bytes(), SPEEDO_SHA, "SPEEDO.po")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", type=Path, default=ROOT / "releases/1.4.1")
    parser.add_argument("--output", type=Path, default=ROOT / "releases/1.4.1a")
    args = parser.parse_args()
    out = args.output.resolve()
    if out == args.previous.resolve():
        parser.error("Use a separate directory for the new release")
    previous = checksums(checked((args.previous / "SHA256SUMS.txt").read_bytes(),
                                 PREVIOUS_SUMS, "1.4.1/SHA256SUMS.txt"))
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()

    def committed(path):
        return subprocess.check_output(["git", "cat-file", "blob", f"{head}:{path}"], cwd=ROOT)

    catalog = checksums(committed("SHA256SUMS"))
    disk = speedo(head)
    out.mkdir(parents=True, exist_ok=True)
    records = {}

    def save(name, data):
        path = out / name
        path.write_bytes(data)
        sha = digest(data)
        checked(path.read_bytes(), sha, name)
        records[name] = {"bytes": len(data), "sha256": sha}

    for name, old_sha in previous.items():
        if name == "SPEEDO.po":
            save(name, disk)
        elif name in PANELS:
            source = PANELS[name]
            if catalog[source] == old_sha:
                raise ValueError(f"Expected the updated control panel for {name}")
            save(name, checked(committed(source), catalog[source], source))
        else:
            save(name, checked((args.previous / name).read_bytes(), old_sha, name))
            records[name]["unchanged_from"] = "1.4.1"

    sums = "".join(f"{record['sha256']}  {name}\n" for name, record in sorted(records.items()))
    save("SHA256SUMS.txt", sums.encode("ascii"))
    manifest = {"release": "Software 1.4.1a", "head_commit": head, "assets": records}
    (out / "RELEASE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"{out}  {len(records)} assets including checksums  {head}")


if __name__ == "__main__":
    main()
