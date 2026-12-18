# Appletini Software 1.3.12

## GSLA Play

Boot **[GSLA.hdv](https://github.com/hasseily/appletini-software/releases/download/1.3.12/GSLA.hdv)** as the first SmartPort disk. This 2 MiB ProDOS image contains six animations.

| Keys | Animations | Display |
| --- | --- | --- |
| 1 and 2 | Water and Got This | SHR |
| 3 and 4 | Ring and Vortex | Interlaced SHR4, including 640 RGGB |
| 5 and 6 | Orbit and Tide | HGRi and DHGRi |

Press **Space** to pause or resume, **Right Arrow** to step one frame, or **Esc** to return to the menu.

For the full set of display modes, use Appletini video with a 128K Apple IIe or ONE//e. On an Apple II or II+, enable virtual TransWarp. Choose 33 MHz or TURBO for the larger clips. The player also includes playback options for 64K machines and the IIgs.

Ring ran at 12.4 fps on a physical IIe with vTW at 33 MHz, 50 Hz PAL and Appletini firmware F1.4.0dev44. The [GSLA Play guide](https://github.com/hasseily/appletini-software/blob/1.3.12/demos/gslaplay/README.md) covers the other hosts and how to add clips.

## BenchmarkeD

Boot a **writable copy** of [BENCHTINI.hdv](https://github.com/hasseily/appletini-software/releases/download/1.3.12/BENCHTINI.hdv) in slot 7, SmartPort unit 1, on an 80-column IIe. BenchmarkeD measures file and block transfers with Appletini's AMEM v1 clock. Options 3 and 4 scan the disk directly. Option 1 creates or replaces six test files after confirmation. See the [BenchmarkeD guide](https://github.com/hasseily/appletini-software/blob/1.3.12/diagnostics/benchmarked/README.md) for the test settings.

## Demos and network apps

- **Appletini-Demos.po** identifies ONE and ONE+ when the firmware reports the model. Press **Esc** in New Image Modes to return to the launcher.
- **Appletini-Demos.po** and **Appletini-Network-Apps.po** include the A2IMG viewer. It can resume interrupted GIF transfers when the server supports byte ranges and checks that each image is complete.

Use `SHA256SUMS.txt` to verify the downloads. The software, artwork and disk images retain their respective licenses.
