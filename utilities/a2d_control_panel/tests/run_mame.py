"""Run the Appletini accessory on a private copy of a stock DeskTop disk."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "gs_control_panel" / "tools"))
from prodos import Volume

FOLDER = "Apple.Menu/Control.Panels"
NAME = "Appletini"


def install(image, destination):
    data, resource, entry = Volume(ROOT / "dist" / "AppletiniA2D.po").read(NAME)
    if resource or entry[0x10] != 0xF1 or entry[0x1F:0x21] != b"\x42\x06":
        raise ValueError("Expected a ProDOS $F1/$0642 desk accessory")
    if data != (ROOT / "build" / "Appletini.da").read_bytes():
        raise ValueError("The distribution disk and the assembled DA differ")
    shutil.copyfile(image, destination)
    volume = Volume(destination)
    if volume.lookup(volume.directory(FOLDER), NAME):
        raise ValueError("Use a stock DeskTop image without Appletini")
    target = FOLDER + "/" + NAME
    volume.write(target, data, file_type=0xF1, aux=0x0642)
    volume.save()
    check, _, info = Volume(destination).read(target)
    if check != data or info[0x10] != entry[0x10] or info[0x1F:0x21] != entry[0x1F:0x21]:
        raise ValueError("Failed to install the accessory on the test disk")
    print(f"Installed {len(data)} bytes in {destination}", flush=True)


def symbols(a2d, module, *names):
    """Read the same ca65 addresses as DeskTop's bin/mametest."""
    listing = (a2d / "out" / (module + ".list")).read_text(encoding="latin-1")
    result = []
    for name in names:
        match = re.search(r"^([0-9a-fA-F]+)\s+\d+\s+" + name + ":", listing, re.M)
        if not match:
            raise ValueError(f"Missing {name} in {module}.list. Rebuild DeskTop first.")
        result.append(f"{name}={match[1]}")
    return " ".join(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--a2d", type=Path, required=True, help="DeskTop checkout with listing files")
    parser.add_argument("--image", type=Path, required=True, help="Matching English 800K 2MG image")
    parser.add_argument("--mame", type=Path, required=True, help="MAME executable")
    parser.add_argument("--rompath", type=Path, help="ROM directory (default: roms beside MAME)")
    args = parser.parse_args()
    a2d = args.a2d.resolve()
    mame = args.mame.resolve()
    roms = args.rompath.resolve() if args.rompath else mame.parent / "roms"
    script = ROOT / "tests" / "appletini.lua"
    env = dict(os.environ, BASEDIR=a2d.as_posix(), lang="en",
               LUA_PATH=(a2d / "tests/lib/?.lua").as_posix(), LUA_SCRIPT=script.as_posix(),
               WAITFORDESKTOP="true", CHECKAUXMEMORY="true", TEST_NAME="*",
               SKIP_COUNT="0", RUN_COUNT="",
               DESKTOP_SYMBOLS=symbols(a2d, "desktop", "TestInterceptSystemTask",
                                       "selected_icon_count", "selected_icon_list",
                                       "icon_entries", "current_window"),
               DISKCOPY_SYMBOLS=symbols(a2d, "disk_copy", "TestInterceptSystemTask"),
               SELECTOR_SYMBOLS=symbols(a2d, "selector", "TestInterceptSystemTask", "current_window"))

    work = Path(tempfile.mkdtemp(prefix="mame-", dir=ROOT / "build"))
    disk = work / "test.2mg"
    install(args.image, disk)
    (work / "cfg").mkdir()
    shutil.copyfile(a2d / "tests/cfg/apple2ee.cfg", work / "cfg/apple2ee.cfg")
    # Leave slot 7 free and omit the default Mockingboard and its speech ROM.
    command = [mame, "apple2ee", "-sl4", "", "-sl5", "cffa2", "-sl6", "", "-sl7", "", "-hard1", disk,
               "-rompath", roms, "-skip_gameinfo", "-nosamples", "-window", "-nomax",
               "-resolution", "560x384", "-nounevenstretch", "-nosnapbilinear", "-mouse",
               "-snapsize", "560x384", "-video", "none", "-sound", "none",
               "-nothrottle", "-nosleep", "-seconds_to_run", "600", "-autoboot_script", script]
    if (mame.parent / "plugins").is_dir():
        command += ["-pluginspath", mame.parent / "plugins"]
    result = subprocess.run(command, cwd=work, env=env, timeout=180, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, errors="replace")
    print(result.stdout)
    if result.returncode or "PASS Appletini" not in result.stdout:
        raise SystemExit("MAME did not finish the Appletini tests")
    print(f"Screenshots in {work / 'snap' / 'apple2ee'}")


if __name__ == "__main__":
    main()
