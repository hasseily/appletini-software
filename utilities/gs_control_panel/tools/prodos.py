"""ProDOS volume access with subdirectories and extended (two-fork) files.

Reads and writes raw ProDOS-order images and 2IMG images. It is the small
part of ProDOS that the control panel build needs: find a file, read both
forks, delete a file and add a file to an existing directory.
"""
from pathlib import Path
import time

BLOCK = 512
ENTRY = 39
PER_BLOCK = 13


def _word(data, offset):
    return data[offset] | (data[offset + 1] << 8)


def _stamp(when=None):
    t = time.localtime(when)
    date = ((t.tm_year % 100) << 9) | (t.tm_mon << 5) | t.tm_mday
    return bytes((date & 255, date >> 8, t.tm_min, t.tm_hour))


class Volume:
    def __init__(self, path):
        self.path = Path(path)
        raw = bytearray(self.path.read_bytes())
        self.header = b""
        if raw[:4] == b"2IMG":
            offset = int.from_bytes(raw[24:28], "little")
            length = int.from_bytes(raw[28:32], "little") or len(raw) - offset
            self.header, self.tail = bytes(raw[:offset]), bytes(raw[offset + length:])
            raw = raw[offset:offset + length]
        else:
            self.tail = b""
        self.image = raw
        root = self.block(2)
        if root[4] >> 4 != 0xF:
            raise ValueError(f"{path}: not a ProDOS volume")
        self.bitmap_block = _word(root, 4 + 0x23)
        self.total_blocks = _word(root, 4 + 0x25)

    @classmethod
    def create(cls, path, name, blocks=1600, when=None):
        """Make an empty volume without boot code."""
        image = bytearray(blocks * BLOCK)
        for i in range(2, 6):
            image[i * BLOCK:i * BLOCK + 2] = (0 if i == 2 else i - 1).to_bytes(2, "little")
            image[i * BLOCK + 2:i * BLOCK + 4] = (0 if i == 5 else i + 1).to_bytes(2, "little")
        head = bytearray(ENTRY)
        head[0] = 0xF0 | len(name)
        head[1:1 + len(name)] = name.upper().encode("ascii")
        head[0x18:0x1C] = _stamp(when)
        head[0x1E] = 0xC3
        head[0x1F], head[0x20] = ENTRY, PER_BLOCK
        head[0x23:0x25] = (6).to_bytes(2, "little")
        head[0x25:0x27] = blocks.to_bytes(2, "little")
        image[2 * BLOCK + 4:2 * BLOCK + 4 + ENTRY] = head
        bitmap_blocks = (blocks + 4095) // 4096
        used = 6 + bitmap_blocks
        for b in range(blocks):
            if b >= used:
                image[6 * BLOCK + (b >> 3)] |= 0x80 >> (b & 7)
        Path(path).write_bytes(image)
        return cls(path)

    def save(self):
        self.path.write_bytes(self.header + bytes(self.image) + self.tail)

    # blocks -----------------------------------------------------------
    def block(self, number):
        return self.image[number * BLOCK:(number + 1) * BLOCK]

    def put(self, number, data):
        if len(data) > BLOCK:
            raise ValueError("block too long")
        self.image[number * BLOCK:(number + 1) * BLOCK] = bytes(data).ljust(BLOCK, b"\0")

    def _bit(self, number):
        return self.bitmap_block * BLOCK + (number >> 3), 0x80 >> (number & 7)

    def allocate(self):
        for number in range(self.total_blocks):
            index, mask = self._bit(number)
            if self.image[index] & mask:
                self.image[index] &= ~mask & 255
                self.put(number, b"")
                return number
        raise ValueError("volume full")

    def free(self, number):
        index, mask = self._bit(number)
        self.image[index] |= mask

    # directories ------------------------------------------------------
    def entries(self, key):
        """Yield (block, offset, entry bytes) of each slot, header excluded."""
        number, first = key, True
        while number:
            data = self.block(number)
            for i in range(PER_BLOCK):
                if not (first and i == 0):
                    offset = 4 + i * ENTRY
                    yield number, offset, data[offset:offset + ENTRY]
            first = False
            number = _word(data, 2)

    def lookup(self, key, name):
        for number, offset, entry in self.entries(key):
            if entry[0] >> 4 and entry[1:1 + (entry[0] & 15)] == name.upper().encode("ascii"):
                return number, offset, entry
        return None

    def directory(self, path):
        """Key block of a directory path such as 'SYSTEM/CDEVS'; '' is root."""
        key = 2
        for part in filter(None, path.strip("/").split("/")):
            found = self.lookup(key, part)
            if not found or found[2][0] >> 4 != 0xD:
                raise FileNotFoundError(path)
            key = _word(found[2], 0x11)
        return key

    def _count(self, key, delta):
        head = self.block(key)
        count = _word(head, 4 + 0x21) + delta
        head[4 + 0x21:4 + 0x23] = count.to_bytes(2, "little")
        self.put(key, head)

    # forks ------------------------------------------------------------
    def _read_fork(self, storage, key, eof):
        if storage == 1:
            data = bytes(self.block(key))
        else:
            def index(number):
                data = self.block(number)
                return [data[i] | (data[i + 256] << 8) for i in range(256)]
            lists = [index(key)] if storage == 2 else [
                index(n) if n else [0] * 256 for n in index(key)[:(eof + 131071) // 131072]]
            data = b"".join(bytes(self.block(n)) if n else bytes(BLOCK)
                            for numbers in lists for n in numbers)
        return data[:eof]

    def _write_fork(self, data):
        """Return (storage type, key block, blocks used)."""
        blocks = [data[i:i + BLOCK] for i in range(0, max(len(data), 1), BLOCK)]
        numbers = []
        for chunk in blocks:
            number = self.allocate()
            self.put(number, chunk)
            numbers.append(number)
        if len(numbers) == 1:
            return 1, numbers[0], 1

        def index_block(members):
            number = self.allocate()
            data = bytearray(BLOCK)
            for i, member in enumerate(members):
                data[i], data[i + 256] = member & 255, member >> 8
            self.put(number, data)
            return number
        if len(numbers) <= 256:
            return 2, index_block(numbers), len(numbers) + 1
        indexes = [index_block(numbers[i:i + 256]) for i in range(0, len(numbers), 256)]
        return 3, index_block(indexes), len(numbers) + len(indexes) + 1

    def _free_fork(self, storage, key):
        if storage >= 2:
            def members(number):
                data = self.block(number)
                return [n for n in (data[i] | (data[i + 256] << 8) for i in range(256)) if n]
            for member in members(key):
                if storage == 3:
                    for inner in members(member):
                        self.free(inner)
                self.free(member)
        self.free(key)

    # files ------------------------------------------------------------
    def read(self, path):
        """Return (data fork, resource fork, entry)."""
        folder, _, name = path.strip("/").rpartition("/")
        found = self.lookup(self.directory(folder), name)
        if not found:
            raise FileNotFoundError(path)
        entry = found[2]
        storage, key = entry[0] >> 4, _word(entry, 0x11)
        if storage != 5:
            eof = int.from_bytes(entry[0x15:0x18], "little")
            return self._read_fork(storage, key, eof), b"", bytes(entry)
        extended = self.block(key)
        forks = [self._read_fork(extended[o], _word(extended, o + 1),
                                 int.from_bytes(extended[o + 5:o + 8], "little"))
                 for o in (0, 256)]
        return forks[0], forks[1], bytes(entry)

    def delete(self, path):
        folder, _, name = path.strip("/").rpartition("/")
        key = self.directory(folder)
        found = self.lookup(key, name)
        if not found:
            return False
        number, offset, entry = found
        storage, file_key = entry[0] >> 4, _word(entry, 0x11)
        if storage == 5:
            extended = self.block(file_key)
            for o in (0, 256):
                self._free_fork(extended[o], _word(extended, o + 1))
            self.free(file_key)
        elif storage in (1, 2, 3):
            self._free_fork(storage, file_key)
        else:
            raise ValueError("cannot delete a directory")
        data = self.block(number)
        data[offset:offset + ENTRY] = bytes(ENTRY)
        self.put(number, data)
        self._count(key, -1)
        return True

    def write(self, path, data=b"", resource=None, file_type=0x06, aux=0, when=None):
        """Add or replace a file. A resource fork makes an extended file."""
        folder, _, name = path.strip("/").rpartition("/")
        if not 1 <= len(name) <= 15:
            raise ValueError("bad file name")
        # GS/OS keeps the letter case in the two version bytes.
        case = sum(0x4000 >> i for i, c in enumerate(name) if c.islower())
        name = name.upper()
        self.delete(path)
        key = self.directory(folder)
        slot = next(((n, o) for n, o, e in self.entries(key) if e[0] == 0), None)
        if slot is None:
            number = key
            while _word(self.block(number), 2):
                number = _word(self.block(number), 2)
            added = self.allocate()
            last = self.block(number)
            last[2:4] = added.to_bytes(2, "little")
            self.put(number, last)
            self.put(added, number.to_bytes(2, "little"))
            slot = (added, 4)
            # A subdirectory entry in the parent holds the block count and EOF.
            if key != 2:
                head = self.block(key)
                parent, index = _word(head, 4 + 0x23), head[4 + 0x25]
                data_block = self.block(parent)
                offset = 4 + (index - 1) * ENTRY
                used = _word(data_block, offset + 0x13) + 1
                data_block[offset + 0x13:offset + 0x15] = used.to_bytes(2, "little")
                data_block[offset + 0x15:offset + 0x18] = (used * BLOCK).to_bytes(3, "little")
                self.put(parent, data_block)
        if resource is None:
            storage, file_key, used = self._write_fork(data)
            eof = len(data)
        else:
            extended = bytearray(BLOCK)
            used = 1
            for offset, fork in ((0, data), (256, resource)):
                kind, fork_key, count = self._write_fork(fork)
                extended[offset] = kind
                extended[offset + 1:offset + 3] = fork_key.to_bytes(2, "little")
                extended[offset + 3:offset + 5] = count.to_bytes(2, "little")
                extended[offset + 5:offset + 8] = len(fork).to_bytes(3, "little")
                used += count
            file_key = self.allocate()
            self.put(file_key, extended)
            storage, eof = 5, BLOCK
        entry = bytearray(ENTRY)
        entry[0] = (storage << 4) | len(name)
        entry[1:1 + len(name)] = name.encode("ascii")
        entry[0x10] = file_type
        entry[0x11:0x13] = file_key.to_bytes(2, "little")
        entry[0x13:0x15] = used.to_bytes(2, "little")
        entry[0x15:0x18] = eof.to_bytes(3, "little")
        entry[0x18:0x1C] = _stamp(when)
        if case:
            entry[0x1C:0x1E] = (0x8000 | case).to_bytes(2, "little")
        entry[0x1E] = 0xE3
        entry[0x1F:0x21] = aux.to_bytes(2, "little")
        entry[0x21:0x25] = _stamp(when)
        entry[0x25:0x27] = key.to_bytes(2, "little")
        number, offset = slot
        block = self.block(number)
        block[offset:offset + ENTRY] = entry
        self.put(number, block)
        self._count(key, 1)

    def listing(self, path=""):
        return [(e[1:1 + (e[0] & 15)].decode("ascii"), e[0] >> 4, e[0x10])
                for _, _, e in self.entries(self.directory(path)) if e[0] >> 4]
