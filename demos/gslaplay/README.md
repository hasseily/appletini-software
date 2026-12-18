# GSLA Play for Appletini

Mount [GSLA.hdv](GSLA.hdv) as the first SmartPort disk and boot it.
The 2 MiB ProDOS 2.4.3 image starts `GSLA.SYSTEM`. For the full set of
modes, use the Appletini video output and a 128K //e or ONE//e. On a II
or II+ turn on virtual TransWarp for the //e memory map. Select 33 MHz
or TURBO for the large clips. The player leaves CPU speed alone.

| Key | Animation | Appletini mode | Source |
| --- | --- | --- | --- |
| 1 | Water | SHR 320 | `PLAY/TEST/WATER.GSLA` |
| 2 | Got This | SHR 320 | `PLAY/TEST/GOTTHIS.GSLA` |
| 3 | Ring | SHR4 interlace | `GSLA/A6920EEBC44.0` and `.1` |
| 4 | Vortex | SHR4 640 RGGB interlace | `PLAY/Z6B1B52..0.GSLA` and `..1.GSLA` |
| 5 | Orbit | HGRi | Original rotating wireframe, 384 lines |
| 6 | Tide | DHGRi | Original sunset and sailboat, 384 lines |

Return starts Water. Space pauses or resumes. Right arrow advances one
frame and pauses. Any other key during playback returns to the menu.
Esc at the menu quits to ProDOS.

Press **O** to play another GSLA from the boot volume. Type its ProDOS
name, press Return, then press Return again for a single stream. For a
self-describing SHR4 pair, enter the second filename at the second prompt.
Try `RING.0` followed by `RING.1`. Use the left arrow to erase and Esc to
cancel. This route expects SHR data. Use the catalog builder for legacy
graphics or pairs that lack the SHR4 marker.

## How it works

