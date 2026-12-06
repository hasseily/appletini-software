#!/usr/bin/env python3
"""Assemble the speed dashboard and make its boot disk.

    python tools/build.py

Writes build/speedo.bin (the SYS file, loaded at $2000) and
build/SPEEDO.po, a 140 KB ProDOS disk that boots straight into it.
Needs ACME: set ACME_EXE or put acme on PATH. PRODOS_MASTER overrides the
ProDOS 2.4.3 image that supplies the boot blocks and kernel.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPO = ROOT.parents[1]
BUILD = ROOT / "build"
sys.path.insert(0, str(HERE))

from prodos_disk import build_image, validate_image  # noqa: E402

MASTER = Path(os.environ.get(
    "PRODOS_MASTER", str(REPO / "demos/fatdog_magic/assets/ProDOS_2_4_3.po")))


def find_acme() -> str:
    for candidate in (os.environ.get("ACME_EXE"), shutil.which("acme"),
                      r"E:\Software\ACME\ACME.exe"):
        if candidate and Path(candidate).is_file():
            return candidate
    raise SystemExit("ACME not found: set ACME_EXE")


def main() -> int:
    if not MASTER.is_file():
        raise SystemExit(f"Missing ProDOS master: {MASTER}")
    BUILD.mkdir(exist_ok=True)
    binary = BUILD / "speedo.bin"
    subprocess.run([find_acme(), "-f", "plain", "-o", str(binary),
                    "-l", str(BUILD / "speedo.sym"), "speedo.a65"],
                   check=True, cwd=str(ROOT))
    program = binary.read_bytes()
    image = build_image(MASTER.read_bytes(), program, "SPEEDO.SYSTEM",
                        volume="SPEEDO")
    validate_image(image)
    disk = BUILD / "SPEEDO.po"
    disk.write_bytes(image)
    print(f"{binary.name}: {len(program)} bytes; wrote {disk}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
