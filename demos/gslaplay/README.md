# GSLA Play for Appletini

Mount [GSLA.hdv](GSLA.hdv) as the first SmartPort disk and boot it.
The 2 MiB ProDOS 2.4.3 disk starts `GSLA.SYSTEM`. Each key plays the same
streams on every machine. Choose a clip that your display supports.
The player leaves the CPU speed alone.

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
The decoder runs on a 6502 under ProDOS 8. The IIgs uses a 65816 block
move for video memory. The player takes over AUX memory and disconnects
the ProDOS /RAM disk. Save anything there before running it.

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

### Video and memory

Use Appletini video for SHR4 and A2Li. On a IIgs, these modes need
Appletini firmware with extended IIgs rendering, such as F1.4.0dev45.
Water and Got This use standard SHR. Ring and Vortex use both fields.
Orbit uses both HGR pages, and Tide uses both pages in MAIN and AUX.

Paired streams require separate MAIN and AUX memory. On an Apple II
or II+ you can supply this with virtual TransWarp. With 64K, the player
keeps the dictionary for a single SHR stream in MAIN and repeats changed
bytes under RAMWRT for Appletini capture. Select 33 MHz or TURBO where
available for large clips.

On a IIgs the player saves NEWVIDEO and SHADOW, enables video shadowing
and selects linear AUX addressing for SHR. It copies changed MAIN bytes
at $6000-$9FFF directly to bank $E0 for the second SHR4 field. It also
copies page 2 of lores to the slow video banks. The player restores the
video registers at the menu.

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
For raw frames, `ticks` sets how many video ticks each picture lasts.
To make a two-frame loop, put this JSON file alongside the images.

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
  each match all 459 frame states from the Python decoder. The 1 MHz
  NTSC test covers single-stream playback and the AUX memory requirement
  for paired streams. Tests also cover menu return, manual open, pause,
  step, loop restart, malformed streams, extra display modes and the
  two refresh boundaries between updates to a paged picture.
* In GSSquared, the IIgs ROM boots the menu. Both video banks match
  the reference decoder for paired clips. The checks cover the first
  update of all six clips and the fifth update of Ring and Tide.
* The F1.4.0dev45 IIgs renderer in the host test matches the reference
  pixels for all 32 distinct Ring pictures and 15 Vortex pictures.
