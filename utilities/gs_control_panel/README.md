# Appletini control panel for GS/OS

Use the Appletini control panel (CDev) on an Apple IIgs with System 6 and
an Appletini ONE+ running the [v2 settings service](PROTOCOL.md). The first
test firmware with this service is F1.4.0dev74. Older firmware shows an
update prompt and leaves the controls dim.

## Install

1. Set slot 7 to **Your Card** in the IIgs Slots control panel and restart
   if you changed the slot.
2. In Finder, copy **Appletini** from [AppletiniCP.po](AppletiniCP.po) to
   `System/CDevs` on your startup disk. Keep its resource fork intact.
3. Choose **Control Panels** in the Apple menu, then **Appletini**.

## Use

Choose a page at the top. The panel reads 63 settings across 12 pages.
Each edit goes to the card on its own. Check the message at the bottom
for the result, especially if the SD card is busy.

- **Speed** shows the saved preset and the running preset separately.
  Choose **TURBO** for uncapped speed. Existing Max profiles use TURBO.
  Speed changes take effect at once when accelerated. A keyboard shortcut
  can override the saved speed. The panel checks for overrides every few
  seconds while you are on this page.
- **Mirror video on next boot** sets the next accelerated boot. If you are
  running at stock speed, the card stores both choices for the next time
  you use acceleration. Change RAM size or acceleration on/off in the
  Appletini boot menu. Both controls are read-only here.
- **Display** adjusts resolution, picture size, scan lines, pixel mask,
  blur, glow and ghosting. Choose a **Blur** strength to enable **Glow**.
  Turning Blur off keeps your saved Glow strength. Click **Keep** within 15 seconds of a resolution
  change. Wait or close the panel to restore the previous mode.
  The IIgs uses its own RGB palettes. The panel omits the legacy decoder,
  monochrome and Video-7 choices. **Levels** adjusts picture tone.
- **Border** sets the default border color. Programs can choose their own
  color. To use the bezel or debug overlay, turn off **Show the border**
  or set **Around border** to **Bezel**. A border color fill hides both
  without clearing your choices.
- **Slots** shows assignments and the IIgs Your Card mask. The card keeps
  slot assignments, processor type, RAM disk and network setup read-only
  while GS/OS runs.
- **Devices** adjusts USB mouse speed, the clock, USB stream, Disk II activity
  and Disk II sound. **USB mouse speed** applies to a mouse connected to
  Appletini with **Mouse** in slot 2 and **Your Card** selected for that slot.
  The IIgs controls the speed of its ADB mouse separately.
- **Sound**, **Speech**, **Pan 1** and **Pan 2** cover Phasor.
- **Gamepads** assigns USB controllers to the slot 2 card. 4Play accepts
  four players and SNES MAX accepts two. Other cards leave all rows dim.
- **Startup** sets the boot delay and boot device.

A dim control can also mean the setting is unavailable or a display trial
is in progress. The panel leaves disk paths, network addresses, USB key
bindings, SuperSprite and Warmth out of the interface.

## Build and check

Use Python 3 and cc65 (`ca65` and `ld65`). If you need to, set `CC65_BIN`
to the cc65 bin folder.

```powershell
python build.py
python build.py --demo
python tools/check_build.py
```

The first command writes the production disk `dist/AppletiniCP.po`.
The demo build stays in `build`. The check reads the disk back, verifies
the file type, forks, code and icon in both selection states, and checks
that only the demo contains the test mailbox. Pass the path to the
firmware's `ps_sources/frontend/config_menu.c` as an optional argument to
compare keys and edit permissions. Use `--source-only` to skip disk checks.

Use `python build.py --install IMAGE` to write the panel directly into
`System/CDevs` of a ProDOS or 2IMG disk. Use a copy for tests.

## Test in GSSquared

The test uses the GSSquared fork that has the Appletini card
(`gssquared/build-ucrt64/GSSquared.exe` next to this repository; `GS2_EXE`
and `GS2_CLIENT` give other locations). Copy a GS/OS 6.0.x system disk
image to `build/test_system.2mg` first. That image is not in the
repository.

```powershell
python build.py --demo --install build/test_system.2mg
python tools/gs2_drive.py start build/test_system.2mg
# Wait for the Finder (about 70 seconds), then open the panel with keys.
# "b o o" selects the disk "Boot.Disk"; change it for another disk name.
python tools/gs2_drive.py keys b o o wait:1.5 alt+o wait:4 s y s wait:1.5 alt+o wait:4 c d e wait:1.5 alt+o wait:4 a p p wait:1.5 alt+o wait:14
python tools/check_demo.py build/pages.png
python tools/gs2_drive.py stop
```

The demo runs the panel's bank 0 stub and FWEntry with a stand-in service.
The mailbox drives controls by ID. The test checks multi-part reads,
USB mouse availability, the Blur and Glow controls, border fill and overlay controls, read-only settings, refusals,
resolution confirmation and rollback. It swaps the simulated slot 2 card
to check which gamepad rows work with a mouse, 4Play and SNES MAX.
It shortens the demo countdown for the rollback check. The ARM service
tests cover the full timer. The emulator test does not click through pop-up
menus or exercise the physical card.

For the production check, install without `--demo` and open the panel in
the same way. An emulated Appletini without selector `$89` should show
"Update Appletini firmware for settings service v2." and dim the controls.

## Files

| File | Content |
|------|---------|
| `settings.py` | Pages, keys, labels and values |
| `src/cdev.s` | The panel (65816, ca65 syntax) |
| `build.py` | Tables for the source, assembly, resources, disk images |
| `tools/gsfmt.py` | OMF segment, resource fork and control panel resources |
| `tools/prodos.py` | ProDOS volumes with folders and resource forks |
| `tools/gs2_drive.py` | Start GSSquared, send keys, read memory, save the screen |
| `tools/check_build.py` | Disk, resource and key checks |
| `tools/check_demo.py` | Checks of the demonstration panel |
| `PROTOCOL.md` | SmartPort settings service v2 |

## How it works

- The file has type `$C7` and holds only resources: the code
  (`rCDEVCode`), the flags, the icon, and one control template, menu and
  string for each control. `build.py` makes them from `settings.py`.
- The Control Panels desk accessory makes the page menu. The panel makes
  the controls of the selected page from a control list resource and
  removes them when the page changes.
- The card has one text of `key=value` lines. The panel reads the text,
  finds the key of each control and shows the value. A change sends one
  `key=value` line, then the panel reads the text again.
- The SmartPort entry of the card runs in emulation mode. The panel puts a
  short 6502 routine, the parameter list and the data buffer in bank 0 and
  calls the routine with `FWEntry`.
- ld65 cannot write relocation data for a 65816 load segment. `build.py`
  links the code at two addresses; each 16-bit field that differs is an
  address in the segment. The `PushAddr` macro records each bank word.
  Do not use `<label` or `>label` bytes in the source.
