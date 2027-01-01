; AY0   root / fifth / snare wires     AY1   octave / lead / hats
; AY2   bass / echo / kick             AY3   counterline / crash or tom / shell
; The accelerated mix is arranged separately in electric.inc.
        .segment "ZEROPAGE"
guitar:  .res 1
bass:    .res 1
lead:    .res 1
organ:   .res 1
kit:     .res 1
duck:    .res 1
g_age:   .res 1
b_age:   .res 1
l_age:   .res 1
o_age:   .res 1
k_age:   .res 1
s_age:   .res 1
h_age:   .res 1
c_age:   .res 1
t_age:   .res 1
ghost:   .res 1
del_pos: .res 1
volume:  .res 1
delta:   .res 1

        .segment "BSS"
del_lo:  .res 30
del_hi:  .res 30
del_amp: .res 30

        .segment "CODE"
.macro TONE reg
        lda period_lo,x
        sta psg+reg
        lda period_hi,x
        sta psg+reg+1
.endmacro
.macro AGE addr
        lda addr
        cmp #159
        bcs :+
        inc addr
:
.endmacro
; Saturating attenuation, with an extra step of headroom under the vocals.
.macro LEVEL drop
        .local out
        sec
        sbc duck
        .if drop
        bcc out
        sbc #drop
        .endif
out:    bcs :+
        lda #0
:
.endmacro

init_band:
        lda #159
        ldx #8
:       sta g_age,x
        dex
        bpl :-
        lda #$ff
        .repeat 4, i
        sta psg+16*i+13
        .endrepeat
        lda #$1c            ; A+B tone, C noise
        sta psg+7
        sta psg+16+7
        lda #$38
        sta psg+32+7
        lda #$2a            ; A+C tone, B noise
        sta psg+48+7
        lda #3
        sta psg+16+6
        lda #1
        sta psg+32+6
        sta psg+48+6
        rts

new_row:
        ; Zero means hold, one cuts, bit 7 selects an instrument articulation.
        ldy #0
        .repeat 4, i
        lda (pattern),y
        beq :++
        sta guitar+i
        stz g_age+i
        cmp #1
        bne :+
        lda #159
        sta g_age+i
:       jsr .ident(.sprintf("attack%d",i))
:       iny
        .endrepeat
        lda (pattern),y
        sta kit
        iny
        lda (pattern),y
        sta flags
        and #1
        sta duck
        clc
        lda pattern
        adc #6
        sta pattern
        bcc :+
        inc pattern+1
:       lda kit
        and #1
        beq :+
        stz k_age
:       lda kit
        and #$82
        beq :+
        stz s_age
        and #2
        eor #2
        sta ghost
        ; An independent, single-shot envelope on the noise source.
        lda #<1340
        sta psg+11
        lda #>1340
        sta psg+12
        stz psg+13
:       lda kit
        and #$0c
        beq @no_hat
        stz h_age
        and #8
        beq @closed
        lda #<1530
        ldx #>1530
        bra @hat
@closed:
        lda #<315
        ldx #>315
@hat:   sta psg+16+11
        stx psg+16+12
        stz psg+16+13
@no_hat:
        lda kit
        and #16
        beq :+
        stz c_age
        lda #159
        sta t_age
:       lda kit
        and #96
        beq :+
        lsr
        lsr
        lsr
        lsr
        lsr
        tax
        lda tom_pitch,x
        tax
        TONE 50
        stz t_age
        lda #159
        sta c_age
:       rts
tom_pitch: .byte 0,53,48,43

attack0:
        lda guitar
        and #127
        tax
        TONE 0
        txa
        clc
        adc #7
        tax
        TONE 2
        txa
        clc
        adc #5
        tax
        ; Slightly flat octave string, panned opposite the root.
        lda period_lo,x
        clc
        adc detune,x
        sta psg+16
        lda period_hi,x
        adc #0
        sta psg+17
        rts

attack1:
        lda bass
        and #127
        cmp #22             ; fold Bb0 up, below native AY range
        bne :+
        lda #34
