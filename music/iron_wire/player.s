; Iron Wire. ProDOS SYS, slot 4 native Phasor. Code and patterns stay in RAM.
        .setcpu "65C02"
        .include "music.inc"
        .export mode, flags, stopped, psg, vo_note, vo_ctl
        .export stage_mark, stage_keys, quit, start, ready, finished, cleanup, missing, bar, step, late, clock_tick

VIA0    = $c410
VIA1    = $c480
BOTH    = $c490             ; same transaction on both VIAs
SSI0    = $c420
SSI1    = $c440
SSIB    = $c460
T1CL    = VIA1+4
T1CH    = VIA1+5
ACR     = VIA1+11
IFR     = VIA1+13
IER     = VIA1+14
.if FAST
LATCH   = SAMPLE_TICKS - 2
.else
LATCH   = SAMPLE_TICKS * SAMPLES - 2
.endif

        .segment "ZEROPAGE"
pattern: .res 2
voice0:  .res 2
voice1:  .res 2
bar:     .res 1
step:    .res 1
substep: .res 1
in_bar:  .res 1
pending: .res 1
mode:    .res 1             ; 0 full mix, 1 vocals only, 2 band only
flags:   .res 1             ; bit 7 vocal break, bit 6 cross-modulation
late:    .res 1
clock_tick: .res 2
pitch:   .res 2

        .segment "BSS"
; Four 16-byte pages of registers. R13 is an event (negative means no trigger).
psg:     .res 64
old:     .res 64

        .segment "CODE"
start:  sei
        cld
        ldx #$ff
        txs
        sta $c000
        sta $c002
        sta $c004
        sta $c006
        sta $c008
        sta $c00c
        sta $c00e
        sta $c051
        sta $c052
        sta $c054
        lda #1
        sta $c029
        sta $c010
restart:
        ; Clear our private workspace, including the delay line.
        ldx #0
        lda #0
:       .repeat 16, page
        sta $1000+256*page,x
        .endrepeat
        inx
        bne :-
        ldx #$6f
:       stz $80,x
        dex
        bpl :-
        sta $c0cd           ; clear mode and select native (5)
        ; Distinguish native address decoding from a plain Mockingboard.
        lda #$5a
        sta VIA0+6
        lda #$a5
        sta $c406           ; aliases VIA0 in compatibility mode only
        lda VIA0+6
        cmp #$5a
        bne missing
        lda #$a5
        sta VIA1+6
        cmp VIA1+6
        bne missing
        jsr init_card
        jsr draw_stage
.if FAST
        jsr speed_check
        bvc :+
        lda #$80
        sta SSIB+3
        sta $c0c8
        jmp too_slow
:
.endif
        jsr init_band
        jsr load_bar
        jsr show_bar
        jsr flush
.if FAST
        jsr install_dsp
.endif
        lda #$40
        sta ACR
        lda #<LATCH
.if FAST
        ldx z:decimate
        beq :+
        lda #<(2*SAMPLE_TICKS-2)
:       .assert 2*SAMPLE_TICKS <= 257, error, "slow write timer"
.endif
        sta T1CL
        lda #>LATCH
        sta T1CH
.if FAST
        lda #$c0
        sta IER
        cli
.endif
        bra ready

missing:
        sta $c0c8
        jsr draw_stage
        jsr show_error
        jmp stopped

; The 1 MHz version uses no interrupts. The fast version never reads a slot
; register while playing. A foreground tick consumes exactly SAMPLES audio IRQs.
ready:
.if FAST
        lda pending
        beq ready
        dec pending
.else
        bit IFR
        bvc ready
        lda #$40
        sta IFR
.endif
        inc clock_tick
        bne :+
        inc clock_tick+1
:       lda substep
        bne :+
        jsr new_row
        jsr show_step
:       jsr sing_left
        jsr sing_right
        jsr play_band
        bit flags
        bmi @mute
        lda mode
        cmp #1
        bne @play
