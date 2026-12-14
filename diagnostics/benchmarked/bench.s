.setcpu "6502"
.segment "CODE"
.org $2000
.repeat 95, I
    .charmap I+32, I+160
.endrepeat
.macro message addr
    ldx #>addr
    ldy #<addr
    jsr printCSTRING
.endmacro
; Time to read a file in 8-bits
; (c) 2013-2026, Brutal Deluxe Software
; v1.1: - take less text space to see all results on one page
; v2 - 20260330 - Uses Brutal Timer & LongDivide & Int2Dec routines & buffer size
; (c) 2026, Brutal Deluxe Software
; Appletini edition. See README.md for the upstream source and changes.
ptrPREFIX = $280
ptrONLINE = $1000
ptrBLOCK = $1000
ptrBUFFER = $3000
lenWRITE = 32768
proBUFFER = $b800
PRODOS = $bf00
BASIC = $e000
KBD = $c000
CLR80VID = $c00c
KBDSTROBE = $c010
INIT = $FB2F
HOME = $FC58
RDKEY = $FD0C
PRBYTE = $FDDA
COUT = $FDED
SETNORM = $FE84
SETKBD = $FE89
    lda PRODOS
    cmp #$4c
    beq onP8
    jmp BASIC
onP8:
    cld
    lda $bf30
    sta launchUnit
    lda $fbb3
    cmp #6
    beq lowerOK
    lda #$80
    sta fgCASE
lowerOK:
    sta CLR80VID
    jsr INIT
    jsr SETNORM
    jsr SETKBD
    jsr HOME
    jsr $c300
    jsr sample
    bcc mainLOOP
    message noClock
    message strBYE
    jsr translateKEY
    jmp doQUIT
mainLOOP:
    lda #0
    sta fgCANCEL
    jsr HOME
    message strINTRO
    jsr translateKEY
    cmp #$b1
    bne noCREATE
    jmp doFCREATE
noCREATE:
    cmp #$b2
    bne noFREAD
    jmp doFREAD
noFREAD:
    cmp #$b3
    bne noBREAD
    jmp doBREADtrois
noBREAD:
    cmp #$b4
    bne noDRIVER
    jmp doDriver
noDRIVER:
    cmp #$b5
    bne noRRC
    jmp setRRC
noRRC:
    cmp #$d1
    beq doQUIT
    jmp mainLOOP
mainNEXT:
    message strBYE
    jsr translateKEY
    jmp mainLOOP
doQUIT:
    jsr PRODOS
    .byte $65
    .word proQUIT
    .byte 0,$bd
setRRC:
    message strRRC
    jsr translateKEY
    cmp #$b1
    bcc exitRRC
    cmp #$b7+1
    bcs exitRRC
    sec
    sbc #$b1
    sta theRRC
exitRRC:
    jmp mainLOOP

.include "fileio.inc"
.include "blocks.inc"
.include "clock.inc"

checkCANCEL:
    lda KBD
    bpl check2
    sta KBDSTROBE
    cmp #$83
    beq check1
    cmp #$9b
    bne check2
check1:
    message strCANCEL
    inc fgCANCEL
    sec
    rts
check2:
    clc
    rts
displayWHEEL:
    inc indexWHEEL
    lda indexWHEEL
    and #%00000011
    tax
    lda strWHEEL,x
    sta $426
    rts
indexWHEEL:
    .byte $ff
strWHEEL:
    .byte "|/-\"
printCSTRING:
    sty pcs1+1
    stx pcs1+2
pcs1:
    lda $ffff
    beq pcs3
    cmp #$a3
    bne pcs1a
    jsr pcsRRC
    jmp pcs2a
pcs1a:
    bit fgCASE
    bpl pcs2
    tax
    lda tblKEY,x
pcs2:
    jsr COUT
pcs2a:
    inc pcs1+1
    bne pcs1
    inc pcs1+2
    bne pcs1
pcs3:
    rts
pcsRRC:
    lda pcs1+2
    pha
    lda pcs1+1
    pha
    lda theRRC
    asl
    tax
    ldy tblSTRRRC,x
    lda tblSTRRRC+1,x
    tax
    jsr printCSTRING
    pla
    sta pcs1+1
    pla
    sta pcs1+2
    rts
fgCASE:
    .res 1,0
theWIDTH:
    .byte 40
theLENGTH:
    .res 1,0
fg80COL:
    .byte $80
printPSTRING:
    sty pps1+1
    stx pps1+2
    jsr pps1
    sta theLENGTH
loop5:
    jsr pps1
    bit fgCASE
    bpl pps2
    tax
    lda tblKEY,x
pps2:
    jsr COUT
    dec theLENGTH
    bne loop5
    rts
pps1:
    lda $ffff
    inc pps1+1
    bne pps3
    inc pps1+2
pps3:
    rts
translateKEY:
    jsr RDKEY
    tax
    lda tblKEY,x
    jmp COUT
