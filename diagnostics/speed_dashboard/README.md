# Speed dashboard

`SPEEDO.SYSTEM` measures how fast the CPU runs and whether each instruction
takes the number of cycles the data sheet gives. It runs on a 6502, 65C02
or 65816, with or without an accelerator, and needs no timer card.

Version 1.03 times both MHz and cycle counts with uninterrupted blocks.
Speedo reads the video signal at the edges of each timed block. The title
bar shows the version.

![Dashboard](docs/dashboard.png)
![Cycle counts](docs/cycles.png)

These screenshots show the 65C02 at 4x in `tools/sim.py`. Its CPU model
takes one cycle too many or too few for three instructions. Speedo marks
those rows in red.

## Run it

Boot `build/SPEEDO.po` (140 KB ProDOS disk), or copy `SPEEDO.SYSTEM` to any
ProDOS volume and start it. On a IIgs, press `C` to see the cycle table.
Allow about 30 seconds for a full pass, longer at high speeds or with a
clock. Speedo keeps updating the rows until you quit. After a
speed change, press Space and let a full pass finish before comparing
results.

| Key | Action |
| --- | --- |
| C | Switch between the dashboard and the cycle table |
| L | Write 1 to `$C074` (lock to 1 MHz); press again to write 0 |
| V | Switch between Super Hi-Res and text |
| Space | Start the pass again |
| Q or Esc | Quit to ProDOS |

The program starts in Super Hi-Res (320x200, AUX `$2000-$9FFF`, `$C1` at
`$C029`) on a machine that can show it: a IIgs, or a 128K //e with an
Appletini (slot 7 SmartPort ROM) or a VidHD (a slot ROM that starts
`24 EA 4C`). Any other machine starts in 40-column text, which has every
figure but not the large digits, the colours or the spread trace. On a
128K machine V switches between the two, so a card the program does not
know can still show Super Hi-Res. With 128K the program takes `/RAM` out
of the ProDOS device list at start; `/RAM` stays out until the next boot.

## What it shows

**Top line.** CPU type, the machine identified by its ROM, and the frame
rate. The table gives the ROM bytes behind each name. These values come
from AppleWin's ROMs. We haven't tested a clone.

| Name | ROM bytes | Runs as |
| --- | --- | --- |
| `II` | `$FBB3` = `$38` | II |
| `II+` | `$FBB3` = `$EA` | II+ |
| `II J+` | `$FBB3` = `$C9` | II+ |
| `PRAV 82` | `$FBB3` = `$EA`, `$FB09` = `$F0` | II+ |
| `PRAV 8M` | `$FBB3` = `$D0` | II+ |
| `BASE64A` | `$FBB3` = `$2C` | II+ |
| `//E` | `$FBB3` = `$06`, `$FBC0` = `$EA` | //e |
| `PRAV 8A` | the same, `$FB09` = `$A0` | //e |
| `//E ENH` | `$FBB3` = `$06`, `$FBC0` = `$E0` | //e enhanced |
| `TK3000` | the same, `TK` at `$FF0A` | //e enhanced |
| `//C` | `$FBB3` = `$06`, `$FBC0` = `$00` | //c |
| `IIGS` | //e enhanced bytes, and `$FE1F` clears carry | IIgs |
| `UNKNOWN` | any other `$FBB3` | II+ |

A machine that runs as a II or II+ gets text only: the program takes it
to have no auxiliary memory.

**`1MHZ ON`.** Shown at the right of the top line after L writes 1 to the
TransWarp speed register at `$C074`. If the big figure then stays above
1 MHz, the write had no effect: the *Ignore $C074* setting is on.

**Big figure.** Speed of a mixed loop (zero page, absolute, indexed, stack,
subroutine call) in MHz, and as a multiple of the stock machine. The gauge
below it doubles every 36 pixels, from 1 to 256 MHz. In Super Hi-Res the
figure takes the colour of the highest gauge range it reaches.

