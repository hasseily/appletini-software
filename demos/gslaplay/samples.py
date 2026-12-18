"""Read specific GSLA data forks from the supplied ProDOS odds.po, read-only."""
from hashlib import sha256
from pathlib import Path

from gsla import check, frames

SOURCE = "1d46ab8991273ece3bcb5983a24a04b7905fb33bdefff7a278b07eadb62c5020"
SAMPLES = {
    "WATER.GSLA": "PLAY/TEST/WATER.GSLA",
    "GOTTHIS.GSLA": "PLAY/TEST/GOTTHIS.GSLA",
    "RING.0": "GSLA/A6920EEBC44.0",
    "RING.1": "GSLA/A6920EEBC44.1",
    "VORTEX.0": "PLAY/Z6B1B52..0.GSLA",
    "VORTEX.1": "PLAY/Z6B1B52..1.GSLA",
}


def extract(path):
    disk = Path(path).read_bytes()
    check(sha256(disk).hexdigest() == SOURCE, "expected original odds.po")

    def block(n):
        return disk[n*512:(n+1)*512]

    def pointers(key):
        index = block(key)
        return [lo + 256*hi for lo, hi in zip(index, index[256:])]

    def lookup(directory, part):
        while directory:
            raw = block(directory)
            for i in range(13):
                e = raw[4+39*i:4+39*(i+1)]
                if e[0] >> 4 in (1, 2, 3, 13) and e[1:1+(e[0]&15)] == part.encode():
                    return e[0] >> 4, int.from_bytes(e[17:19], "little"), int.from_bytes(e[21:24], "little")
            directory = int.from_bytes(raw[2:4], "little")
        raise KeyError(part)

    for name, source in SAMPLES.items():
        key = 2
        for part in source.split("/"):
            storage, key, size = lookup(key, part)
        blocks = [key]
        for _ in range(storage-1):
            blocks = [p for n in blocks if n for p in pointers(n)]
        data = b"".join(block(n) if n else bytes(512) for n in blocks)[:size]
        count = sum(1 for _ in frames(data))
        print(f"{source} -> {name}  {count} frames  {sha256(data).hexdigest()}")
        yield name, data
