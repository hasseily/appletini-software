; The eight A/C DAC channels are always ungated. Each AY's B channel
; supplies an independent part: snare, hats, bass or organ/cymbal wash.
        .segment "ZEROPAGE"
guitar:     .res 1
bass:       .res 1
lead:       .res 1
organ:      .res 1
kit:        .res 1
g_age:      .res 1
b_age:      .res 1
l_age:      .res 1
o_age:      .res 1
s_age:      .res 1
h_age:      .res 1
c_age:      .res 1
bend_by:    .res 1
rate_lo:    .res 1
rate_hi:    .res 1
        .segment "CODE"
.macro LOAD_PICK index, bank
        lda #<bank
        sta pickups+index*2
        lda #>bank
        sta pickups+index*2+1
.endmacro
init_band:
        LOAD_PICK 0, right_take
        LOAD_PICK 1, left_take
        LOAD_PICK 2, bass_take
        LOAD_PICK 3, solo_take
        lda #159
        ldx #6
:       sta g_age,x
        dex
        bpl :-
        lda #$ff
        .repeat 4, i
        sta psg+16*i+13
        .endrepeat
        lda #$2f
        sta psg+7
        sta psg+16+7
        sta psg+48+7
        lda #$3d
        sta psg+32+7
        lda #1
        sta psg+16+6
        sta psg+48+6
        lda #6
        sta psg+32+6
        lda #<1120
        sta psg+11
        lda #>1120
        sta psg+12
        rts

.macro TRIGGER ptr, source
        sei
        lda #<source
        sta ptr
        lda #>source
        sta ptr+1
        cli
.endmacro
.macro RATE index, lo, hi
        lda lo,x
        ldy hi,x
        sei
        sta increment+2*index
        sty increment+2*index+1
        cli
.endmacro
.macro TONE_B bank
        lda period_lo,x
        sta psg+bank+2
        lda period_hi,x
        sta psg+bank+3
.endmacro

new_row:
        .repeat 4, i
        ldy #i
        lda (pattern),y
        beq :++
        sta guitar+i
        stz g_age+i
        cmp #1
        bne :+
        lda #159
        sta g_age+i
        bra :++
:       and #127
        tax
        jsr .ident(.sprintf("attack%d",i))
:
        .endrepeat
        ldy #4
        lda (pattern),y
        sta kit
        iny
        lda (pattern),y
        sta flags
        clc
        lda pattern
        adc #6
        sta pattern
        bcc :+
        inc pattern+1
:       lda kit
        and #1
        beq :+
        TRIGGER skin, pcm_kick
:       lda kit
        and #$82
        beq :+
        stz s_age
        and #2
        eor #2
        sta ghost
        bne @grace
        stz psg+13
@grace: TRIGGER wires, pcm_snare
:       lda kit
        and #$0c
        beq @no_hat
        stz h_age
        and #8
        beq @closed
        lda #<1130
        ldx #>1130
        bra @hat
@closed:
        lda #<210
        ldx #>210
@hat:   sta psg+16+11
        stx psg+16+12
        stz psg+16+13
        TRIGGER hat, pcm_hat
@no_hat:
        lda kit
        and #16
        beq :+
        stz c_age
        TRIGGER crash, pcm_crash
:       lda kit
        and #96
        beq :+
        .repeat 5
        lsr
        .endrepeat
        tax
        lda speed,x
        sta tom_rate
        TRIGGER tom, pcm_tom
:       rts
speed:  .byte 0,0,192,144

attack0:
        TRIGGER plectrum, pcm_scrape
        RATE 0, down_lo, down_hi
        RATE 1, up_lo, up_hi
        rts
attack1:
        RATE 2, pick_lo, pick_hi
        cpx #22
        bne :+
        ldx #34
:       TONE_B 32
        bit bass
        bpl :+
        lda saw,x
        sta psg+32+11
        lda #12
        sta psg+32+13
:       rts
attack2:
        lda bend_step,x
        sta bend_by
        rts
attack3:
        TONE_B 48
        bit organ
        bpl :+
        lda saw,x
        sta psg+48+11
        lda #10
        sta psg+48+13
:       rts

; Select pages by changing only a high byte while the IRQ is running.
; Reduce the backing under words, leave the instrumental answers loud.
guitar_shape:
        bit guitar
        bmi @open
        cpx #9
        bcs @off
        lda mute_pick,x
        bra @duck