**Multiplier.** On a IIgs, X1.00 means 2.58 MHz. A physical 60 Hz IIgs
in Fast mode with vTW off measured that speed on the mixed loop. Speedo
uses the same reference on a 50 Hz IIgs. At 2.84 MHz it shows X1.10,
and at 146.65 MHz it shows X56.84.

The ROM identifies the host. Other machines, including a //e with a
65816, use the stock Apple II rate for their video standard. This choice
affects only the multiplier beside the headline. The MHz figures, cycle
check and ENVIRONMENT keep their own measurements.

**Spread.** A 16-cycle loop that reads the frame signal is counted in each
of 39 frames. A frame in which the CPU loses time gets fewer passes. The
figure is the widest gap between two frames, as a percentage of the mean.
The trace on the right has one mark for each frame; one line is 0.05 %. A
steady speed gives 0.000 % and a flat line.

**Workloads.** Each row runs one kind of code and gives its speed in MHz.
All rows read the same on a machine where every cycle takes the same time.
Where they differ, the row names what is fast or slow.

| Row | Code |
| --- | --- |
| REGISTERS | Two-cycle instructions with no data access |
| ZERO PAGE | Loads, adds, stores and increments in zero page |
| STACK | `PHA`/`PLA`, `PHP`/`PLP`, `JSR`/`RTS` |
| READ 256B | Indexed reads from one page |
| READ 4K | `(zp),Y` reads that walk 4 KB, more than a small cache holds |
| WRITE 4K | The same walk with stores |
| COPY 256B | `LDA abs,X` / `STA abs,X` over one page |
| READ ROM | Indexed reads at `$F800` |
| COPY 16BIT | 65816 native mode, 16-bit accumulator |
| MVN | 65816 block move, 16 bytes at a time |
| SCREEN WR | Stores to memory the display shows (the title bar) |
| `$C000` READ | Microseconds for one read of the keyboard port |

That row is a time, not a speed. It includes the loop's own ten cycles
for every 32 reads, so a stock machine shows 4.22 where the read alone
takes 3.92.

**`$C019 WAIT`.** Estimated extra time for each read of the frame signal,
in microseconds. Speedo uses the separate spread loop. It divides elapsed
time by the number of reads and accounts for the time to run the loop
and record each frame. The estimate assumes the loop runs at the headline
speed. A stock machine shows about zero. This number does not enter the
MHz calculation.

**`ENVIRONMENT`.** Needs a No-Slot Clock; without one it reads `X-.--`. Every
other figure is timed by the frame signal, so a machine that runs all of
itself fast, such as an emulator at full speed, still reads 1 MHz. The
clock does not speed up. The program counts the frames in four seconds of
the clock and divides by the frame rate: X1.00 is real time, X3.00 is a
machine that runs three times too fast. The figure has six columns: two
decimals up to 999.99, one up to 9999.9, none above. A count that fails
keeps the last figure. If the clock stops answering the figure goes back
to `X-.--`, and each pass looks for the clock again.

**Cycle check.** The second screen lists up to 42 instructions with the
cycle count the data sheet gives for the CPU found (`WANT`) and the count
measured (`GOT`). A count within 0.12 of the data sheet is green; any other
is red with a `!`. The bottom line gives the number that match and the
largest difference.

The unit is half the time of a `NOP`. At a cycle-exact speed that is one
CPU cycle and every row is green. In TURBO, where the accelerator merges or
skips cycles, the counts show how many steps each instruction took compared
with a `NOP`; red rows are expected there.

Rows marked `N:` run in 65816 native mode. `N:16` rows include a `REP` and
a `SEP` (3 cycles each) around the 16-bit instruction. `MVN 1 BYTE`
includes the three instructions that load the count.

## How it measures

The only clock is the frame signal at `$C019`. One frame is 17,030 cycles
of the 1 MHz bus clock at 60 Hz and 20,280 at 50 Hz, whatever the CPU
speed. Speedo tells the two apart by the ratio of display time to
blanking time, so it needs no slow mode to find the frame rate.

### Headline and workload MHz