:       tax
        TONE 32
        bit bass
        bpl :+
        lda saw,x
        sta psg+32+11
        lda #12             ; sawtooth at the fundamental
        sta psg+32+13
:       rts
attack2:
        lda lead
        and #127
        tax
        TONE 18
        rts
attack3:
        lda organ
        and #127
        tax
        TONE 48
        bit organ
        bpl :+
        lda saw,x           ; triangle at half frequency gates a square
        sta psg+48+11
        lda #10
        sta psg+48+13
:       rts

play_band:
        ldx g_age
        bit guitar
        bmi @ring
        lda chug_env,x
        bra @power
@ring:  lda chord_env,x
@power:
        LEVEL 0
        sta psg+8
        sec
        sbc #1
        bcs :+
        lda #0
:       sta psg+9
        cpx #0              ; late pick on the third string
        bne :+
        lda #0
:       sta psg+16+8
        AGE g_age

        lda #$38
        ldx b_age
        cpx #1
        bcs :+
        and #$f7            ; burst of pick noise
:       sta psg+32+7
        bit bass
        bpl @pure
        cpx #35
        bcs @pure
        ora #9              ; hear the envelope itself
        sta psg+32+7
        lda #16
        bra store_bass
@pure:  lda bottom_env,x
        LEVEL 0
store_bass:  sta psg+32+8
        AGE b_age

        ldx l_age
        lda pick_env,x
        LEVEL 0
        sta psg+16+9
        beq @delay
        ldy #0
        cpx #12
        bcs @vibrato
        bit lead
        bpl @straight
        ldy bend,x
        bra @straight
@vibrato:
        txa
        and #15
        tax
        ldy vib,x
@straight:
        sty delta
        tya
        asl
        lda #0
        sbc #0
        eor #$ff
        sta volume
        lda lead
        and #127
        tax
        clc
        lda period_lo,x
        adc delta
        sta psg+18
        lda period_hi,x
        adc volume
        sta psg+19
@delay:
        ldx del_pos
        lda del_lo,x
        sta psg+34
        lda del_hi,x
        sta psg+35
        lda del_amp,x
        sta psg+32+9
        lda psg+18
        sta del_lo,x
        lda psg+19
        sta del_hi,x
        lda psg+16+9
        sec
        sbc #5
        bcs :+
        lda #0
:       sta del_amp,x
        inx
        cpx #30
        bcc :+
        ldx #0
:       stx del_pos
        AGE l_age

        ldx o_age
        bit organ
        bpl :+
        cpx #20
        bcs :+
        lda #16
        bra store_aux
:       lda glass_env,x
        LEVEL 0
store_aux:   sta psg+48+8
        AGE o_age

        ldx s_age
        cpx #16
        bcs :+
        lda snare_noise,x
        sta psg+6
:       lda ghost
        beq :+
        lda wire_env,x
        lsr
        bra @snare
:       lda #16
@snare: sta psg+10
        lda #0
        ldx h_age
        cpx #20
        bcs :+
        lda #16
:       sta psg+16+10
        ldx k_age
        cpx #21
        bcs :+
        lda kick_lo,x
        sta psg+36
        lda kick_hi,x
        sta psg+37
        lda kick_amp,x
        sta psg+32+10
:       ldx s_age
        cpx #16
        bcs :+
        lda shell_lo,x
        sta psg+52
        lda shell_hi,x
        sta psg+53
        lda shell_amp,x
        sec
        sbc ghost
        bcs @body
        lda #0
@body:  sta psg+48+10
:
        AGE k_age
        AGE s_age
        AGE h_age

        lda #$2a
        ldx t_age
        cpx #24
        bcs @crash
        eor #$12            ; B tone instead of B noise
        sta psg+48+7
        lda tom_env,x
        bra @metal
@crash: sta psg+48+7
        ldx c_age
        lda cymbal_env,x
@metal: sta psg+48+9
        AGE c_age
        AGE t_age
        rts
