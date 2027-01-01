; IRON WIRE, 40 columns on text page 1. All stores stay in the visible
; 40 bytes of a row. Leave the screen holes and the character set alone.
.define WIRE_ROW(n) $400 + ((n) .mod 8) * $80 + ((n) / 8) * $28
        .assert BARS >= 1 .and BARS <= 99, error, "two-digit bar display"
        .segment "ZEROPAGE"
stage_src:      .res 2

        .segment "BSS"
section_pad:    .res BARS
left_pad:       .res BARS
right_pad:      .res BARS
last_column:    .res 1

        .segment "CODE"
; 26-column fields. Measure once before the timer starts. Pad 13 means
; the lane is empty, so even a one-letter cue will light the socket.
.macro STAGE_MEASURE lines, pad
        .local scan
        lda lines,y
        sta stage_src
        lda lines+1,y
        sta stage_src+1
        phy
        ldy #$ff
scan:   iny
        lda (stage_src),y
        bne scan
        tya
        eor #$ff
        clc
        adc #27                 ; 26 - length
        lsr
        sta pad,x
        ply
.endmacro

draw_stage:
        ldx #39
@page:  lda #$a0
        .repeat 24, n
        .if n <> 0 .and (n < 2 .or n > 8) .and n <> 10 .and n <> 18 .and n <> 22
        sta WIRE_ROW(n),x
        .endif
        .endrepeat
        lda stage_header,x
        sta WIRE_ROW(0),x
        .repeat 7, n
        lda stage_mark+40*n,x
        sta WIRE_ROW(n+2),x
        .endrepeat
        lda stage_band,x
        sta WIRE_ROW(10),x
        lda stage_ruler,x
        sta WIRE_ROW(18),x
        lda stage_keys,x
        sta WIRE_ROW(22),x
        dex
        bpl @page
        lda #$cc                ; L
        sta 2+WIRE_ROW(13)
        lda #$d2                ; R
        sta 37+WIRE_ROW(15)
        lda #3
        sta last_column
        ldx #0
        ldy #0
stage_width:
        STAGE_MEASURE section_text, section_pad
        STAGE_MEASURE left_text, left_pad
        STAGE_MEASURE right_text, right_pad
        iny
        iny
        inx
        cpx #BARS
        bcc stage_width
        rts

; Replace a whole field in one pass. No clear between lines or on held words.
.macro STAGE_LINE lines, pad, row, inverse
        .local dest, blank, margin, copy, next, tail, done
        dest = 7+WIRE_ROW(row)
        blank = $a0 - inverse*$80
        lda bar
        asl
        tax
        lda lines,x
        sta stage_src
        lda lines+1,x
        sta stage_src+1
        ldy bar
        ldx pad,y
        beq copy
        lda #blank
        .if !inverse
        cpx #13                 ; dotted line for a silent socket
        bne margin
        ldx #25
:       lda stage_rest,x
        sta dest,x
        dex
        bpl :-
        bra done
        .endif
margin: sta dest-1,x
        dex
        bne margin
        ldx pad,y
copy:   ldy #0
next:   lda (stage_src),y
        beq tail
        .if inverse
        and #$3f
        .else
        ora #$80
        .endif
        sta dest,x
        inx
        iny
        bra next
tail:   cpx #26
        beq done
        lda #blank
        sta dest,x
        inx
        bra tail
done:
.endmacro

show_bar:
        STAGE_LINE section_text, section_pad, 10, 1
        STAGE_LINE left_text, left_pad, 13, 0
        STAGE_LINE right_text, right_pad, 15, 0
        lda bar
        inc
        ldx #'0'
@digit: cmp #10
        bcc @units
        sbc #10
        inx
        bra @digit
@units: ora #'0'
        stx 1+WIRE_ROW(10)
        sta 2+WIRE_ROW(10)
        rts

; The lit step moves on every sixteenth. The two socket chevrons pulse
; on the quarter only when the corresponding bar contains a vocal cue.
show_step:
        jsr stage_unlight
        ldx step
        ldy stage_columns,x
        sty last_column
        lda stage_ruler,y
        and #$3f
        sta WIRE_ROW(18),y
        lda #$de                ; ^
        sta WIRE_ROW(19),y
        txa
        and #3
        tay
        ldx bar
        lda left_pad,x
        cmp #13
        bcs @right
        lda stage_pulse,y
        sta 4+WIRE_ROW(13)
