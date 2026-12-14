#!/usr/bin/env python3
"""Assemble BenchmarkeD and build or check a clean, bootable ProDOS HDV."""

import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile

from tools import prodos_disk

HERE = Path(__file__).resolve().parent
MASTER = HERE / "assets/ProDOS_2_4_3.po"
MASTER_SHA256 = "398d333cb2ab92df9f8bb2cf64b946f2567116910eb8359cf4bdee5d4194f0fa"
SYSTEM = "BEMARKED.SYSTEM"
HDV = "BENCHTINI.hdv"
BLOCKS = 65535


def assemble(stage):
    exe = stage / SYSTEM
    obj = stage / "bench.o"
    for tool in ("ca65", "ld65"):
        if not shutil.which(tool):
            raise SystemExit(f"Install cc65 and put {tool} on PATH.")
    subprocess.run(["ca65", "bench.s", "-o", obj], cwd=HERE, check=True)
    subprocess.run(["ld65", "-C", "sys.cfg", obj, "-o", exe], cwd=HERE, check=True)
    return exe.read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="rebuild in memory and compare both outputs without writing them")
    parser.add_argument("--out", type=Path, default=HERE, help="output directory")
    args = parser.parse_args()
    master = MASTER.read_bytes()
    if hashlib.sha256(master).hexdigest() != MASTER_SHA256:
        raise SystemExit("Unexpected ProDOS 2.4.3 master.")
    with tempfile.TemporaryDirectory(prefix="benchtini-") as tmp:
        program = assemble(Path(tmp))
    image = prodos_disk.build_image(master, program, SYSTEM, total=BLOCKS, volume="BENCHTINI")
    expected = {"PRODOS": prodos_disk.read_root_files(master)["PRODOS"], SYSTEM: program}
    if (len(image) != BLOCKS * 512 or image[:1024] != master[:1024]
            or prodos_disk.read_root_files(image) != expected):
        raise SystemExit("Boot image verification failed.")

    dest = args.out / HDV
    if not args.check:
        args.out.mkdir(parents=True, exist_ok=True)
        if dest.exists() and dest.read_bytes() != image:
            # Keep any test files on a previously used volume.
            names = [prodos_disk.entry_name(e)
                     for _, e in prodos_disk.root_entries(dest.read_bytes())]
            if names != list(expected):
                raise SystemExit(f"{dest} contains other files. Choose a clean directory with --out.")
    for name, data in ((SYSTEM, program), (HDV, image)):
        path = args.out / name
        if args.check:
            if not path.is_file() or path.read_bytes() != data:
                raise SystemExit(f"{path} does not match a clean build.")
        elif not path.exists() or path.read_bytes() != data:
            path.write_bytes(data)
        print(f"{hashlib.sha256(data).hexdigest()}  {name}")


if __name__ == "__main__":
    main()
