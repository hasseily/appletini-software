# Appletini Software 1.4.1a

## Updated Appletini control panels

If you downloaded 1.4.1a earlier, download the panel for your system
again. Both panels work with **firmware F1.4.0** and keep its original
speed choices. SPEEDO and the other downloads are unchanged.

| System | Download | Installation |
| --- | --- | --- |
| Apple II DeskTop | [AppletiniA2D.po](https://github.com/hasseily/appletini-software/releases/download/1.4.1a/AppletiniA2D.po) | Copy **Appletini** to `Apple.Menu/Control.Panels` and restart DeskTop. |
| GS/OS System 6 | [AppletiniCP.po](https://github.com/hasseily/appletini-software/releases/download/1.4.1a/AppletiniCP.po) (v1.0d6) | Use Finder to copy **Appletini** to `System/CDevs` so it keeps its resource fork. |

- With **F1.4.1dev7 or later**, choose **66.67 MHz** on a 65816 or
  **2.6 MHz (Stock)** on a IIgs. The 65C02 presets stay the same.
- DeskTop keeps the IIgs controls visible at the new speeds. Both panels
  show the running IIgs preset separately from the saved one, including
  after a keyboard override.
- On firmware that offers **Motherboard** under **Fast RAM**, both panels
  show video mirroring as always on in that mode. The card keeps your
  previous choice for Appletini RAM.
- On a IIgs with 640 RGB blending, open **Levels** to smooth dithered
  colors in 640-mode Super Hi-Res. Leave blending off for sharper text.

See the [DeskTop guide](https://github.com/hasseily/appletini-software/blob/1.4.1a/utilities/a2d_control_panel/README.md)
or the [GS/OS guide](https://github.com/hasseily/appletini-software/blob/1.4.1a/utilities/gs_control_panel/README.md).
Both panels passed emulator checks with simulated settings services.
Physical card tests are pending.

## SPEEDO 1.03

[Download SPEEDO 1.03](https://github.com/hasseily/appletini-software/releases/download/1.4.1a/SPEEDO.po)

Boot this 140 KB ProDOS disk to measure CPU speed and instruction timing.
It works with or without an accelerator. No firmware update is required.

- SPEEDO now times uninterrupted blocks of code for the main MHz reading,
  the workload rows and the cycle check. This reduces the effect of waits
  when the CPU reads the video signal.
- On a IIgs, ×1.00 means the speed of a stock 60 Hz IIgs in Fast mode.
  A physical machine measured 2.58 MHz on the mixed loop. Both 50 Hz and
  60 Hz IIgs systems use that reference. Other Apple II models keep their
  previous scale.

On a IIgs, press **C** for the cycle table. After a speed change, press
**Space** and let a full pass finish. The MHz figure measures how fast
the machine runs that code. Results can vary by workload.

See the [SPEEDO guide](https://github.com/hasseily/appletini-software/blob/1.4.1a/diagnostics/speed_dashboard/README.md)
for controls, test methods and limits.

## Other downloads

The other 18 downloads match [Software 1.4.1](https://github.com/hasseily/appletini-software/releases/tag/1.4.1).
Use [SHA256SUMS.txt](https://github.com/hasseily/appletini-software/releases/download/1.4.1a/SHA256SUMS.txt)
to verify each file. The software, artwork and disk images retain their
respective licenses.