@right: lda right_pad,x
        cmp #13
        bcs @done
        lda stage_pulse,y
        eor #2                  ; > to <
        sta 35+WIRE_ROW(15)
@done:  rts

stage_unlight:
        ldy last_column
        lda stage_ruler,y
        sta WIRE_ROW(18),y
        lda #$a0
        sta WIRE_ROW(19),y
        sta 4+WIRE_ROW(13)
        sta 35+WIRE_ROW(15)
        rts

show_error:
        ldx #39
:       lda stage_missing,x
        sta WIRE_ROW(10),x
        dex
        bpl :-
        rts

show_end:
        jsr stage_unlight
        ldx #3
:       lda stage_stop,x
        sta 35+WIRE_ROW(10),x
        dex
        bpl :-
        rts

stage_columns:
        .byte 3,5,7,9, 12,14,16,18, 21,23,25,27, 30,32,34,36
stage_pulse:
        .byte $3e,$be,$be,$be

; Encode the logotype as inverse spaces. Text is stored pre-encoded too.
.macro STAGE_PRINT string, inverse
        .repeat .strlen(string), n
        .byte (.strat(string,n) & ($7f - inverse*$40)) | ($80 - inverse*$80)
        .endrepeat
.endmacro
.macro STAGE_INK string
        .assert .strlen(string) = 40, error, "title width"
        .repeat 40, n
        .if .strat(string,n) = '#'
        .byte $20
        .else
        .byte $a0
        .endif
        .endrepeat
.endmacro
stage_header:
        .if FAST
        STAGE_PRINT " PHASOR     4 AY + 2 SSI-263     33 MHZ ", 0
        .else
        STAGE_PRINT " PHASOR     4 AY + 2 SSI-263      1 MHZ ", 0
        .endif
stage_mark:
        STAGE_INK " # ###  #### #   #    #   # # ###  #### "
        STAGE_INK " # #  # #  # ##  #    #   # # #  # #    "
        STAGE_INK " # #  # #  # ##  #    #   # # #  # #    "
        STAGE_INK " # ###  #  # # # #    # # # # ###  ###  "
        STAGE_INK " # ##   #  # #  ##    # # # # ##   #    "
        STAGE_INK " # # #  #  # #  ##    # # # # # #  #    "
        STAGE_INK " # #  # #### #   #    ## ## # #  # #### "
stage_band:
        STAGE_PRINT " 01/", 1
        .byte '0' + BARS/10, '0' + BARS .mod 10
        STAGE_PRINT "                             PLAY ", 1
stage_ruler:
        STAGE_PRINT "   1 . . .  2 . . .  3 . . .  4 . . .   ", 0
stage_keys:
        .byte $a0
        STAGE_PRINT " R ", 1
        STAGE_PRINT " REPLAY    ", 0
        STAGE_PRINT " M ", 1
        STAGE_PRINT " MIX       ", 0
        STAGE_PRINT " ESC ", 1
        STAGE_PRINT " QUIT ", 0
stage_missing:
        STAGE_PRINT "      NO NATIVE PHASOR IN SLOT 4        ", 1
stage_stop:
        STAGE_PRINT "DONE", 1
        .assert stage_stop-stage_header = 12*40, error, "stage widths"
stage_rest:
        STAGE_PRINT "  .  .  .  .  .  .  .  .  ", 0

; The M key changes monitoring only. Both synth engines keep their place.
switch_mix:
        inc mode
        lda mode
        cmp #3
        bcc :+
        stz mode
:       lda mode
        cmp #2
        bne @live
        stz SSIB+3
        bra @label
@live:  lda vo_ctl
        sta SSI0+3
        lda vo_ctl+1
        sta SSI1+3
@label: lda mode
        asl
        asl
        tax
        ldy #0
:       lda mix_label,x
        sta 35+WIRE_ROW(10),y
        inx
        iny
        cpy #4
        bne :-
        rts
mix_label:
        STAGE_PRINT "PLAYVOX BAND", 1
.if FAST
too_slow:
        ldx #39
:       lda stage_speed,x
        sta WIRE_ROW(10),x
        lda stage_fix,x
        sta WIRE_ROW(13),x
        dex
        bpl :-
        jmp stopped
stage_speed:
        STAGE_PRINT "   SLOW SLOT 4 - USE 33 MHZ OR TURBO    ", 1
stage_fix:
        STAGE_PRINT " FAST PHASOR WRITES REQUIRED - R RETRY  ", 0
        .assert *-stage_speed = 80, error, "speed warning widths"
.endif
.undefine WIRE_ROW
