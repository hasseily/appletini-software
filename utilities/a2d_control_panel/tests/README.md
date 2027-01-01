# Test the Appletini panel in MAME

The test installs the panel from `dist/AppletiniA2D.po` into a fresh copy
of an English Apple II DeskTop disk. It leaves the original image and
DeskTop sources alone. Only this test needs a DeskTop checkout.

## Prepare the host disk

Use [Apple II DeskTop](https://github.com/a2stuff/a2d) with its build
tools and an enhanced Apple //e ROM set for MAME. The combination tested
here uses DeskTop commit `26439e44` and MAME 0.289. In a shell with the
DeskTop build tools, run these commands from the DeskTop checkout.

```sh
make
make package
```

Use the English 800 KB `.2mg` and the `out/*.list` files from the same
build. The test reads the symbol addresses from those listings. The
input disk must have no Appletini panel.

## Run

From `utilities/a2d_control_panel`, set the paths for your installation.
The example uses PowerShell.

```powershell
$a2d = 'C:\src\a2d'
$mame = 'C:\mame\mame.exe'
$image = Join-Path $a2d 'out\A2DeskTop-1.6-build-26439e44-en_800k.2mg'
python build.py
python tests/run_mame.py --a2d $a2d --image $image --mame $mame
```

If your ROMs live outside the `roms` folder beside MAME, add
`--rompath PATH`. The launcher uses the ProDOS helper from the GS panel in
this repository. It checks the panel's bytes and file type (`$F1/$0642`)
before and after installation. Each run keeps its test disk, configuration
and screenshots under `build/mame-*`.

Look for `PASS Appletini` and exit status 0. The seven cases cover

- No card in slot 7.
- A different controller, firmware that requires a IIgs and a short second reply.
- Reads across a 384-byte boundary, edits, refresh, resolution rollback,
  retry after an early Keep, expiry and a speed change via MouseKeys.
- IIgs running and saved speeds, read-only RAM and acceleration, speed
  changes and video mirroring on F1.4.0.
- The F1.4.1dev7 IIgs speed order, including 2.6 MHz (Stock), 66.67 MHz
  and TURBO. Refresh reads a keyboard override separately from the saved speed.
- The optional **Levels → 640 Blend** switch on F1.4.1dev10 with Blur off.
  Motherboard RAM forces mirroring on. The test checks that neither the
  RAM nor the mirror row sends an edit in this mode and that switching back
  to 14 MB restores the saved mirror preference.
- The //e speed choices with a 65816 or 65C02, including a custom divider,
  the 66.67 MHz preset and the TURBO opt-in.

MAME boots an enhanced //e from a CFFA in slot 5. Slot 4 stays empty so
the test needs no Mockingboard speech ROM. The test uses DeskTop's
keyboard and MouseKeys through its Lua test libraries. A slot 7 stand-in
answers SmartPort calls at `$C70D`, including both //e and IIgs replies.
The IIgs cases run on the same //e. Check the physical card separately for
real display timing and settings that survive a restart.
