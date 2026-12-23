# Detecting Appletini ONE and ONE+ from 6502 assembly

[`detect_appletini.a65`](detect_appletini.a65) uses SmartPort GETDIB to detect
an Appletini in slot 7, then reads the board model from `$C7B8`. It matches
the [developer reference](https://appletini.org/developers#detect).

## Calling the routine

Call `detect` with `JSR` and check carry before using the accumulator.

| Carry | A | Result |
|-------|---|--------|
| Clear | `$10` | Appletini ONE |
| Clear | `$11` | Appletini ONE+ |
| Clear | `$00` | Appletini present, model unknown |
| Set | Ignore | Detection failed or SmartPort is unavailable |

**Firmware 1.4 preview.** The native CPU and Virtual TransWarp read the
same model byte. Earlier firmware returns `$00` at `$C7B8`. The routine maps
any unrecognized value to `$00` and leaves carry clear so software can still
use features common to both models.

## Build

Run this command from the `appletini-software` root.

```powershell
python examples/detect_appletini/tools/build.py
```

The build uses ACME (`ACME_EXE` overrides its location) and needs no
firmware checkout. Load `examples/detect_appletini/build/detect_appletini.bin`
at `$0800` and call it with `JSR $0800`. Reserve at least 32 bytes at `$0900`
for the Device Information Block (DIB). If you include the source in a larger
program, adjust the origin and buffer address to suit your memory layout.

## When detection works

Slot 7 presents the SmartPort ROM after the boot menu hands off. At power-up
and after Ctrl-Reset, the boot menu identifies itself as a Disk II
(`$C707` reads `$3C`). A reset hook can run before handoff. Applications
loaded through SmartPort or Disk II run after it. With SuperSprite enabled,
SmartPort is unavailable because SuperSprite takes over slot 7.

On the //e, `STA $C006` selects peripheral ROM. If your program needs to
preserve the previous `INTCXROM` setting, save it before the call and restore
it afterwards. The write is harmless on a II or II+.

## Slot 7 ROM checks

The routine checks all four signature bytes and the ProDOS entry offset
before calling SmartPort. A mismatch returns carry set without calling
card code.

| Address | Expected value | Meaning |
|---------|----------------|---------|
| `$C701` | `$20` | SmartPort/ProDOS signature |
| `$C703` | `$00` | SmartPort/ProDOS signature |
| `$C705` | `$03` | SmartPort/ProDOS signature |
| `$C707` | `$00` | SmartPort ready |
| `$C7FF` | `$0A` | ProDOS entry at `$C70A` |

The SmartPort dispatch entry is three bytes past the ProDOS entry.
This example checks for the [Appletini ROM layout](https://github.com/hasseily/appletini-one/blob/F1.3.11/hdl/apple/smartport_a2retronet_style_c700.mem)
and calls `$C70D`. For other SmartPort cards, derive the entry from the byte
at `$C7FF` by adding it to `$C700`, then adding three.

## SmartPort STATUS / GETDIB

Both models return `Appletini SP` from unit `$00`, the controller, even
with no disk images mounted. The example places the STATUS command byte
(`$00`) and a two-byte pointer to the following parameter list immediately
after `JSR $C70D`. The dispatcher returns past those three bytes with carry
clear on success.

| Offset | Bytes | Field |
|--------|-------|-------|
| 0 | 1 | Parameter count (`$03`) |
| 1 | 1 | Controller unit (`$00`) |
| 2 | 2 | Result buffer address (`$0900`) |
| 4 | 1 | Status code (`$03` for GETDIB) |

The [controller DIB](https://github.com/hasseily/appletini-one/blob/F1.3.11/ps_sources/frontend/smartport_service.c)
contains these fields.

| Offset | Field |
|--------|-------|
| 0 | Number of device units |
| 8 | ID string length (`$0C`) |
| 9-20 | ID string (`Appletini SP`) |
| 27, 28 | Major and minor version |

The version bytes report 1.0 in both F1.3.11 and the F1.4 preview. They
cannot tell you whether the model byte is available. Device units (`$01`
and up) return the length at offset 4 and `Appletini HD` at offset 5.

The routine compares the first nine characters of the controller ID with
`Appletini` in low ASCII. It reads `$C7B8` only after a successful call and
a matching ID. A failed call or a different ID returns carry set.

## Complete sample (ACME syntax)

```asm
; detect_appletini.a65 -- detect an Appletini from 6502 assembly.
; Returns:  carry CLEAR -> Appletini present, A = $10 ONE, $11 ONE+, $00 unknown
;           carry SET   -> not present / slot 7 not yet handed off
; Assemble: acme -o detect_appletini detect_appletini.a65

!cpu 6502
* = $0800

SLOT        = 7
ROM         = $C000 + (SLOT * $100)   ; $C700  slot-7 ROM
SIG1        = ROM + $01               ; $C701  -> $20 on a SmartPort card
SIG3        = ROM + $03               ; $C703  -> $00 on a SmartPort card
SIG5        = ROM + $05               ; $C705  -> $03 on a SmartPort card
SIG7        = ROM + $07               ; $C707  -> $00 on a SmartPort card
SP_ENTRY    = ROM + $0D               ; $C70D  SmartPort dispatch
MODEL       = ROM + $B8               ; $C7B8  board ID (firmware 1.4)

SETSLOTCXROM = $C006                  ; IIe: map peripheral-card ROM at $Cx00

buffer      = $0900                   ; DIB result buffer (>= 32 bytes)
SIG_LEN     = 9                       ; compare just "Appletini"

detect
                sta SETSLOTCXROM        ; harmless on a II/II+

                ; 1. Is slot 7 presenting the SmartPort ROM yet?
                lda SIG1
                cmp #$20
                bne not_present
                lda SIG3
                bne not_present
                lda SIG5
                cmp #$03
                bne not_present
                lda SIG7
                bne not_present         ; must be $00
                lda ROM + $FF
                cmp #$0A                ; dispatch must be at $C70D
                bne not_present

                ; 2. SmartPort STATUS / GETDIB to unit 0 (controller)
                jsr SP_ENTRY
                !byte $00               ; CMD = STATUS
                !word params
                bcs not_present         ; carry set -> call failed

                ; 3. Compare the controller ID string to "Appletini"
                ldx #0
cmp_loop
                lda buffer + 9, x
                cmp sig_text, x
                bne not_present
                inx
                cpx #SIG_LEN
                bne cmp_loop

                ; 4. Read the model only after confirming Appletini.
                lda MODEL
                cmp #$10                ; ONE
                beq found
                cmp #$11                ; ONE+
                beq found
                lda #$00                ; Appletini, model unknown
found
                clc                     ; carry clear = Appletini detected
                rts

not_present
                sec                     ; carry set = not detected / not ready
                rts

params
                !byte $03               ; parameter count
                !byte $00               ; unit 0 = SmartPort controller
                !word buffer            ; status-list (result) pointer
                !byte $03               ; status code $03 = GETDIB

sig_text
                !text "Appletini"       ; plain low ASCII, as the firmware emits it
```

[Migration provenance](migration.json) records the original source paths and hashes.
