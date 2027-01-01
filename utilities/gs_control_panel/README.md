# Appletini control panel for GS/OS

Use the Appletini control panel v1.0d6 (CDev) on an Apple IIgs with System 6 and
an Appletini ONE+ running the [v2 settings service](PROTOCOL.md). The first
test firmware with this service is F1.4.0dev74. Older firmware shows an
update prompt and leaves the controls dim.

**F1.4.0 works with this panel.** It has the original eight speed
presets and two Appletini RAM sizes. The 640 blending control stays dim.

## Install

1. Set slot 7 to **Your Card** in the IIgs Slots control panel and restart
   if you changed the slot.
2. In Finder, copy **Appletini** from [AppletiniCP.po](AppletiniCP.po) to
   `System/CDevs` on your startup disk. Keep its resource fork intact.
3. Choose **Control Panels** in the Apple menu, then **Appletini**.

## Use

![Speed page in GSSquared with Stock timing and motherboard RAM](Speed.png)

Choose a page at the top. The panel reads up to 64 settings across 12 pages.
Each edit goes to the card on its own. Check the message at the bottom
for the result, especially if the SD card is busy.

- **Speed** shows the saved preset and the running preset separately.
  Choose **TURBO** for uncapped speed. F1.4.1dev7 and later also offer
  **2.6 MHz (Stock)** and **66.67 MHz**. Stock uses IIgs timing with
  acceleration enabled. Speeds shown here are nominal presets.
  Speed changes take effect at once when accelerated. A keyboard shortcut
  can override the saved speed. The panel checks for overrides every few
  seconds while you are on this page.
- **Fast RAM** shows **Appletini 8 MB**, **Appletini 14 MB** or
  **Motherboard**. Change Fast RAM and acceleration in the Appletini
  boot menu. Both controls are read-only here.
- **Mirror video on next boot** applies at the next accelerated boot.
  With motherboard RAM, the IIgs always receives video writes. The panel
  checks and dims the box and keeps your saved choice for Appletini RAM.
  If acceleration is off, the card stores your speed and mirror choices for
  the next time you use it.
- **Display** adjusts resolution, picture size, scan lines, pixel mask,
  blur, glow and ghosting. Choose a **Blur** strength to enable **Glow**.
  Turning Blur off keeps your saved Glow strength. Click **Keep** within
  15 seconds of a resolution change. Wait or close the panel to restore
  the previous mode.
  The IIgs uses its own RGB palettes. The panel omits the legacy decoder,
  monochrome and Video-7 choices.
- **Levels** adjusts picture tone. **IIgs 640 RGB blending** smooths
  dithered colors in 640-mode Super Hi-Res by giving even columns 60%
  weight and odd columns 40%. The control stays dim on older firmware.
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
The demo build stays in `build`. The production build uses a fixed ProDOS
timestamp so the check can compare the entire disk with the copy in this
folder. It also verifies the file type, forks, code, speed menus and icon
in both selection states. Only the demo contains the test mailbox.
Pass the path to the firmware's `ps_sources/frontend/config_menu.c` to
compare keys and edit permissions. The check accepts F1.4.0's 63 keys
and the 64-key set with IIgs 640 RGB blending. Use `--source-only` to skip
disk checks.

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
The version on its opening screen comes from that service.
The mailbox drives controls by ID. The test checks both speed menus,
saved and running presets, motherboard mirroring, optional 640 blending,
multi-part reads, USB mouse availability, Blur and Glow, border fill,
overlay controls, read-only settings, refusals, resolution confirmation
and rollback. It swaps the simulated slot 2 card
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
