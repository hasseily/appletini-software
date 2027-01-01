; Both sockets are in mode 2. Tick controls change pitch, filter clock, ART
; and gain independently. The code writes DUR only for actual phone starts.
        .segment "ZEROPAGE"
vo_ctl:  .res 2
vo_note: .res 2
vo_rate: .res 2
vo_age:  .res 2
vo_vib:  .res 2
shift:   .res 1

        .segment "CODE"
.macro SINGER index, ptr, base
        .local idle, onset, offset, hold, live
        lda (ptr)
        cmp in_bar
        bne idle
        ldy #2
        lda (ptr),y
        sta vo_note+index
        iny
        lda (ptr),y
        sta vo_rate+index
        iny
        lda (ptr),y
        sta vo_ctl+index
        ldx mode
        cpx #2
        bne :+
        lda #0
:       sta base+3
        iny
        lda (ptr),y
        sta base+4
        ldy #1
        lda (ptr),y
        pha
        clc
        lda ptr
        adc #6
        sta ptr
        bcc :+
        inc ptr+1
:       pla
        cmp #255
        beq hold
        sta base
        and #63
        bne onset
        stz vo_note+index
        rts
onset:  stz vo_age+index
        bra idle
hold:   lda #8
        sta vo_age+index
idle:   ldx vo_note+index
        bne live
        rts
live:
        ldy vo_age+index
        cpy #8
        bcs :+
        lda scoop,y
        bra offset
:       lda #0
        cpy #23
        bcc offset
        ldy vo_vib+index
        lda tremolo,y
        iny
        cpy #18
        bcc :+
        ldy #0
:       sty vo_vib+index
offset: inc vo_age+index
        ; I = 4096 - (tone period + signed pitch deviation).
        sta shift
        asl
        lda #0
        sbc #0
        eor #$ff            ; $ff if the offset was negative
        sta pitch+1
        clc
        lda period_lo,x
        adc shift
        sta pitch
        lda period_hi,x
        adc pitch+1
        sta pitch+1
.if FAST
        bit flags
        bvc :+
        ; Period entries cover the two crossing slides, including vibrato.
        ; Change both bytes atomically before the next audio interrupt.
        jsr oscillator
        sei
        sta carriers+2*index
        sty carriers+2*index+1
        cli
:
.endif
        sec
        lda #0
        sbc pitch
        sta pitch
        lda #16
        sbc pitch+1
        sta pitch+1
        and #8
        ora vo_rate+index
        sta shift
        lda pitch
        and #7
        ora shift
        sta base+2
        .repeat 3
        lsr pitch+1
        ror pitch
        .endrepeat
        lda pitch
        sta base+1
        rts
.endmacro

sing_left:
        SINGER 0, voice0, SSI0
sing_right:
        SINGER 1, voice1, SSI1
