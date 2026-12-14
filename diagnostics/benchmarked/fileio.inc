; Keep the original six sizes and transfer choices. The final ProDOS
; file stops one block below 16 MiB, the largest whole-block length.
doFCREATE:
    message confirm
    jsr translateKEY
    cmp #$d9
    beq :+
    jmp mainLOOP
:   jsr HOME
    message writeHeader
    ; Generate a known pattern instead of writing old RAM contents.
    lda #>ptrBUFFER
    sta fill+2
    ldx #0
fillLoop:
    txa
    eor fill+2
fill:
    sta ptrBUFFER,x
    inx
    bne fillLoop
    inc fill+2
    lda fill+2
    cmp #>(ptrBUFFER+lenWRITE)
    bne fillLoop
    lda #$cb
    sta fileCommand
    lda #6
    bne runFiles
doFREAD:
    jsr HOME
    message readHeader
    lda #$ca
    sta fileCommand
    lda theRRC
runFiles:
    asl
    tax
    lda tblFILESIZE+1,x
    lsr
    sta chunkBlocks
    lda #0
    sta theFILE
nextFile:
    jsr fileTest
    lda fgCANCEL
    bne endFiles
    inc theFILE
    lda theFILE
    cmp #6
    bne nextFile
endFiles:
    jmp mainNEXT

fileTest:
    lda theFILE
    asl
    tax
    lda tblPATHNAME,x
    sta proCREATE+1
    sta proOPEN+1
    sta proDESTROY+1
    lda tblPATHNAME+1,x
    sta proCREATE+2
    sta proOPEN+2
    sta proDESTROY+2
    lda blockTable,x
    sta left
    sta blocks
    lda blockTable+1,x
    sta left+1
    sta blocks+1
    lda #$8d
    jsr COUT
    ldx proOPEN+2
    ldy proOPEN+1
    jsr printPSTRING
    lda fileCommand
    cmp #$cb
    bne @open
    jsr prepareFile
    bcc :+
    rts
:   jsr startClock             ; include OPEN in writes, as upstream
    bcc @open
    jsr destroyFile
    jmp badClock
@open:
    jsr PRODOS
    .byte $c8
    .word proOPEN
    bcc @opened
    ldx fileCommand
    cpx #$cb
    beq @cantWrite
    cmp #$46
    beq @missing
    jmp ioError
@missing:
    message missing
    rts
@cantWrite:
    jsr destroyFile
    jmp ioError
@opened:
    lda proOPEN+5
    sta proREAD+1
    sta proCLOSE+1
    lda fileCommand
    cmp #$ca
    bne transfer
    jsr startClock             ; read timing starts after OPEN
    bcc transfer
    jsr closeFile
    jmp badClock

transfer:
    jsr displayWHEEL
    jsr checkCANCEL
    bcs abortFile
    lda chunkBlocks
    ldx left+1
    bne :+
    cmp left
    bcc :+
    lda left
:   sta requested
    asl
    sta proREAD+5
    lda #0
    sta proREAD+4
    jsr PRODOS
fileCommand:
    .byte $ca
    .word proREAD
    bcs abortFile
    lda proREAD+6
    bne abortFile
    lda proREAD+7
    cmp proREAD+5
    bne abortFile
    sec
    lda left
    sbc requested
    sta left
    bcs :+
    dec left+1
:   ora left+1
    bne transfer
    jsr closeFile
    bcs ioError
    jmp showRate
abortFile:
    jsr closeFile
    bcs ioError
    lda fileCommand
    cmp #$cb
    bne :+
    jsr destroyFile
:   lda fgCANCEL
    beq ioError
    rts
; Recreate each benchmark file before timing so repeat runs include
; block allocation. Only replace BIN files with BenchmarkeD's $BDBD tag.
prepareFile:
    lda proCREATE+1
    sta fileInfo+1
    lda proCREATE+2
    sta fileInfo+2
    jsr PRODOS
    .byte $c4                  ; GET_FILE_INFO
    .word fileInfo
    bcc @existing
    cmp #$46                  ; FILE_NOT_FOUND
    beq @create
    bne ioError
@existing:
    ldx #2
@match:
    lda fileInfo+4,x           ; type and two aux bytes
    cmp proCREATE+4,x
    bne @conflict
    dex
    bpl @match
    jsr destroyFile
    bcs ioError
@create:
    jsr PRODOS
    .byte $c0
    .word proCREATE
    bcs ioError
    rts
@conflict:
    message conflict
    inc fgCANCEL
    sec
    rts
ioError:
    message failed
    inc fgCANCEL
    sec
    rts
closeFile:
    jsr PRODOS
    .byte $cc
    .word proCLOSE
    rts
destroyFile:
    jsr PRODOS
    .byte $c1
    .word proDESTROY
    rts

fileInfo:    .byte 10
             .res 17,0
blockTable:  .word 1024,2048,4096,8192,16384,32767
left:        .word 0
chunkBlocks: .byte 0
requested:   .byte 0
confirm:     .byte $8d,$8d,"Create or overwrite the six BenchmarkeD files (31.5 MiB)? (Y/N) ",0
writeHeader: .byte "Writing files, 32K buffer. File16M is 512 bytes short of 16 MiB.",$8d,0
readHeader:  .byte "Reading files, # buffer. File16M is 512 bytes short of 16 MiB.",$8d,0
missing:     .byte "  Missing. Run test 1 first.",0
conflict:    .byte "  Different file type or aux type. Left unchanged.",0
failed:      .byte "  I/O failed or transfer incomplete.",0
