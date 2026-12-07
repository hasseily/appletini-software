# Appletini Software 1.3.11

This is the software for Appletini firmware **F1.3.11**.

## Changes

- **SPEEDO 1.02** is a new speed dashboard for the Apple //e, the //c and the
  IIgs. It measures how fast the CPU runs and whether each instruction takes
  the number of cycles the data sheet gives. It runs on a 6502, 65C02 or
  65816, with or without an accelerator, and needs no timer card and no
  Appletini.
  - A large MHz figure for mixed code, with a gauge from 1 to 256 MHz.
  - Twelve workload rows: registers, zero page, stack, reads, writes,
    copies, ROM, 65816 native code, screen writes and a soft switch read.
  - A cycle table of up to 42 instructions, each checked against the data
    sheet.
  - A spread figure and trace that show whether the speed is steady from
    frame to frame.
  - With a No-Slot Clock, an `ENVIRONMENT` figure: the speed of the whole
    machine against real time. It shows an emulator that runs everything
    fast, which the other figures cannot.
  - Super Hi-Res on a IIgs, or on a 128K //e with an Appletini or a VidHD;
    40-column text on any other machine.
  [SPEEDO guide](diagnostics/speed_dashboard/README.md)

## Files

| File | Content |
|---|---|
| `SPEEDO.po` | Boots the speed dashboard (140 KiB ProDOS disk). |

All other files are the files of Software 1.3.9, byte for byte.

## Limits

- SPEEDO takes its time from the frame signal at `$C019`. A stock Apple II
  or II+ has no such signal; the program says so and waits.
- An accelerator's cache places code and data by address. SPEEDO places its
  loops to avoid a clash on the Appletini's two caches. Another accelerator
  may read low on a row for that reason alone.
- `ENVIRONMENT` reads only a No-Slot Clock. Without one it shows `X-.--`.
- Above about 450 MHz one row or one pass may fail before the figures
  settle.
- In TURBO the cycle table shows red rows. That is expected: TURBO merges
  and skips cycles.

## Validation

The simulator test runs the program on a model of the //e at 1x and 8x, at
60 Hz and 50 Hz, in Super Hi-Res and in text, with and without a clock.
Every speed row reads the model's speed within 0.5 %.

An earlier build was run on a card with a firmware 1.4.0 development build:
every workload row agreed with the speed set on the card. Version 1.01 was
run in AppleWin with Appletini support. Version 1.02 names the ROM of an
Apple II J-Plus, a Pravetz 82, 8M or 8A, a Base 64A and a TK3000 //e, from
the ROM bytes AppleWin carries; it ran in the simulator only. This note records no board test of
the final file, and none with firmware F1.3.11.

SPEEDO 1.01 replaced the first SPEEDO.po of this release on 2026-12-06,
and 1.02 replaced that on 2026-12-07. The release tag moved to the source
of 1.02.