@open:  cpx #92
        bcs @off
        lda open_pick,x
@duck:  ldy flags
        beq :+
        cmp #2
        bcc :+
        dec
:
        rts
@off:   lda #0
        rts

play_band:
        ldx g_age
        jsr guitar_shape
        clc
        adc #>right_take
        sta pickups+1
        cpx #0
        beq :+
        dex
        jsr guitar_shape
        clc
        adc #>left_take
        sta pickups+3
:       ldx b_age
        lda #>bass_take
        cpx #65
        bcs :+
        clc
        adc low_pick,x
:       sta pickups+5
        lda #$3d
        ldy #0
        cpx #35
        bcs @bottom
        cpx #0
        bne :+
        lda #$2d            ; pick scraping the bass string
        ldy #12
        bra @bottom
:       bit bass
        bpl @fret
        lda #$3f
        ldy #16
        bra @bottom
@fret:  ldy #10
        cpx #12
        bcc @bottom
        ldy #8
@bottom:
        sta psg+32+7
        sty psg+32+9

        ldx l_age
        lda #>solo_take
        cpx #81
        bcc :+
        jmp @quiet
:
        clc
        adc high_pick,x
        ldy bar
        cpy #56
        beq @pinch
        cpy #59
        beq @pinch
        cpy #76
        bne @check_end
@pinch: cpx #24
        bcc @full
        clc
        adc #5              ; high_pick steps down 3, 2, 1 on held notes
        bra @full
@check_end:
        cpy #64
        bcc @full
        cpy #68
        bcs @full
        dec
@full:  sta pickups+7
        lda lead
        and #127
        tax
        lda pick_lo,x
        sta rate_lo
        lda pick_hi,x
        sta rate_hi
        ldy l_age
        cpy #8
        bcs @held
        bit lead
        bpl @tuned
@bend:  sec
        lda rate_lo
        sbc bend_by
        sta rate_lo
        bcs :+
        dec rate_hi
:       iny
        cpy #8
        bcc @bend
        bra @tuned
@held:  lda bar
        cmp #63
        bne @shake
        lda in_bar
        cmp #96
        bcc @shake
        cmp #120
        bcs @shake
        sbc #95             ; carry clear, index starts at zero
        tax
        RATE 3, dive_lo, dive_hi
        bra @pad
@shake: cpy #14
        bcc @tuned
        tya
        asl
        and #31
        tax
        lda vib,x
        bpl @raise
        eor #$ff
        inc
        tax
@lower: sec
        lda rate_lo
        sbc rate_hi
        sta rate_lo
        bcs :+
        dec rate_hi
:       dex
        bne @lower
        bra @tuned
@raise: tax
        beq @tuned
:       clc
        lda rate_lo
        adc rate_hi
        sta rate_lo
        bcc :+
        inc rate_hi
:       dex
        bne :--
@tuned: lda rate_lo
        ldy rate_hi
        sei
        sta increment+6
        sty increment+7
        cli
        bra @pad
@quiet: sta pickups+7

@pad:   ldx o_age
        lda #$3d
        ldy #0
        cpx #62
        bcs @wash
        bit organ
        bpl :+
        cpx #19
        bcs :+
        ldy #16
        bra @air
:       ldy #10
        cpx #18
        bcc @air
        ldy #8
        bra @air
@wash:  lda #$2f
        ldx c_age
        cpx #73
        bcs @air
        txa
        lsr
        lsr
        lsr
        eor #$0f
        sec
        sbc #4
        tay
        lda #$2f
@air:   sty psg+48+9
        sta psg+48+7
        ldx s_age
        ldy #0
        cpx #15
        bcs @snare
        lda noise_sweep,x
        sta psg+6
        lda ghost
        bne @snare
        ldy #16
@snare: sty psg+9
        ldy #0
        lda h_age
        cmp #16
        bcs :+
        ldy #16
:       sty psg+16+9
        ldx #6
:       lda g_age,x
        cmp #159
        bcs :+
        inc g_age,x
:       dex
        bpl :--
        rts
noise_sweep:
        .byte 3, 5, 8, 11, 13, 14, 13, 10, 7, 5, 4, 3, 3, 3, 3
