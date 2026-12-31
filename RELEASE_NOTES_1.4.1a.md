# Appletini Software 1.4.1a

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

The other 20 downloads match [Software 1.4.1](https://github.com/hasseily/appletini-software/releases/tag/1.4.1).
Use [SHA256SUMS.txt](https://github.com/hasseily/appletini-software/releases/download/1.4.1a/SHA256SUMS.txt)
to verify each file. The software, artwork and disk images retain their
respective licenses.