tblKEY:
    .byte $00,$01,$02,$03,$04,$05,$06,$07,$08,$09,$0A,$0B,$0C,$0D,$0E,$0F
    .byte $10,$11,$12,$13,$14,$15,$16,$17,$18,$19,$1A,$1B,$1C,$1D,$1E,$1F
    .byte $20,$21,$22,$23,$24,$25,$26,$27,$28,$29,$2A,$2B,$2C,$2D,$2E,$2F
    .byte $30,$31,$32,$33,$34,$35,$36,$37,$38,$39,$3A,$3B,$3C,$3D,$3E,$3F
    .byte $40,$41,$42,$43,$44,$45,$46,$47,$48,$49,$4A,$4B,$4C,$4D,$4E,$4F
    .byte $50,$51,$52,$53,$54,$55,$56,$57,$58,$59,$5A,$5B,$5C,$5D,$5E,$5F
    .byte $60,$61,$62,$63,$64,$65,$66,$67,$68,$69,$6A,$6B,$6C,$6D,$6E,$6F
    .byte $70,$71,$72,$73,$74,$75,$76,$77,$78,$79,$7A,$7B,$7C,$7D,$7E,$7F
    .byte $80,$81,$82,$83,$84,$85,$86,$87,$88,$89,$8A,$8B,$8C,$8D,$8E,$8F
    .byte $90,$91,$92,$93,$94,$95,$96,$97,$98,$99,$9A,$9B,$9C,$9D,$9E,$9F
    .byte $A0,$A1,$A2,$A3,$A4,$A5,$A6,$A7,$A8,$A9,$AA,$AB,$AC,$AD,$AE,$AF
    .byte $B0,$B1,$B2,$B3,$B4,$B5,$B6,$B7,$B8,$B9,$BA,$BB,$BC,$BD,$BE,$BF
    .byte $C0,$C1,$C2,$C3,$C4,$C5,$C6,$C7,$C8,$C9,$CA,$CB,$CC,$CD,$CE,$CF
    .byte $D0,$D1,$D2,$D3,$D4,$D5,$D6,$D7,$D8,$D9,$DA,$DB,$DC,$DD,$DE,$DF
    .byte $E0,$C1,$C2,$C3,$C4,$C5,$C6,$C7,$C8,$C9,$CA,$CB,$CC,$CD,$CE,$CF
    .byte $D0,$D1,$D2,$D3,$D4,$D5,$D6,$D7,$D8,$D9,$DA,$FB,$FC,$FD,$FE,$FF
strINTRO:
    .byte "BenchmarkeD 8-bits v2  /  Appletini test build",$8d
    .byte "(c) 2026, Brutal Deluxe Software",$8d,$8d
    .byte "File options",$8d
    .byte " 1- Write files (32K requests)",$8d
    .byte " 2- Read files (# requests)",$8d
    .byte "Block options",$8d
    .byte " 3- Read block-by-block (ProDOS)",$8d
    .byte " 4- Read via slot 7 driver",$8d
    .byte "Configuration",$8d
    .byte " Clock: Appletini ARM (slot 7)",$8d
    .byte " 5- Set Read Request count (#)",$8d
    .byte $8d
    .byte "Input your choice (Q to quit) >",$00
strRRC:
    .byte $8d,"Select Read Request count:",$8d
    .byte " 1- 512 bytes",$8d
    .byte " 2- 1K",$8d
    .byte " 3- 2K",$8d
    .byte " 4- 4K",$8d
    .byte " 5- 8K",$8d
    .byte " 6- 16K",$8d
    .byte " 7- 32K",$8d
    .byte $8d
    .byte "Input your choice (1-7) >",$00
tblSTRRRC:
    .word strRRC1,strRRC2,strRRC3,strRRC4,strRRC5,strRRC6,strRRC7
strRRC1:
    .byte "512B",$00
strRRC2:
    .byte "1K",$00
strRRC3:
    .byte "2K",$00
strRRC4:
    .byte "4K",$00
strRRC5:
    .byte "8K",$00
strRRC6:
    .byte "16K",$00
strRRC7:
    .byte "32K",$00
strBYE:
    .byte $8d,$8d,"Thank you. Press a key to continue...",$00
strRERR:
    .byte $8d,"=== Read failed! ===",$00
strCANCEL:
    .byte $8d,"=== Cancelled! ===",$00
tblPATHNAME:
    .word pathname1,pathname2,pathname3
    .word pathname4,pathname5,pathname6
theRRC:
    .word 6              ; Default to 32 KiB, matching the write requests.
tblFILESIZE:
    .word 512,1024,2048,4096,8192,16384,32768
theFILE:
    .res 2,0
pathname1:
    .byte 8,"File512K"
pathname2:
    .byte 6,"File1M"
pathname3:
    .byte 6,"File2M"
pathname4:
    .byte 6,"File4M"
pathname5:
    .byte 6,"File8M"
pathname6:
    .byte 7,"File16M"
fgWERR:
    .res 1,0
fgCANCEL:
    .res 1,0
proQUIT:
    .byte $4
    .res 1,0
    .res 2,0
    .res 1,0
    .res 2,0
proREADBLOCK:
    .byte $3
    .res 1,0
    .word ptrBLOCK
    .res 2,0
proDESTROY:
    .byte $1
    .word pathname1
proCREATE:
    .byte $7
    .word pathname1
    .byte $e3
    .byte $06
    .word $bdbd
    .res 1,0
    .res 2,0
    .res 2,0
proONLINE:
    .byte $2
    .byte $0
    .word ptrONLINE
proGETPFX:
proSETPFX:
    .byte $1
    .word ptrPREFIX
proOPEN:
    .byte $3
    .word pathname1
    .word proBUFFER
    .res 1,0
proREAD:
proWRITE:
    .byte $4
    .res 1,0
    .word ptrBUFFER
    .res 2,0
    .res 2,0
proCLOSE:
    .byte $1
    .res 1,0
