; IRON WIRE selector. Keep the menu in $0800..$0BFF for quick switching
; after the player clears its own workspace and takes over $2000..$BEFE.
        .setcpu "65C02"
        .export choose, menu
        .segment "CODE"
        .org $2000
        sei
        cld
        sta $c000
        sta $c002
        sta $c004
        sta $c006
        sta $c008
        ldx #0
:       .repeat 4, page
        lda source+256*page,x
        sta $0800+256*page,x
        .endrepeat
        inx
        bne :-
        jmp menu
source:
        .org $0800
MLI     = $bf00
target  = $80
.define ROW(n) $400 + ((n) .mod 8) * $80 + ((n) / 8) * $28

menu:   sei
        cld
        ldx #$ff
        txs
        sta $c00c
        sta $c00e
        sta $c051
        sta $c052
        sta $c054
        lda #1
        sta $c029
        ldx #39
column: lda #$a0
        .repeat 24, n
        .if n <> 0 .and (n < 2 .or n > 8) .and n <> 10 .and n <> 13 .and n <> 16 .and n <> 19 .and n <> 20 .and n <> 22
        sta ROW(n),x
        .endif
        .endrepeat
        lda header,x
        sta ROW(0),x
        lda title,x
        sta ROW(10),x
        lda classic,x
        sta ROW(13),x
        lda live,x
        sta ROW(16),x
        lda note,x
        sta ROW(19),x
        lda slot,x
        sta ROW(20),x
        lda exit_key,x
        sta ROW(22),x
        lda mark,x
        .repeat 7, n
        asl
        tay
        lda #$20
        bcc :+
        ora #$80
:       sta ROW(2+n),x
        tya
        .endrepeat
        dex
        bmi :+
        jmp column

:       sta $c010
choose: lda $c000
        bpl choose
        sta $c010
        and #$7f
        cmp #$1b
        bne :+
        jsr MLI
        .byte $65
        .word quit_params
        bra choose
:       sec
        sbc #'1'
        cmp #2
        bcs choose
        asl
        tax
        stx selection
        lda paths,x
        sta open_path
        lda paths+1,x
        sta open_path+1
        lda sizes,x
        sta requested
        lda sizes+1,x
        sta requested+1
        ldx #39
:       lda loading,x
        sta ROW(10),x
        dex
        bpl :-
        jsr MLI
        .byte $c8
        .word open_params
        bcc :+
        jmp error
:       lda file_ref
        sta eof_params+1
        sta read_params+1
        sta close_params+1
        jsr MLI
        .byte $d1
        .word eof_params
        bcs reject
        lda length+2
        bne reject
        lda length+1
        cmp requested+1
        bne reject
        lda length
        cmp requested
        beq :+
reject: sec
        bra close_file
:       jsr MLI
        .byte $ca
        .word read_params
close_file:
        php
        jsr MLI
        .byte $cc
        .word close_params
        bcc :+
        plp
        bra error
:       plp
        bcs error
        lda actual
        cmp requested
        bne error
        lda actual+1
        cmp requested+1
        bne error

; Redirect only the final ProDOS QUIT to the resident menu. The files
; themselves still quit to ProDOS when launched directly.
        ldx selection
        lda exits,x
        sta target
        lda exits+1,x
        sta target+1
        ; A same-length replacement player can have a different layout.
        ; Check both sites on disk load before entering the player.
        ldy #3
:       lda (target),y
        cmp exit_code,y
        bne error
        dey
        bpl :-
        ldy #2
:       lda return_jump,y
        sta (target),y
        dey
        bpl :-
        lda captions,x
        sta target
        lda captions+1,x
        sta target+1
        ldy #3
:       lda (target),y
        cmp old_caption,y
        bne error
        lda back,y
        sta (target),y
        dey
        bpl :-
        jmp $2000
return_jump:
        jmp menu
exit_code:
        jsr MLI
        .byte $65

error:  ldx #39
:       lda retry,x
        sta ROW(10),x
        dex
        bpl :-
        jmp choose

selection: .byte 0
paths:  .word slow, fast
slow:   .byte .strlen("WIRE1.SYSTEM"), "WIRE1.SYSTEM"
fast:   .byte .strlen("WIRE33.SYSTEM"), "WIRE33.SYSTEM"
open_params: .byte 3
open_path: .word 0, $1c00   ; ProDOS file buffer
file_ref: .byte 0
eof_params: .byte 2, 0
length: .byte 0, 0, 0
read_params: .byte 4, 0
        .word $2000
requested: .word 0
actual: .word 0
close_params: .byte 1, 0
quit_params: .byte 4, 0, 0, 0, 0, 0, 0
        .include "menu.inc"

.macro PRINT str, inverse
        .repeat .strlen(str), n
        .byte (.strat(str,n) & ($7f - inverse*$40)) | ($80 - inverse*$80)
        .endrepeat
.endmacro
old_caption: PRINT "QUIT", 0
back:     PRINT "MENU", 0
header:   PRINT " SLOT 4    NATIVE PHASOR    2 X SSI-263 ", 0
title:    PRINT "            CHOOSE YOUR MIX             ", 1
classic:  PRINT "    ", 0
          PRINT " 1 ", 1
          PRINT "    1 MHZ           CLASSIC MIX  ", 0
live:     PRINT "    ", 0
          PRINT " 2 ", 1
          PRINT "   33 MHZ / TURBO   LIVE DSP MIX ", 0
note:     PRINT "     SET CPU SPEED BEFORE STARTING      ", 0
slot:     PRINT "     MIX 2 NEEDS FAST SLOT 4 WRITES     ", 0
exit_key: PRINT "           ", 0
          PRINT " ESC ", 1
          PRINT "  QUIT TO PRODOS        ", 0
loading:  PRINT "            LOADING PLAYER              ", 1
retry:    PRINT "     DISK ERROR    1 OR 2 TO RETRY      ", 1
        .assert *-header = 9*40, error, "menu widths"
        .assert * <= $0c00, error, "selector overlaps the player"
