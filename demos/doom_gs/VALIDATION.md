# v1.5 reference rebuild

The native 65C02 port uses the v1.5 reference and converted data checked on
2026-10-12. On 2026-12-29 we rebuilt the input code and disk using Python
3.12, GCC and cc65 in WSL Ubuntu and repeated the model checks below.

## Inputs and artifact

| Item | Value |
|---|---|
| Upstream source commit (v1.5) | `e645893f3d1ac6826e560e0ed3b28e0062c33995` |
| Upstream `doom-hd.hdv` SHA-256 | `917212c62acf08d4ff27752e44a97543b8e142a1587e26dc0ee3f22e0053a9e5` |
| Download | [DOOM.hdv](DOOM.hdv), 4,034,048 bytes |
| Download SHA-256 | `d6137ee23e6961cfb527ed0bfd843da634a53e8c9ce4799129cf14b6dd33e18a` |

The published disk matches `build/native/DOOM.hdv` byte for byte. The original
IIgs disk and fetched upstream source remain in ignored build directories.

## Reference checks and native build

- Reassembled the reference game, boot block and loader: **239,104 bytes,
  zero differences**. The v1.5 frontend generates and includes the sound-volume
  tables and exit-screen text as well as the renderer and loader font.
- Ran all five reference capture scenarios: 53 new-game frames, 11 demo
  samples, 583 title/demo frames, 51 tour frames across E1M1–E1M9 and 12
  lighting frames; **710 captures** in total. The reference uses 12 MHz so
  upstream's boot speed test installs the full view through its normal code.
- Verified renderer table formulas, output read-back and consistency across
  13 level sources. Converted map, texture and patch stores fit the native
  bank budgets; source, placement and read-back checks pass.
- Built and linked the native renderer, level loader, menus, game logic,
  Phasor music and 52 sound effects. Wrote the ProDOS disk with 12 bank files.
- Passed the ADB regression: delayed register-3 identity response, preserved
  queued key-down/up events and empty register-0 response.

## Mouse recentering

Appletini ONE commit `bcf0634` (2026-12-20) changed POSMOUSE to apply both
coordinates on the Y-high write. This lets the card apply a concurrent USB
movement once to the completed position. The dev45 build used immediate
byte writes. The dev46 build included the change.

On the original disk, `pl_centre` wrote only X and recorded `$8000` as the
last position. With the new card logic, an idle X near zero produced another
large turn on each poll. The updated [input routine](src/native/pl_input.s)
writes back the sampled Y to complete the position at boot and at either
edge of the X range.

- An XSim replay against the archived F1.4.0dev80 mouse RTL reproduced
  the repeated delta of −32,616 at X `$0098`. The new sequence gave zero
  idle motion, preserved Y and passed signed motion and both edge cases.
- On a2vm with staged position writes, the original disk generated repeated
  turn commands of 21,000 with no input. The updated disk held its E1M1
  heading across four samples with the Appletini card, AppleMouse II,
  ID-only slot ROM and empty slot.
- `check_release.py` checked the E1M1 angle at rest, after +17 and −17
  counts, after stopping and after crossing `$E000` and `$1FFF`. The mouse
  ended at X `$8000`, Y `$0123`. The same input test also passed with
  a2vm's older immediate position writes.

## Disk checks

The updated disk ran in a2vm with the `f122-nod2` TURBO timing model,
the new mouse register behavior, a read-only block device, ProDOS MLI
emulation, 8 MB RamWorks and Phasor.

| Scenario | Observed progress | Phasor writes |
|---|---|---:|
| Menu, new game, E1M1 movement | game tics 764 to 1,025; changing view | 2,203 |
| E1M7 attract demo | game tics 1,282 to 1,672; changing view | 3,729 |

Both runs reached their scripted stop with the expected level, closed menus
and the expected demo/play mode.

## Hardware validation

The original v1.5 disk from `7e321e2` (SHA-256
`b5568227b1b0f37efb7b46e143d20b3350970ba17c763a408fe79f40455996c1`)
passed an earlier hardware test.

On 2026-12-29 an Apple //e running F1.4.0dev80 spun continuously with
MOUSE on. Three JTAG samples showed X `$0098`, Y `$0063`, mode `$09`
and an X range of `$0000-$FFFF`. A single live recenter to X `$8000`
preserved Y. The user confirmed that spinning stopped and normal turning
worked. This test left the game running.

The user then confirmed that the rebuilt disk fixed the spinning on the
Apple //e running F1.4.0dev80.

## Reproduce

From this directory, after moving an old v1.0 `build/` aside:

```sh
./build.sh
make -C tools/ref816 test
python3 tools/native/check_release.py
```

Evidence is written to `build/match-report.json`,
`build/native/render/rendercap.json`, `build/native/render/tables/tables.json`
and `build/validation-v15/validation.json`. Native run snapshots, screenshots,
events and AY logs are retained under `build/validation-v15/`.
