# Appletini Software 1.3.13

## TINIBROWSER

TINIBROWSER can follow links on ONE and ONE+ cards with newer SmartPort
ROMs. A change to the board ID or driver code could make the browser show
**No HTTP** and **HTTP/S firmware required** even when the card supported
HTTP. The browser now checks the Appletini signature and asks the card
which HTTP features it supports. If the card is busy at startup, following
a link tries detection again.

- Boot [TINIBROWSER.po](https://github.com/hasseily/appletini-software/releases/download/1.3.13/TINIBROWSER.po)
  or choose **7 Web Browser** on [Appletini-Demos.po](https://github.com/hasseily/appletini-software/releases/download/1.3.13/Appletini-Demos.po).
- To update another ProDOS volume, install all three files from
  [TINIBROWSER.zip](https://github.com/hasseily/appletini-software/releases/download/1.3.13/TINIBROWSER.zip)
  together. Import `BROWSER.SYSTEM` with an AppleSingle-aware tool and copy
  `TINI.WEB` and `TINI.NET` into the same folder.

Use slot 7 SmartPort, Ethernet and 33 MHz or faster. For full page and
picture support, use firmware F1.3.8dev7 or later. See the
[browser guide](https://github.com/hasseily/appletini-software/blob/1.3.13/demos/appletini_demos/appletini_webserver/README_TINIBROWSER.md)
for HTTPS setup and controls.

## Appletini GS/OS control panel v1.0d5

[AppletiniCP.po](https://github.com/hasseily/appletini-software/releases/download/1.3.13/AppletiniCP.po)
contains the control panel for an Apple IIgs running System 6 with an
Appletini ONE+ and settings service v2 (firmware F1.4.0dev74 or later).
It shows 63 settings across 12 pages, including CPU speed, display,
sound and gamepads.

1. Set slot 7 to **Your Card**. Restart if you changed it.
2. Use Finder to copy **Appletini** from the disk to `System/CDevs` on
   your startup volume. Finder preserves the resource fork.
3. Open **Apple menu → Control Panels → Appletini**.

See the [control panel guide](https://github.com/hasseily/appletini-software/blob/1.3.13/utilities/gs_control_panel/README.md)
for the settings that require a restart.

Use [SHA256SUMS.txt](https://github.com/hasseily/appletini-software/releases/download/1.3.13/SHA256SUMS.txt)
to verify the downloads. The software, artwork and disk images retain their respective licenses.