The headline measures a mixed loop. Each workload measures its own loop.
The MHz figure tells you how fast a CPU with the data sheet's instruction
timings would have to run to finish the same work in the same time.

1. Speedo starts at the beginning of the longer phase of `$C019` and
   finds how many passes fit before the next transition.
2. It repeats the search for the same transition four frames later for
   the headline, or two frames later for a workload. A timed block makes
   no intermediate video reads. The short trial that chooses the search
   range does not contribute to the score.
3. Speedo subtracts the two counts. The difference covers whole frames,
   so the fixed cost of starting and finishing a block cancels. It counts
   the extra cycles each time the loop counter crosses a 256-pass boundary.
4. It divides those reference cycles by the elapsed time in microseconds.
   The stock clocks are 1.020484 MHz at 60 Hz and 1.015657 MHz at 50 Hz.

A single read of `$C019` cannot identify a frame. Speedo uses the first
count and the frame rate to predict where the later transition will fall.
It checks both sides of that range and checks the first transition again
at the end. If the checks fail, it discards the sample. A lost video
signal ends the pass.

The two 4 KB tests start with Y at zero. Every 32 passes, the index
wraps and the test steps to the next page. The screen test selects the text or
Super Hi-Res buffer after display detection.

### Cycle check

Periodic bus delays can make a short loop and a long loop encounter very
different waits when they poll `$C019`. Version 1.03 uses the longer phase
of bit 7 as a time limit. Speedo measures both phases first, so either
polarity works at 50 or 60 Hz.

1. A short trial polls between groups of eight passes to choose a starting
   count. Only the later trials contribute to the result.
2. On each new frame, Speedo waits for the start of the long phase, runs
   one uninterrupted block, then reads `$C019` once to see if it finished
   in time.
3. Speedo raises the count by up to a quarter until it misses the edge,
   then halves the gap until one pass separates the two counts. It checks
   the next count on three fresh frames. If any succeeds, it tries one
   more pass. It stops the check if the edge stays unstable.
4. Speedo takes the midpoint between the last count that fit and the first
   that missed. It subtracts the empty loop's time per pass and uses eight
   `NOP`s as a 16-cycle reference. On fast CPUs all rows run the same
   number of groups to keep the counters in range.

The search never uses `WANT`. Speedo compares the result to the CPU's
table only after measuring it. The tolerance remains 0.12 cycles.

### Limits

- A delay at a video edge can shift the measured count. Changes in CPU
  speed or memory access time can also affect a result. Give each setting
  a full pass. On a fast CPU Speedo groups passes to keep the counters in
  range. It uses the same grouping for both measurements of a row.
- Spread cannot show less than one pass of its loop: 0.09 % of a frame at
  1 MHz, and less at higher speeds, down to one bus cycle (0.006 %) where
  each `$C019` read waits for the 1 MHz bus. A gap of one pass reads 0.000.
- `ENVIRONMENT` is good to about 1 %. The first tick of the clock must
  come within 262,144 frames, so the program can follow a machine up to
  about 4,000 times real time. A clock that still gives a valid time but
  never ticks holds the program for that long. The program looks for the clock under
  each slot ROM and under the internal ROM at `$C300`; it does not read a
  Thunderclock, the IIgs clock or the ProDOS clock, which has no seconds.
  The Appletini passes its clock to the Apple about once a second, and a
  little late each time, so the figure can read 1.01 there.
- Above about 450 MHz the first wait for a frame can time out. The program
  then doubles its time-out, so one row or one pass may fail before the
  figures settle. The py65 dashboard tests cover up to 8x.
  Figures of 1000 or more lose decimals to stay in six columns.
- With no steady frame signal (a stock II or II+) the program says so and
  waits.
- An accelerator's cache places code and data by address. Where a loop's
  code and its data share a place, the row reads low for that reason
  alone. The loops are placed to avoid this on the Appletini's two
  caches, and the source pins their addresses; another accelerator may
  still show it.
- Interrupts stay off while it runs.

## Build

```sh
python tools/build.py
```