@mute:  .repeat 4, i
        stz psg+16*i+8
        stz psg+16*i+9
        stz psg+16*i+10
        .endrepeat
@play:  jsr flush
        lda in_bar          ; stagger screen updates away from attack bursts
        cmp #1
        bne :+
        jsr show_bar
:       inc in_bar
        inc substep
        lda substep
        cmp #10
        bne check_time
        stz substep
        inc step
        lda step
        cmp #16
        bne check_time
        stz step
        stz in_bar
        inc bar
        lda bar
        cmp #BARS
        beq complete
        jsr load_bar
check_time:
.if FAST
        lda pending
        beq :+
.else
        bit IFR
        bvc :+
.endif
        lda #1              ; sticky overrun flag for the verification harness
        sta late
:       lda $c000
        bmi :+
        jmp ready
:       sta $c010
        and #$7f
        cmp #$1b
        beq quit_playing
        and #$df
        cmp #'M'
        bne :+
        jsr switch_mix
        jmp ready
:       cmp #'R'
        beq :+
        jmp ready
:
        jsr cleanup
        jmp restart

complete:
        jsr cleanup
        jsr show_end
finished:
stopped:
        lda $c000
        bpl stopped
        sta $c010
        and #$7f
        cmp #$1b
        beq quit
        and #$df
        cmp #'R'
        bne stopped
        jmp restart

quit_playing:
        jsr cleanup
quit:   jsr $bf00
        .byte $65
        .word params
        bra stopped
params: .byte 4,0,0,0,0,0,0

cleanup:
        sei
        lda #$7f
        sta IER
        stz ACR
        sta IFR
.if FAST
        jsr remove_dsp
.endif
        lda #$80
        sta SSIB+3
        stz BOTH
        lda #$0c
        sta BOTH
        sta $c0c8
        rts

init_card:
        lda #$7f
        sta BOTH+14
        sta BOTH+13
        stz BOTH+11
        lda #$ff
        sta BOTH+3
        lda #$1f
        sta BOTH+2
        stz BOTH
        lda #$0c
        sta BOTH
        ; Latch immediate inflection, then mask speech IRQs while retaining
        ; the mode. CTL stays low for the whole performance.
        lda #$80
        sta SSIB+3
        sta SSIB
        stz SSIB+1
        stz SSIB+2
        lda #230
        sta SSIB+4
        stz SSIB+3
        lda #$80
        sta SSIB+3
        stz SSIB
        stz SSIB+3
        rts

load_bar:
        lda bar
        asl
        tax
        .repeat 2, i
        lda band+i,x
        sta pattern+i
        lda left_voice+i,x
        sta voice0+i
        lda right_voice+i,x
        sta voice1+i
        .endrepeat
        rts

; Each transaction latches a fresh register. Only the six stores must be
; atomic with respect to the sample IRQ, which uses the same pair of ports.
.macro SEND bank, base, idle
        .local loop, write, next
        ldx #0
        ldy #idle
loop:   lda psg+bank,x
        cpx #13
        bne :+
        lda psg+bank+13
        bmi next
        pha
        lda #$ff
        sta psg+bank+13
        pla
        bra write
:       cmp old+bank,x
        beq next
        sta old+bank,x
write:
.if FAST
        php
        sei
.endif
        stx base+15
        pha
        lda #idle|3
        sta base
        sty base
        pla
        sta base+15
        lda #idle|2
        sta base
        sty base
.if FAST
        plp
.endif
next:   inx
        cpx #14
        bne loop
.endmacro
flush:
        SEND 0,  VIA0, $0c
        SEND 16, VIA1, $0c
        SEND 32, VIA0, $14
        SEND 48, VIA1, $14
        rts

.if FAST
        .include "dsp.inc"
.endif
        .include "voices.inc"
.if FAST
        .include "electric.inc"
.else
        .include "band.inc"
.endif
        .include "stage.inc"
