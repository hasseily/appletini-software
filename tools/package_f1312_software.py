#!/usr/bin/env python3
"""Package Software 1.3.12 from the checked-in disks and verified 1.3.11 assets.

From the repository root, download the inputs once with GitHub CLI.
    gh release download 1.3.11 --repo hasseily/appletini-software --dir releases/1.3.11
    python tools/package_f1312_software.py
"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'libtini/tools'))
sys.path.insert(0, str(ROOT / 'demos/bilestoad/tools'))
import disk
import prodos

# Published 1.3.11 SHA-256 digests for the unchanged downloads.
RETAINED = {
    'Appletini-Bosconian.hdv': '61506ba6677223bbfd3c75f8a8ee94efdcad32108602c83d632b36981f0b34ab',
    'Appletini-Invasion.hdv': '1dd05c01042c55ecf61e9385fab79e3d8418f829f8bd03287a4af74e57469339',
    'Bilestoad.po': '05b9a4632cd97d3e38f564aab69ae34ce08cbbec358c0268a384dae6436eb176',
    'DOOM-GS.hdv': 'cfa0a51729b63b297c440fe7e9203b5313438a54931e75887cfa4fe2b6a34885',
    'DOOM-Music.hdv': '840fd37c6bffca4375b8463462e413b87f539dc51b21a13675d44fa8be59b9d4',
    'FATDOG-Magic.po': '304f1dad347fe3dda0c2421ffdda5fdca405e70d1063d124de506b3720937f5d',
    'libtini-sdk.zip': 'f35f8095a10f45b6cba6bf895ee3982ef1fff85e5f97ff0ddb7e0f67977f63a6',
    'libtini-source.zip': '2e60c4595a0e8de672b1369106485829e84ff8617ac614e6d00e52a921bbc477',
    'ONEWWW.po': '108c8ab907d24769b2695dd2b9b7ade11fc1143c6c7d3aaf90a273faa4f95a0b',
    'Pinball-Construction-Set.hdv': '11565306fa5d3279f49be4d31e86c1b24b72ac5d40e41d8c3f3ac6ac03717b2e',
    'Rising-Sun.hdv': '80137f3a58a5ccc95ad2b5a62c803d8bfb4511eced4c8c77f25a69cc86a8c339',
    'SPEEDO.po': '68e711ce52946bbe2b47e872285fa31ac691dc349ea018107ee99ae89badcf47',
    'STARFALL.po': 'd23e23c09b435cede5dc087333361a755f52d77d27340293eee11026d55846e9',
    'TINIBROWSER.po': 'fb682093707d5b2ab359d959456e15133eb23a65732e59be2750c273aa096d9f',
    'TINIBROWSER.zip': '506e161b85435a46a1997a5ead062c35675b798c39bd0553d7dec2e8747f6d19',
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked(data, expected, name):
    if digest(data) != expected:
        raise ValueError(f'Unexpected SHA-256 for {name}')
    return data


def network_disk(showcase):
    # Keep the same server and image viewer on both disks.
    server = prodos.read_file(showcase, 'A2WEBSRV.SYSTEM')
    viewer = prodos.read_file(showcase, 'A2IMG.SYSTEM')
    master = (ROOT / 'demos/fatdog_magic/assets/ProDOS_2_4_3.po').read_bytes()
    lock = json.loads((ROOT / 'libtini/tools/prodos-input.json').read_text())
    checked(master, lock['sha256'], 'ProDOS master')
    image = disk.build_image(master, server, 'A2WEBSRV.SYSTEM', volume='NETWORK',
                             files=[('A2IMG.SYSTEM', viewer, 0xff, 0x2000)],
                             max_program_bytes=0x9f00)
    files = disk.read_root_files(image)
    if files['A2WEBSRV.SYSTEM'] != server or files['A2IMG.SYSTEM'] != viewer:
        raise ValueError('Network disk readback failed')
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous', type=Path, default=ROOT / 'releases/1.3.11')
    parser.add_argument('--output', type=Path, default=ROOT / 'releases/1.3.12')
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    catalog = {}
    for line in (ROOT / 'SHA256SUMS').read_text().splitlines():
        if line and not line.startswith('#'):
            sha, path = line.split(None, 1)
            catalog[path] = sha

    records = {}

    def save(name, data):
        path = out / name
        path.write_bytes(data)
        checked(path.read_bytes(), digest(data), name)
        records[name] = {'bytes': len(data), 'sha256': digest(data)}

    for name, sha in RETAINED.items():
        save(name, checked((args.previous / name).read_bytes(), sha, name))
        records[name]['unchanged_from'] = '1.3.11'
    for path in ('demos/gslaplay/GSLA.hdv', 'diagnostics/benchmarked/BENCHTINI.hdv'):
        save(Path(path).name, checked((ROOT / path).read_bytes(), catalog[path], path))

    path = 'demos/appletini_demos/Appletini_Demos.zip'
    checked((ROOT / path).read_bytes(), catalog[path], path)
    with zipfile.ZipFile(ROOT / path) as archive:
        sha, name = archive.read('SHA256SUMS.txt').decode().split()
        if name != 'Appletini_Demos.po':
            raise ValueError('Unexpected showcase image name')
        save('Appletini-Demos.po', checked(archive.read(name), sha, name))
    save('Appletini-Network-Apps.po', network_disk(out / 'Appletini-Demos.po'))

    checksums = ''.join(f"{record['sha256']}  {name}\n"
                        for name, record in sorted(records.items()))
    save('SHA256SUMS.txt', checksums.encode('ascii'))
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    manifest = {'release': 'Software 1.3.12', 'head_commit': head, 'assets': records}
    (out / 'RELEASE_MANIFEST.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'{out}  {len(records)} assets including checksums  {head}')


if __name__ == '__main__':
    main()
