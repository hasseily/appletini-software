; An IRQ every 96 motherboard clocks (~10.63 kHz). The ISR never reads a
; slot. B on each PSG remains available to the hardware sequencer.
        .segment "ZEROPAGE"
old_irq:    .res 2
divider:    .res 1
decimate:   .res 1
previous:   .res 2
        .export decimate
phase:      .res 8
increment:  .res 8
pickups:    .res 8
skin:       .res 2
wires:      .res 2
hat:        .res 2
crash:      .res 2
tom:        .res 2
plectrum:   .res 2
ghost:      .res 1
tom_rate:   .res 1
tom_frac:   .res 1
echo:       .res 2
mix:        .res 1
solo:       .res 1
repeat:     .res 1
bias:       .res 1
carriers:   .res 4
angle:      .res 4
lookup:     .res 2
        .segment "BSS"
tape:       .res SAMPLES*30     ; a dotted eighth with feedback

        .segment "CODE"
        .export sample_irq, carriers, too_slow
; A version string cannot tell the two F1.2.5 slot policies apart.
; Keep touching VIA1 during this test so a write-induced slowdown is visible.
; Let a previous slowdown expire on either side of the only probe read.
drain_window:
        ldy #53
:       ldx #0
:       dex
        bne :-
        dey
        bne :--
        rts
speed_check:
        ; If stores open a short slow window, run the same mixer twice
        ; per IRQ. Low-pass and send the mean in one bus transaction.
        lda #<800
        ldx #>800
        jsr probe
        bvc @fast
        inc decimate
        lda #<2800
        ldx #>2800
        bra probe
@fast:  rts
probe:  pha
        phx
        jsr drain_window
        plx
        pla
        sta T1CL
        stx T1CH
        lda #$7f
        ldy #64
:       sta IER
        ldx #12
:       dex
        bne :-
        dey
        bne :--
        bit IFR
        jmp drain_window        ; preserves V, returns timeout to caller

; Convert an SSI pitch counter to a 16-bit audio phase increment.
oscillator:
        lda #<carrier_lo
        sta lookup
        clc
        lda #>carrier_lo
        adc pitch+1
        sta lookup+1
        ldy pitch
        lda (lookup),y
        pha
        lda lookup+1
        clc
        adc #5
        sta lookup+1
        lda (lookup),y
        tay
        pla
        rts
        .assert carrier_hi-carrier_lo = 1280, error, "carrier table spacing"

install_dsp:
        lda #<tape
        sta echo
        lda #>tape
        sta echo+1
        lda #SAMPLES
        sta divider
        ; Borrow only the IRQ vector, leave all of ProDOS in place.
        bit $c083
        bit $c083
        lda $fffe
        sta old_irq
        lda $ffff
        sta old_irq+1
        lda #<sample_irq
        sta $fffe
        lda #>sample_irq
        sta $ffff
        bit $c080           ; protect the language card, RAM still visible
        rts
remove_dsp:
        bit $c083
        bit $c083
        lda old_irq
        sta $fffe
        lda old_irq+1
        sta $ffff
        bit $c082
        rts

; Saturating signed addition keeps loud combinations from wrapping.
.macro ADD_SAMPLE operand
        .local done
        clc
        adc operand
        bvc done
        lda #$80
        bcc :+
        bra done
:       dec
done:
.endmacro

; Keep a zero high byte on stopped voices. The tom's fractional pointer
; runs at 1, ~3/4 or ~9/16 speed. Quiet grace notes share the snare sample.
.macro DRUM ptr, stop
        .local done, forward, loud
        lda ptr+1
        beq done
        lda (ptr)
        .if .xmatch({ptr},{wires})
        ldx ghost
        beq loud
        cmp #$80
        ror
        cmp #$80
        ror
loud:
        .endif
        ADD_SAMPLE mix
        sta mix
        .if .xmatch({ptr},{tom})
        lda tom_rate
        beq forward
        clc
        adc tom_frac
        sta tom_frac
        bcc done
forward:
        .endif
        inc ptr
        bne :+
        inc ptr+1
:       lda ptr
        cmp #<stop
        bne done
        lda ptr+1
        cmp #>stop
        bne done
        stz ptr+1
done:
.endmacro

.macro STRING n
        clc
        lda phase+2*n
        adc increment+2*n
        sta phase+2*n
        lda phase+2*n+1
        adc increment+2*n+1
        sta phase+2*n+1
        tay
        lda (pickups+2*n),y
.endmacro

sample_irq:
        pha
        phx
        phy
        lda decimate
        beq @direct
        jsr synth
        stx previous
        sty previous+1
        jsr synth
        txa
        clc
        adc previous
        ror
        tax
        tya
        clc
        adc previous+1
        ror
        tay
        bra @send
@direct:
        jsr synth
@send:   lda #$40
        sta IFR
        ; Latch A on all four AYs. A single address and common strobe
        ; serve both VIAs, with independent left and right amplitude data.
        .repeat 2, n
        lda #8+n*2
        sta BOTH+15
        lda #7
        sta BOTH
        lda #4
        sta BOTH
        .if n = 0
        lda dac_a,x
        sta VIA0+15
        lda dac_a,y
        .else
        lda dac_c,x
        sta VIA0+15
        lda dac_c,y
        .endif
        sta VIA1+15
        lda #6
        sta BOTH
        lda #4
        sta BOTH
        .endrepeat
        ply
        plx
        pla
        rti

synth:  dec divider
        bne :+
        lda #SAMPLES
        sta divider
        inc pending
:       STRING 2
        sta mix
        bit flags
        bvc @kit
        ; The product of both live speech-pitch carriers. One sideband
        ; drops through DC as the two vocal pitches trade places.
        .repeat 2, n
        clc
        lda angle+2*n
        adc carriers+2*n
        sta angle+2*n
        lda angle+2*n+1
        adc carriers+2*n+1
        sta angle+2*n+1
        .endrepeat
        sec
        lda angle+1
        sbc angle+3
        tax
        clc
        lda angle+1
        adc angle+3
        tay
        sec
        lda cosine,x
        sbc cosine,y
        clc
        adc mix
        sta mix
@kit:   DRUM skin, end_kick
        DRUM wires, end_snare
        DRUM hat, end_hat
        DRUM crash, end_crash
        DRUM tom, end_tom
        DRUM plectrum, end_scrape

        STRING 3
        sta solo
        lda (echo)
        bpl :+
        clc
        adc #1
:       cmp #$80
        ror
        sta repeat
        clc
        adc solo
        sta (echo)
        inc echo
        bne :+
        inc echo+1
:       lda echo
        cmp #<(tape + SAMPLES*30)
        bne @guitars
        lda echo+1
        cmp #>(tape + SAMPLES*30)
        bne @guitars
        lda #<tape
        sta echo
        lda #>tape
        sta echo+1

@guitars:
        ; Pan the direct lead right and the delay return left. Each side
        ; also gets a separate rhythm take plus the centered rhythm section.
        STRING 0
        ADD_SAMPLE solo
        ADD_SAMPLE mix
        eor #$80
        tax
        STRING 1
        ADD_SAMPLE repeat
        ADD_SAMPLE mix
        eor #$80
        tay
        ; Slew the DC bias on startup and before the final AY reset.
        bit flags
        bmi @mute
        lda mode
        cmp #1
        beq @mute
        lda bar
        cmp #BARS-1
        bcc @up
        lda in_bar
        cmp #128
        bcc @dac
        lda bias
        beq @mute
        dec bias
        bra @mute
@up:    lda bias
        bmi @dac
        inc bias
@mute:  ldx bias
        ldy bias
@dac:   rts