Needs Python 3 and ACME (`ACME_EXE` or `acme` on `PATH`). It writes
`build/speedo.bin` and `build/SPEEDO.po`. `PRODOS_MASTER` overrides the
ProDOS 2.4.3 image, by default
`demos/fatdog_magic/assets/ProDOS_2_4_3.po`. `tools/make_digits.py` draws the big digits into
`assets/bigdigits.bin`. `tools/make_font.py` rebuilds
`assets/font7x8.bin` from the demo launcher's font and adds `$ # % *`.

## Checks

After building, run the Python tests with py65 and the core tests with
Verilator under Linux or WSL.

```sh
python tools/test_sim.py
python tools/test_cycle_edge.py
python tools/test_speed_edge.py
sh tools/rtl_test.sh 65816 1
sh tools/rtl_test.sh 65c02 1
sh tools/rtl_test.sh 65c02 0
SPEEDO_HANDOFF=0 sh tools/rtl_test.sh 65816 1 75000000 C 400000
```

`test_cycle_edge.py` runs the assembled cycle check with periodic bus
delays at 60 Hz and with reversed bit 7 polarity at 50 Hz. It adds one
cycle to each `LDA #` in RAM in the 50 Hz run and checks that Speedo
flags it. It also checks the timeout at both stuck video levels and runs
a grouped trial at 16x.

`test_speed_edge.py` checks the MHz readings with periodic delays at both
frame rates. It checks the IIgs and //e multipliers, counts at 256-pass
boundaries, a 24x headline, writes to all 16 pages of the 4 KB block,
a speed change during a trial and a lost video signal.

`test_sim.py` first checks the display choice: Super Hi-Res with the
Appletini ROM in slot 7, text without it. It then checks `ENVIRONMENT`:
the figure's formats, and a clock that stops answering and comes back.
Last it runs three full passes: 1x in Super Hi-Res; 1x in text at 50 Hz
with no clock; and 8x with every `$C019` read held for 20 CPU cycles and
the frames at three times the clock. The speed checks allow 0.5 % plus
0.006 MHz for rounding. The test expects only three cycle mismatches
because py65 differs by one cycle on `BRA`, `ASL abs,X` and decimal `ADC`.

`rtl_test.sh` builds a core from an `appletini-one` checkout beside this
repository (`APPLETINI_ONE` overrides the path) and prints the text screen.
The optional `SPEEDO_HANDOFF` setting models a 2.8 MHz CPU with 25 of
each 152 bus slots unavailable for video reads. Values 0 through 151 set
the starting offset. Only the test harness knows that pattern.

With the cores at `5abccfd`, the 65816 model ran at 2.837 MHz. In the
earlier 1.03 build the 11 workload rows ranged from 2.62 to 2.94 MHz.
With the new timing method all 11 read 2.84 MHz. With the 1 MHz lock
they all read 1.02 MHz. Each result held across 13 starting offsets for
the periodic waits.

The same harness also checks instruction timing.

| Core | 1.02 matches | 1.03 matches | 1.03 worst error in cycles |
| --- | --- | --- | --- |
| 65816, 1x | 42/42 | 42/42 | 0.06 |
| 65816, periodic waits | 1/42 | 42/42 | 0.02 |
| 65C02, 1x | 27/27 | 27/27 | 0.03 |
| 65C02, periodic waits | 1/27 | 27/27 | 0.01 |
| 65C02, TURBO with both operands available | 8/27 | 8/27 | 6.01 |

The harness runs the CPU core with memory and a video signal. It omits the
card's cache and video path. TURBO changes the time of instructions, so
its differences still show up.

The disk also booted on a ROM 01 IIgs in GSSquared. The emulator read
2.60 MHz (X1.01) in text and Super Hi-Res. The cycle screen scored 42/42
with a worst error of 0.03 cycles. Run the disk on the target
hardware to check its timing.

`tools/a2sim.py` is the //e model from `demos/appletini_bosconian`.
`tools/prodos_disk.py` is the disk packer from
`appletini-one/software/net_transport_checkpoint`.
