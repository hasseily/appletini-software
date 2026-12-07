# Speed dashboard

`SPEEDO.SYSTEM` measures how fast the CPU runs and whether each instruction
takes the number of cycles the data sheet gives. It runs on a 6502, 65C02
or 65816, with or without an accelerator, and needs no timer card.

This is version 1.02. The title bar shows the version at the right; it is
`s_version` in `speedo.a65`.

![Dashboard](docs/dashboard.png)
![Cycle counts](docs/cycles.png)

The pictures come from the simulator (`tools/sim.py`), not from a card.
Its 65C02 model is one cycle off for three instructions (see Checks), hence
the three red rows.

## Run it

Boot `build/SPEEDO.po` (140 KB ProDOS disk), or copy `SPEEDO.SYSTEM` to any
ProDOS volume and start it. It measures in a loop; one pass takes about 20
seconds at any CPU speed, and about 5 more where it finds a clock.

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

**Top line.** CPU type, the machine the ROM names (an accelerated machine
always shows the Enhanced //e ROM), and the frame rate. The table gives the
ROM bytes behind each name. They are the bytes of the ROMs AppleWin
carries; no clone has run the program.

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

**`$C019 WAIT`.** How long the machine holds a read of the frame signal
beyond its four CPU cycles, in microseconds. A stock machine shows about
0. An accelerator that makes the read wait for the 1 MHz bus shows that
wait. The speed rows do not include it (see below).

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
speed. The program tells the two apart by the ratio of display time to
blanking time, so it needs no slow mode to find the frame rate.

A test body runs R times, then one read of `$C019` looks for a frame edge.
The program counts these chunks over a number of frames. It first sets R so
that a chunk lasts about 1/64 of a frame.

- A speed row makes two runs of 12 frames, one with R passes in a chunk and
  one with 2R. The time of a chunk differs between them by R passes and
  nothing else, so the loop around a chunk and its `$C019` read drop out,
  however long an accelerator holds that read. The row divides the
  data-sheet cycles of R passes by that time. The stock clock is taken as
  1.020484 MHz at 60 Hz and 1.015657 MHz at 50 Hz. The headline uses 32
  frames for each run and also gives the `$C019` wait.
- A cycle count is the time of eight copies of the instruction, less the
  time of the empty loop, divided by the same figure for eight `NOP`s. All
  three use the same R, so the cost of the loop and the poll drops out.

Limits:

- Speed rows are good to about 0.3 %, or one digit of the two decimals
  shown if that is more. `$C019 WAIT` is good to about 0.3 microseconds.
- Cycle counts are good to about 0.05 of a cycle. An accelerator that makes
  a `$C019` read wait for the 1 MHz bus can add up to 0.08 to the longest
  rows (`JSR RTS`, `JSL RTL`, `N:D=1 LDA`).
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
  figures settle. This is untested above 8x: the simulator is too slow.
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

None of these runs on a card.

```sh
python tools/test_sim.py                 # py65 //e model
sh tools/rtl_test.sh 65816 1             # Appletini 65816 core, Verilator
sh tools/rtl_test.sh 65c02 1             # Appletini 65C02 core
sh tools/rtl_test.sh 65c02 0             # 65C02 core in TURBO mode
```

`test_sim.py` first checks the display choice: Super Hi-Res with the
Appletini ROM in slot 7, text without it. It then checks `ENVIRONMENT`:
the figure's formats, and a clock that stops answering and comes back.
Last it runs three full passes: 1x in Super Hi-Res; 1x in text at 50 Hz
with no clock; and 8x with every `$C019` read held for 20 CPU cycles and
the frames at three times the clock. Every speed row
must read the model's speed within 0.5 %, held read or not. py65 is one
cycle off the 65C02 data sheet for `BRA`, `ASL abs,X` and decimal `ADC`;
the test expects those three rows to differ and no others.

`rtl_test.sh` builds a core from an `appletini-one` checkout beside this
repository (`APPLETINI_ONE` overrides the path) and prints the text screen.
One clock is one cycle. Results with the cores at commit `5211725` plus the
100 MHz work:

| Core | Speed rows | Cycle counts |
| --- | --- | --- |
| 65816, 1x | all 1.02 MHz | 42 of 42 match |
| 65C02, 1x | all 1.02 MHz | 27 of 27 match |
| 65C02, TURBO with both operand bytes offered | 1.52 to 2.19 | 8 of 27 match |

The harness is a bare core with memory, not the accelerator: it has no
cache, no bus and no video path. It checks the program and the cores'
cycle counts, not the speed of a card.

`tools/a2sim.py` is the //e model from `demos/appletini_bosconian`.
`tools/prodos_disk.py` is the disk packer from
`appletini-one/software/net_transport_checkpoint`.
