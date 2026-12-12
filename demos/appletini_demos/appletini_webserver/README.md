# Appletini 6502 Web Demos

These ProDOS system programs use the Appletini Uthernet II interface in slot 1:

- `A2WEBSRV.SYSTEM` serves a small HTTP/1.0 status page.
- `A2IMG.SYSTEM` shows SHR images from the network.

Both run on an NMOS 6502 and do not require an enhanced Apple //e.

The web browser is TINIBROWSER. It does not use IP65: the Appletini card
does HTTPS, filters the pages and converts the images. See
[README_TINIBROWSER.md](README_TINIBROWSER.md). The old text browser
(`A2BROWSE.SYSTEM`, A2LYNX) and its legacy fallback are removed.

The programs follow Contiki's working Uthernet II design: the W5100 runs one
MACRAW socket and the 6502 handles ARP, IPv4, and TCP in software. The compact
IP65 stack supplies those protocols and its Uthernet II driver is derived from
Contiki's W5100 driver. Neither program loads `contiki.cfg` or other disk-backed
network settings.

MAC, IP, subnet, and gateway are read from the card before IP65 initializes.
The programs establish a valid W5100 socket-memory map first, then restore the
saved values to both IP65 and the card. Because a W5100 has no DNS register,
the programs ask the saved gateway to resolve each requested host.

## Interrupted images

A2IMG keeps the GIF decoder state across TCP resets and idle timeouts.
It requests the next byte with HTTP Range and checks the 206 response
and starting offset before it resumes. After 12 retries or a rejected
range, it returns to text with an error. Press R to start over.

On a IIe in TURBO with F1.4.0dev21, the original viewer received a TCP
reset after 5,576 bytes of the 32,467-byte default GIF. It waited for a
key after drawing 16 rows and 112 pixels. The sim65 replay of that break
matched all 32,000 pixel indices after recovery. The new viewer still
needs a board test.

Run `python tests/test_a2img_resume.py` with cc65, sim65 and Pillow.
Pass a 320x100 GIF larger than 5,576 bytes to replay a specific image.

## Build

Install [cc65](https://github.com/cc65/cc65), put `cl65` in `PATH`, then run
`build.bat` on Windows or `build.sh` on Linux and macOS. The build passes
`--warnings-as-errors`, which needs a cc65 snapshot newer than release 2.19.

The build uses the cc65 `apple2` target, `apple2-system.cfg`, and an explicit
`--cpu 6502`. It creates AppleSingle ProDOS SYS files at
`build\A2WEBSRV.SYSTEM` and `build\A2IMG.SYSTEM`, with load address `$2000`
encoded in their metadata. The trimmed, pinned IP65 library and its MPL 1.1
license are in `ip65\`.

`appletini_timer.s` overrides IP65's CPU-cycle-based Apple II timer. It uses
the real-time `$C019` VBL edge on a //e and under vTW, so DNS, TCP, and HTTP
timeouts remain constant when the accelerator speed changes. A stock II/II+
keeps IP65's 1 MHz monitor-delay fallback.

## Run

1. Enable the Appletini Ethernet card in slot 1.
2. Enable boot network configuration and select either Static or DHCP in the
   Appletini boot menu.
3. Put either system program on a ProDOS disk using an AppleSingle-aware tool.
4. Launch the server and open its displayed IP address, or launch the browser
   to retrieve the fixed demo URL.
5. Press Escape to stop the server. Both programs wait for a key before
   returning when a result or error needs to be read.

The server accepts one connection at a time and serves `/` and `/index.html`.
The page is embedded in the executable, so no web files are required on disk.

The Contiki reference is the
[official webserver example](https://github.com/contiki-os/contiki/tree/master/examples/webserver).