This 6502 port follows Jason Andersen's
[gslaplay decoder](https://github.com/dwsJason/gslaplay/blob/9a8848f4159c4ae7a525c73713e8234eb034c339/asm/play.s)
and [GSLA v0 format](https://github.com/dwsJason/gslaplay/tree/9a8848f4159c4ae7a525c73713e8234eb034c339).
It runs under ProDOS 8. No GS/OS, 65816 instructions or RamWorks banks
are required. The player takes over AUX memory and disconnects the ProDOS
/RAM disk. Save anything there before running it.

* Main $A000-$B6FF holds the relocated program and menu. Two 1 KiB MLI
  buffers occupy $B700-$BEFF. ProDOS reads compressed data into two
  2.5 KiB windows at $0C00 and $1600 for pairs, 5 KiB for a single
  legacy stream or the 64K path, and 37 KiB for single SHR with AUX.
* Each field has its own file mark, dictionary and chunk limits. The
  decoder reads command words, skips, literals and forward copies from
  the existing screen. Forward copies can overlap and repeat a pattern.
  A zero opcode seeks to the next file-relative 64 KiB boundary. A small
  routine runs in zero page while RAMRD and RAMWRT both point at AUX.
  RAMWRT stays on for an AUX field except during ProDOS reads and seeks.
* Appletini checks for a full refresh without writes before it displays
  a new paired picture. For legacy modes and SHR4 the player waits for
  two line-zero markers after INIT and each update to either bank.
  The extra tick counts toward the next empty frame. Ordinary SHR
  uses one tick per frame.
  The 1 MHz fallback uses a delay on computers without a VBL switch.
* Ring files loop at ANIM. Other files reload INIT. The player writes
  live display RAM, so large deltas can take multiple refreshes. PAL
  runs at the local refresh.
* Appletini reads the SHR4 selector nibbles, SCBs, per-field palettes and
  $9DF8 paging byte directly. This includes standard SHR, RGGB, PAL256
  and R4G4B4. For HGRi and DHGRi the MAIN page 2 hole at $4078 carries
  high-ASCII A2Li followed by 1. Mode 2 requests page flip/merge. For
  lores the equivalent hole is $0878. The program keeps PAGE1 selected.

### Other hosts

A 64K II or II+ with a language card can use the disk without vTW.
For SHR it keeps its dictionary in MAIN and repeats the changed bytes
under RAMWRT for the Appletini capture hardware. Ring uses its first
field, Vortex uses a 320x200 grayscale conversion and Tide uses a
16-color SHR version. Orbit still uses both HGR pages. A new paired
clip needs 128K unless you supply a single-stream alternative.

The same binary detects the IIgs, saves NEWVIDEO and SHADOW, enables
shadowing and selects linear AUX addressing before the first SHR write.
It restores the video registers at the menu. The native GS video path in
[Appletini firmware](https://github.com/hasseily/appletini-one/blob/78df9e4d5f86442cfd2ccb18f61f0c25c35a1b22/ps_sources/frontend/apple_cycle_renderer.c)
bypasses the synthetic SHR4 and A2Li renderers. The GS uses the same
single-field choices as above and displays the first HGR page of Orbit.
A separate player or extra RAM alone cannot enable these display modes.

## Build and add clips

Run these commands from this folder. The supplied disk needs no build.
Rebuilding requires Python 3.10+, Pillow (tested with 11.1.0) and ACME
on PATH or in `ACME_EXE`. The build uses the repository's ProDOS master
and disk writer and reads every file back before copying the image.

```sh
python build.py
python build.py --catalog example.json
```

The second command writes `build/custom.hdv`. Use `--output` to select
another path. The JSON list accepts up to nine entries. Paths are relative
to the JSON file. Each entry has a title, a mode and either `streams` (GSLA
files in AUX, MAIN order for pairs) or `frames` (ordered raw pictures).
An optional `native` filename selects a standard SHR GSLA of matching
frame count on the IIgs and 64K machines. For raw frames, `ticks` sets
how many video ticks each picture lasts. For example, to make a two-frame
loop from raw images, put this in a JSON file alongside the images.

```json
[
  {"title":"Wave","mode":"dhgri","frames":["001.dhri","002.dhri"],"ticks":4}
]
```

Use the following storage order for each raw picture. Append `i` or `p`
to the mode name for interlace or flip/merge. The builder adds page
markers and encodes independent streams for AUX and MAIN where needed.

| Mode | One picture | With i or p |
| --- | --- | --- |
| shr, shr4 | 32 KiB AUX including SCBs and palettes | AUX then MAIN, 64 KiB total |
| hgr | 8 KiB MAIN | MAIN pages 1, 2 |
| dhgr, mix | 8 KiB AUX then 8 KiB MAIN | AUX1, MAIN1, AUX2, MAIN2 |
| gr | 1 KiB MAIN | MAIN pages 1, 2 |
| dgr | 1 KiB AUX then 1 KiB MAIN | AUX1, MAIN1, AUX2, MAIN2 |

Legacy streams use GSLA opcodes with bank-local offsets and an implicit
unused tail. Their mode comes from the catalog. A stock IIgs GSLA player
will assume SHR. Raw $C1 pictures, including the 64 KiB ones on ODDS,
are frame inputs. A file suffix alone does not establish its format.
Paintworks $C2 and Brooks 3200 with external line palettes need conversion
before use. For unmarked SHR pairs the builder can add the requested
marker to ring streams and re-encode them.

## Sources and checks

The first four clips use six byte-for-byte streams from the supplied
`odds.po` (SHA-256
`1d46ab8991273ece3bcb5983a24a04b7905fb33bdefff7a278b07eadb62c5020`).
The copies in `animations/` make rebuilds independent of the source disk.
`python build.py --odds PATH` refreshes them from that exact image.
The upstream [MIT license](LICENSE) covers the player. The source disk's
artwork and ProDOS retain their own rights.

Run `python build.py` before `python test_player.py`. On Windows supply
`--cc C:\msys64\ucrt64\bin\gcc.exe` to the test command. The tests use
the repository emulator with one AUX bank and the bundled Apple and
slot 7 ROMs.

* The 33 MHz PAL and NTSC profiles and the `turbo-f122` PAL profile
  each matched all 459 frame states against the Python decoder. The
  1 MHz NTSC test checks the 64K fallback streams. Tests also cover
  menu return, manual open, pause, step, loop restart, malformed streams
  and extra display modes. They check for two refresh boundaries before
  the next update of a paged picture.
* In a host test, the Appletini C renderer read both banks at each
  emulated PAL refresh. All 32 distinct Ring pictures and 15 distinct
  Vortex pictures matched the reference renderer pixel for pixel.
* Ring ran at 12.4 fps on a physical IIe with Appletini F1.4.0dev44,
  33 MHz vTW and 50 Hz PAL. The SHR4 counter recorded 64 frames in
  5.17 seconds.
