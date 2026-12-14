; Read the Appletini ARM microsecond clock. The ROM streams nine parameter
; bytes. STATUS runs even if bit 0 at offset 15 (copy/fill) is clear.
caps = $1200
now = caps+16
clockParams:
    .byte 3,0
    .word caps
    .byte $80,0,0,0,0
slotTag:
    .byte $4c,$49,$4e,$54,$58,$54,$4c,$10  ; LINTXT and ABI
amemTag:
    .byte $41,$4d,$45,$4d,1               ; AMEM major 1
sample:
    php
    sei
    cld
    lda $07f8
    pha
    lda $c015
    pha
    sta $c006
    bit $cfff
    ldx #7
@rom:
    lda $c7b0,x
    cmp slotTag,x
    bne @failed
    dex
    bpl @rom
    lda $c7ff
    clc
    adc #3
    bcs @failed
    sta @callStatus+1
@callStatus:
    jsr $c700
    .byte 0
    .word clockParams
    bcs @failed
    cmp #0
    bne @failed
    cpx #32
    bne @failed
    cpy #0
    bne @failed
    ldx #4
@check:
    lda caps,x
    cmp amemTag,x
    bne @failed
    dex
    bpl @check
    ldx #0
    beq @restore
@failed:
    ldx #1
@restore:
    bit $cfff
    pla
    bpl :+
    sta $c007
:   pla
    sta $07f8
    plp
    cpx #1
    rts

startClock:
    jsr sample
    bcs @done
    ldx #3
@copy:
    lda now,x
    sta started,x
    dex
    bpl @copy
@done:
    rts

stopClock:
    jsr sample
    bcs stopError
elapsed:
    ; Unsigned difference handles a wrap if the test takes under 2^32 us.
    sec
    .repeat 4, I
        lda now+I
        sbc started+I
        sta duration+I
    .endrepeat
    ora duration+2
    ora duration+1
    ora duration
    beq stopError
    clc
    rts
stopError:
    sec
    rts

; KiB/s = (number of 512-byte blocks * 500000) / elapsed microseconds.
; A 65535-block volume needs 35 dividend bits. Divide before printing.
calcSpeed:
    lda #0
    ldx #4
@clear:
    sta number,x
    sta divisor,x
    dex
    bpl @clear
    ldx #3
@time:
    lda duration,x
    sta divisor,x
    dex
    bpl @time
    ldy #16
@mul:
    asl number
    rol number+1
    rol number+2
    rol number+3
    rol number+4
    asl blocks
    rol blocks+1
    bcc @next
    clc
    .repeat 5, I
        lda number+I
        adc #((500000 >> (8*I)) & $ff)
        sta number+I
    .endrepeat
@next:
    dey
    bne @mul

; Unsigned 40-bit dividend, 1..$ffffffff divisor, 40-bit scratch.
divide:
    lda #0
    ldx #4
@init:
    sta remain,x
    dex
    bpl @init
    ldy #40
@step:
    asl number
    .repeat 4, I
        rol number+1+I
    .endrepeat
    .repeat 5, I
        rol remain+I
    .endrepeat
    sec
    .repeat 5, I
        lda remain+I
        sbc divisor+I
        sta trial+I
    .endrepeat
    bcc @skip
    ldx #4
@use:
    lda trial,x
    sta remain,x
    dex
    bpl @use
    inc number
@skip:
    dey
    bne @step
    rts

; Convert a 40-bit value in number to up to 13 high-bit decimal digits.
decimal:
    lda #0
    ldx #4
:   sta divisor,x
    dex
    bne :-
    lda #10
    sta divisor
    lda #13
    sta pos
@digit:
    jsr divide
    dec pos
    ldx pos
    lda remain
    ora #$b0
    sta digits,x
    lda number
    ora number+1
    ora number+2
    ora number+3
    ora number+4
    bne @digit
    clc
    txa
    adc #<digits
    tay
    lda #>digits
    adc #0
    tax
    jmp printCSTRING

showRate:
    jsr stopClock
    bcs badClock
    message sep
    ldx #3
:   lda duration,x
    sta number,x
    dex
    bpl :-
    lda #0
    sta number+4
    jsr decimal
    message usLabel
    jsr calcSpeed
    jsr decimal
    message rateLabel
    rts
badClock:
    message noClock
    inc fgCANCEL
    rts

started:   .res 4,0
duration:  .res 4,0
blocks:    .res 2,0
number:    .res 5,0
divisor:   .res 5,0
remain:    .res 5,0
trial:     .res 5,0
pos:       .byte 0
digits:    .res 14,0
sep:       .byte "  ",0
usLabel:   .byte " us    ",0
rateLabel: .byte " KiB/s",0
noClock:   .byte $8d,"Slot 7 Appletini clock unavailable.",0
