# Appletini Software 1.4.1

This release fixes mouse control in two games on Appletini firmware
F1.4.0dev46 and later. Replace the disk for the game you play. No firmware
update is required.

## Doom-GS

[Download DOOM-GS.hdv](https://github.com/hasseily/appletini-software/releases/download/1.4.1/DOOM-GS.hdv)

The view stays still when the mouse stops. You can leave **OPTIONS →
CONTROLS → MOUSE** on. The game now recenters the horizontal position
without changing the vertical position. The rebuilt disk passed a
[hardware test on an Apple //e running F1.4.0dev80](https://github.com/hasseily/appletini-software/blob/1.4.1/demos/doom_gs/VALIDATION.md#hardware-validation).

## Pinball Construction Set

[Download Pinball-Construction-Set.hdv](https://github.com/hasseily/appletini-software/releases/download/1.4.1/Pinball-Construction-Set.hdv)

When you release an arrow key in the editor, the cursor stays where you
left it. Mouse movement continues from that position. All 12 included
tables are unchanged.

The fix passed tests in py65 and a simulation of the dev80 mouse hardware.
A physical card test is pending. The separate [sprite-smear report](https://github.com/hasseily/appletini-software/blob/1.4.1/demos/pinball_construction_set/docs/SPRITE_SMEAR_AUDIT.md)
remains open.

## Other downloads

The other 19 downloads are unchanged from [Software 1.4.0](https://github.com/hasseily/appletini-software/releases/tag/1.4.0).
Use [SHA256SUMS.txt](https://github.com/hasseily/appletini-software/releases/download/1.4.1/SHA256SUMS.txt)
to verify the files. The software, artwork and disk images retain their
respective licenses.
