# Appletini control panel for Apple II DeskTop

Change Appletini settings without leaving [Apple II DeskTop](https://a2desktop.com/).
[Download AppletiniA2D.po](AppletiniA2D.po), a 140 KiB ProDOS disk with
the **Appletini** desk accessory. The disk contains no operating system.

![Appletini display settings in Apple II DeskTop](Appletini.png)

## Requirements

- An Apple //e with an Appletini ONE or ONE+, a IIgs with a ONE+, or
  standalone ONE//e. DeskTop needs 128 KB and double hi-res graphics.
- ProDOS 8 and Apple II DeskTop. We tested the English DeskTop 1.6 build
  at [26439e44](https://github.com/a2stuff/a2d/tree/26439e44).
  The panel uses English labels.
- Appletini SmartPort in slot 7 and [settings service v2](PROTOCOL.md).
  Use F1.4.0dev79 or later on a //e or ONE//e. IIgs support starts in
  F1.4.0dev74. On a IIgs, select **Your Card** for slot 7 and restart
  if you changed it.

For GS/OS System 6, use the [GS/OS control panel](../gs_control_panel/README.md)
and its separate disk, **AppletiniCP.po**. The two files share a name
but use different formats.

## Install

1. Start DeskTop and mount **AppletiniA2D.po**. The volume name is
   **APPLETINI.A2D**.
2. Copy **Appletini** into the **Apple.Menu → Control.Panels** folder
   in your DeskTop installation on the startup disk. A ProDOS copy
   preserves the file type `$F1` and auxiliary type `$0642`.
3. Restart DeskTop and choose **Apple menu → Control Panels → Appletini**.

## Use

Choose a page at left. Click **−** or **+** beside a value to change it.
The card applies and saves one edit at a time. Check the message at the
bottom for the result. A row without buttons is read-only. Two dashes
mean the setting is unavailable or the panel does not recognize the value.

| Key | Action |
| --- | --- |
| Tab or ] | Next page |
| [ | Previous page |
| Up or Down | Select a row |
| Left or − | Previous value |
| Right or + | Next value |
| R | Read the card again |
| Return or Esc | Close the panel outside a resolution trial |
| Open-Apple W | Close the panel and cancel any trial |

Changing **Resolution** starts a 15-second trial. Wait for the new
picture, then click **Keep** or press Return. Click **Revert**, press
Esc or wait for the card to restore the old mode. If the card was still
switching modes when you pressed Return, try again once the picture appears.

### Pages

| Page | Settings |
| --- | --- |
| Display | Resolution, picture size, scan lines, pixel mask, blur, glow and ghosting. On a IIgs, turn on Blur to use Glow. |
| Video | Choose the decoder in color mode. Choose tint and dot bleed in monochrome. The PAL decoders need 50 Hz video. This page also covers DHGR mix and Video-7. |
| IIgs | Replaces Video on a IIgs. Shows the running speed preset and slots set to Your Card. Refresh after a speed override. |
| Border | Turn off the border or choose the bezel surround to edit the bezel and debug overlay. |
| Levels | Brightness, black level, contrast and gamma. A gamma value of 100 means 1.00. |
| Speed | Saved preset for the selected processor. Enable Turbo in the card menu first on a //e. IIgs video mirroring takes effect at the next accelerated boot. |
| Slots | Current assignments. Change them in the card menu. |
| Devices | Clock, RAM disk status, USB video, Disk II activity and sound. USB mouse speed needs an active slot 2 MouseCard. |
| Sound | Phasor volume, bass, middle, treble, sound chip and Mockingboard mode. |
| Speech | Speech volume and left/right placement for each speech chip. |
| Pan 1-2 and Pan 3-4 | Left/right placement for each of the 12 Phasor voices. |
| Gamepads | Assign USB devices to four players with 4Play or two with SNES MAX. |
| Startup | Boot menu delay, startup device and network status. |

### Troubleshooting

- **No Appletini in slot 7** — Check SmartPort and the IIgs slot setting.
- **Host unavailable** — Check the firmware version. Early v2 firmware
  accepts settings requests only on the IIgs.
- **Could not read settings** — Close the card menu and click **Refresh**
  to read a complete snapshot before editing again.

## Build and check

Use Python 3 and cc65 (`ca65` and `ld65`). Put the tools on PATH or
set `CC65_BIN` to their directory. From this folder, run

```sh
python build.py
python tools/check_build.py
```

The build needs no DeskTop source tree. It writes `build/Appletini.da`
and `dist/AppletiniA2D.po`. The check reads the ProDOS file, verifies
the volume bitmap, segment sizes and settings, then compares the disk
with the copy in this folder. Pass the path to the firmware's
`ps_sources/frontend/config_menu.c` as an optional argument to compare
all 72 keys and their edit permissions.

See [MAME tests](tests/README.md) for the optional installation and UI
checks. MAME runs an enhanced //e with a simulated settings service.
The IIgs fixture supplies IIgs replies to that same guest. Physical card
testing still needs to check display changes and saves across restarts.

## Source

[appletini.s](src/appletini.s) runs the window in auxiliary memory and
the SmartPort client in main memory. Each bank has a 5 KiB limit.
[appletini.inc](src/appletini.inc) defines the labels and wire values.
[desktop.inc](src/desktop.inc) defines the DeskTop calls, record layouts
and 6502 macros that this panel uses. DeskTop supplies the toolkits at
run time.
