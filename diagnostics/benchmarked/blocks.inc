; Match the current prefix to a ProDOS unit. Fall back to the launch
; unit if ProDOS has not set a prefix. ON_LINE returns 16-byte records.
findUnit:
    jsr PRODOS
    .byte $c7
    .word proGETPFX
    bcs @error
    lda ptrPREFIX
    beq @boot
    jsr PRODOS
    .byte $c5
    .word proONLINE
    bcs @error
    ldx #0
@entry:
    lda ptrONLINE,x
    and #$0f
    beq @next
    sta volLength
    tay
    iny
    cpy ptrPREFIX
    beq @match
    bcs @next
    lda ptrPREFIX+1,y
    cmp #$2f
    bne @next
@match:
    stx offset
    ldy #0
@letter:
    lda ptrONLINE+1,x
    eor ptrPREFIX+2,y
    and #$df
    bne @miss
    inx
    iny
    cpy volLength
    bne @letter
    ldx offset
    lda ptrONLINE,x
    jmp @save
@miss:
    ldx offset
@next:
    txa
    clc
    adc #16
    tax
    bne @entry
@error:
    sec
    rts
@boot:
    lda launchUnit
@save:
    and #$f0
    beq @error
    sta proREADBLOCK+1
    clc
    rts

; Use the volume header's 16-bit total_blocks. No out-of-range read
; or timed error path. Stop before printing any result.
doBREADtrois:
    lda #0
    beq commonRead
doDriver:
    lda #1
commonRead:
    sta directMode
    jsr HOME
    jsr findUnit
    bcs blockError
    lda #2
    sta proREADBLOCK+4
    lda #0
    sta proREADBLOCK+5
    jsr getBlock
    bcs blockError
    lda ptrBLOCK+4
    and #$f0
    cmp #$f0
    bne blockError
    lda ptrBLOCK+$29
    sta blocks
    lda ptrBLOCK+$2a
    sta blocks+1
    ora blocks
    bne gotBlocks
blockError:
    message strRERR
    jmp mainNEXT
gotBlocks:
    lda #0
    sta proREADBLOCK+4
    lda directMode
    beq :+
    lda proREADBLOCK+1
    and #$70
    cmp #$70
    bne blockError
    message driverLabel
    jmp displaySize
:   message blockLabel
displaySize:
    lda blocks+1
    jsr PRBYTE
    lda blocks
    jsr PRBYTE
    message blockSuffix
    jsr startClock
    bcs timerError
    lda directMode
    beq doBREAD2
    jmp readDriver
doBREAD2:
    jsr displayWHEEL
    jsr checkCANCEL
    bcs blockDone
    jsr getBlock
    bcs blockError
    inc proREADBLOCK+4
    bne :+
    inc proREADBLOCK+5
:   lda proREADBLOCK+5
    cmp blocks+1
    bne doBREAD2
    lda proREADBLOCK+4
    cmp blocks
    bne doBREAD2
    jsr showRate
blockDone:
    jmp mainNEXT
timerError:
    jsr badClock
    jmp mainNEXT
getBlock:
    jsr PRODOS
    .byte $80
    .word proREADBLOCK
    rts
launchUnit:  .byte 0
volLength:   .byte 0
offset:      .byte 0
blockLabel:  .byte "Reading blocks one at a time, count (hex) ",0
blockSuffix: .byte $8d,0

; Use the published slot 7 ProDOS entry for the same volume and count.
; Preserve the caller's parameter area, ROM selection and slot number.
; IRQs stay masked only for each driver call. No raw write command.
directMode: .byte 0
driverLabel: .byte "Slot 7 driver reads, count (hex) ",0
readDriver:
    ldx #5
@save:
    lda $42,x
    pha
    dex
    bpl @save
    lda $07f8
    pha
    lda $c015
    pha
    sta $c006
    bit $cfff
    lda $c7ff
    sta @call+1
    lda #1
    sta $42
    lda proREADBLOCK+1
    sta $43
    lda #<ptrBLOCK
    sta $44
    lda #>ptrBLOCK
    sta $45
    lda #0
    sta $46
    sta $47
@next:
    php
    sei
@call:
    jsr $c700
    bit $cfff
    bcs @error
    plp
    inc $46
    bne @compare
    inc $47
    jsr displayWHEEL
    lda KBD
    cmp #$9b
    beq @cancel
    cmp #$83
    beq @cancel
@compare:
    lda $47
    cmp blocks+1
    bne @next
    lda $46
    cmp blocks
    bne @next
    ldy #0
    beq @restore
@error:
    plp
    ldy #1
    bne @restore
@cancel:
    sta KBDSTROBE
    ldy #2
@restore:
    pla
    bpl :+
    sta $c007
:   pla
    sta $07f8
    ldx #0
@get:
    pla
    sta $42,x
    inx
    cpx #6
    bne @get
    cpy #2
    bne :+
    jsr check1
    jmp mainNEXT
:   cpy #1
    bne :+
    jmp blockError
:   jsr showRate
    jmp mainNEXT
