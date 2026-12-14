# BenchmarkeD for Appletini

[Bootable BENCHTINI.hdv](BENCHTINI.hdv) · [ProDOS program](BEMARKED.SYSTEM)

Use a writable copy of the disk as SmartPort unit 1 in slot 7 on an
80-column Apple IIe. Boot ProDOS 8 at the speed you want to measure.
Turn off vTW to test the motherboard CPU.

This version uses Appletini's ARM microsecond counter. It needs the
slot 7 SmartPort ROM with the AMEM v1 status call. It runs without a
Brutal Timer. On a machine without Appletini it reports “Slot 7 Appletini
clock unavailable” and exits before the menu.

## Tests

| Key | Test |
| --- | --- |
| 1 | Create or overwrite the six test files after a Y/N prompt. Write in 32 KiB requests. |
| 2 | Read the files with the current request size. The default is 32 KiB. |
| 3 | Scan the current volume through ProDOS READ_BLOCK, one block per call. |
| 4 | Scan the same slot 7 volume through its ProDOS driver entry, skipping the MLI during the timed reads. |
| 5 | Set the file read request size from 512 bytes to 32 KiB. |
| Q | Return to ProDOS. |

**Option 1 replaces files.** It uses about 31.5 MiB and targets File512K,
File1M, File2M, File4M, File8M and File16M in the current directory.
It checks for BIN type and auxiliary type `$BDBD` before replacing an
existing file. Press N to leave the files alone. Esc or Ctrl-C cancels
between transfers. A cancelled write may leave the current file missing.
Run option 1 again to recreate it. File16M contains 16,776,704 bytes,
the largest whole number of blocks below the ProDOS file size limit.

Compare file reads at the **same request size**. Earlier builds start at
512 bytes. Choose **5**, then **7**, then **2** to run a 32 KiB read on
those disks. Choose **5**, then **1**, then **2** to repeat a 512-byte test.

With 512-byte requests, ProDOS 2.4.3 reads into the file buffer and copies
the bytes to the program. Larger requests let the driver fill most of the
program buffer directly. ProDOS still copies file writes through its own
buffer. Option 5 affects only reads. Use option 4 to measure block reads
without the file operations.

Options 3 and 4 work on a fresh disk. Both use the volume header's block
count, 65,535 on the supplied image. Option 4 checks for cancellation
every 256 blocks. For a useful comparison, run both on the same data.
Appletini's native IIe fast path groups equal byte values, so empty blocks
can read faster than blocks filled by option 1. Note the firmware,
medium, cache state and CPU setting when comparing runs.

## Timing

The program checks the slot marker and calls SmartPort STATUS for unit 0
with selector `$80`. It reads bytes 16–19 of the 32-byte AMEM v1 reply.
The counter wraps every 71.6 minutes. A single test must take less time
than that. The rate in KiB/s is the whole part of the block count times
500,000 divided by elapsed microseconds. The file write timer includes
OPEN, allocation, WRITE and CLOSE. It excludes deletion and CREATE.

## Build and verify

Install Python 3 and put ca65 and ld65 from cc65 on PATH. From this
directory run

```sh
python build.py --check
python build.py --out build
```

The first command compares both supplied files against a fresh build.
The second writes a new pair to `build/`. Without options the script
writes here. Keep test data on a separate disk copy.

Edit `bench.s` for the menu, `blocks.inc` for the two block scans,
`fileio.inc` for file transfers and `clock.inc` for timing and rates.
The linker loads the program at `$2000`. All build inputs are local.

## Origin and validation

Brutal Deluxe Software holds the original copyright. This adaptation
uses [8enchmarkeD.s](https://github.com/antoinevignau/source/blob/ba7d18225ef95383afe153c6434836a9c2b25b9d/BenchmarkeD/8enchmarkeD.s)
from BenchmarkeD 8-bit v2, dated 30 March 2026. The initial ca65
conversion reproduced the [upstream SYS](https://github.com/antoinevignau/source/blob/ba7d18225ef95383afe153c6434836a9c2b25b9d/BenchmarkeD/BemarkeD.System)
byte for byte before the timer, file handling and block tests changed.
The build uses the same ProDOS 2.4.3 master as Fatdog Magic and the
ProDOS disk builder from SPEEDO in this repository.

GSSquared on an enhanced IIe with Appletini completed both scans, two
write passes and reads at all seven sizes. A separate test preserved an
unrelated same-name file. With an ordinary disk controller it reported
the missing clock and left the disk unchanged. These are emulator checks.
