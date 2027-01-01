; Appletini control panel for GS/OS (Control Panels desk accessory, System 6).
;
; The Control Panels desk accessory calls `entry` with a message. The panel
; reads the settings of the card as text lines `key=value`, shows one page of
; controls, and sends `key=value` when the user changes a control. PROTOCOL.md
; gives the calls of the settings service.
;
; The tables of pages, keys and values come from settings.py (gen.inc). The
; controls, menus and strings are resources that build.py makes.
;
; Build with -D DEMO=1 for a panel that needs no card. Its SmartPort calls go
; to a stand-in for the firmware service (the end of this file). The
; emulator test uses that build.

        .p816
        .smart  +
        .a16
        .i16

.ifndef DEMO
DEMO    = 0
.endif

SELECTOR   = $89                ; private SmartPort code of the settings service
CFG_MAX    = 4096               ; largest settings text
STATUS_LEN = 62                 ; characters in the status line
LINE_MAX   = 190                ; longest "key=value"
B0_SIZE    = 1024               ; bank 0 work area
B0_DATA    = 32                 ; offset of the SmartPort data buffer
FIRST_ID   = 100                ; control ID of setting 0
PAGE_ID    = 1                  ; control ID of the page pop-up menu

; Reply of the settings service (STATUS).
HEADER     = 128                ; bytes before the text
VERSION    = 2
R_RESULT   = 5
R_STATE    = 15
R_TX       = 96
R_LIVE     = 98
R_VALID    = 100
R_PREVIEW  = 102
R_VERSION  = 4                  ; protocol version (byte), then result (byte)
R_TOTAL    = 8                  ; length of the settings text (word)
R_OFFSET   = 10                 ; offset of this part (word)
R_CHUNK    = 12                 ; length of this part (word)
R_MSGLEN   = 14                 ; length of the message (byte)
R_FIRMWARE = 16                 ; firmware version text (16 bytes)
R_MESSAGE  = 32                 ; message text (64 bytes)
CHUNK_MAX  = 512 - HEADER

; Direct page: locals, then the stack frame of the call.
ptr     = 0
ptr2    = 4
ptr3    = 8
hnd     = 12
item    = 16
val     = 18
tmp     = 20
tmp2    = 22
cnt     = 24
num     = 26
best    = 28
idx     = 30
rect    = 32
oldport = 40
loop    = 44
.if DEMO
sv_dst  = 46                    ; the stand-in service uses these
sv_tail = 48
sv_new  = 50
sv_old  = 52
sv_len  = 54
sv_num  = 56
LOCALS  = 58
.else
LOCALS  = 46
.endif
f_data2  = LOCALS + 6
f_data1  = LOCALS + 10
f_msg    = LOCALS + 14
f_result = LOCALS + 16

.macro  Tool number
        ldx #number
        jsl $E10000
.endmacro

; Push a long pointer to a label of this segment. The loader sets the bank
; word; build.py reads the BANKREL records to make that relocation.
.macro  PushAddr label
        .local here
        pea ^label
here:   pea label
        .pushseg
        .segment "BANKREL"
        .word here - 2, label
        .popseg
.endmacro

.macro  PushLongAt address
        lda address + 2
        pha
        lda address
        pha
.endmacro

        .segment "CODE"

; pascal long entry(word message, long data1, long data2)
entry:
        phb
        phk
        plb
        phd
        tsc
        sec
        sbc #LOCALS
        tcs
        inc a
        tcd
        stz f_result
        stz f_result + 2
        lda f_msg
        cmp #4                  ; InitCDEV: data1 = window
        bne :+
        jsr do_init
        bra done
:       cmp #5                  ; CloseCDEV
        bne :+
        jsr do_close
        bra done
:       cmp #10                 ; HitCDEV: data1 = control, data2 = ID
        bne :+
        jsr do_hit
        bra done
:
        cmp #11                 ; RunCDEV
        bne done
        jsr refresh
.if DEMO
        jsr do_run
.endif
done:
        tsc
        clc
        adc #LOCALS
        tcs
        pld
        plb
        lda 2,s                 ; move the return address over the parameters
        sta 12,s
        lda 1,s
        sta 11,s
        tsc
        clc
        adc #10
        tcs
        rtl

;----------------------------------------------------------------------
do_init:
        lda f_data1
        sta window
        lda f_data1 + 2
        sta window + 2
        phk
        phk
        pla
        and #$00FF
        sta mybank
        stz curpage
        stz transaction
        stz preview
        stz refresh_count
        stz pad_count
        stz flood_active
        stz motherboard
        stz extended_speeds
        lda #1
        sta glow_locked
        sta mouse_locked
        stz online
        stz b0h
        stz b0h + 2
        jsr status_make
        jsr tr_open
        jsr status_show
        jsr page_make
        jmp page_load

do_close:
        lda preview
        beq :+
        lda #5
        jsr tr_request
:       stz preview
        lda b0h
        ora b0h + 2
        beq :+
        PushLongAt b0h
        Tool $1002              ; DisposeHandle
        stz b0h
        stz b0h + 2
:       rts

;----------------------------------------------------------------------
do_hit:
        lda f_data2 + 2
        beq :+
        rts
:       lda f_data2
        cmp #PAGE_ID
        bne :+
        jmp page_hit
:       cmp #3
        bne :+
        lda preview
        bne @keep
        rts
@keep:  lda #4
        jsr tr_request
        bra @result
:       lda f_data2
        sec
        sbc #FIRST_ID
        cmp #NITEMS
        bcc :+
        rts
:       sta item
        asl a
        tax
        lda shown,x             ; no value for a missing or unknown setting
        cmp #$FFFF
        beq @locked
        jsr item_locked
        bne @locked
        lda preview
        bne @locked
        lda online
        beq @rts
        lda f_data1
        sta hnd
        lda f_data1 + 2
        sta hnd + 2
        pea 0
        PushLongAt hnd
        Tool $1A10              ; GetCtlValue
        pla
        sta val
        lda item
        asl a
        tax
        lda item_kind,x
        bne @choice
        ; Check box. If the system did not change the value, change it here.
        lda val
        cmp shown,x
        bne @send
        eor #1
        sta val
        pha
        PushLongAt hnd
        Tool $1910              ; SetCtlValue
        bra @send
@choice:
        jsr item_values
        sta ptr2
        lda val                 ; menu item 1..n
        beq @rts
        dec a
        cmp (ptr2)
        bcs @locked
        sta val
@send:  jsr line_build
        jsr tr_set
@result:bcs @failed
        stz refresh_count
        jsr show_result
        jmp page_paint
@failed:jmp page_failed
@locked:jmp page_paint
@rts:   rts

page_hit:  pea 0
        PushLongAt f_data1
        Tool $1A10              ; GetCtlValue
        pla
        beq @rts
        dec a
        cmp #NPAGES
        bcs @rts
        cmp curpage
        beq @rts
        pha
        jsr page_dispose
        pla
        sta curpage
        jsr page_erase
        jsr page_make
        jsr page_load
        PushLongAt window       ; NewControl2 does not draw the controls
        Tool $1010              ; DrawControls
@rts:   rts

;----------------------------------------------------------------------
; Controls of the current page.

page_make:
        lda curpage
        cmp #PAGE_SPEED
        bne @regular
        jsr speed_support
        sta extended_speeds
        bne @regular
        lda #LEGACY_SPEED_LIST
        bra @make
@regular:
        lda curpage
        asl a
        tax
        lda page_list,x
@make:  sta tmp
        pea 0
        pea 0
        PushLongAt window
        pea 9                   ; a control list resource of template resources
        pea 0
        lda tmp
        pha
        Tool $3110              ; NewControl2
        pla
        pla
        rts

; The v2 protocol and config format predate presets 8 and 9. Accept a
; numeric Fmajor.minor.patch[devN] at or above F1.4.1dev7. Unrecognized
; strings use the original menu. tr_open terminates msg_version.
speed_support:
        lda msg_version
        and #255
        cmp #'F'
        beq :+
        lda #0
        rts
:       ldx #1
        jsr version_part
        bcs @old
        sta num
        lda msg_version,x
        and #255
        cmp #'.'
        bne @old
        inx
        jsr version_part
        bcs @old
        sta cnt
        lda msg_version,x
        and #255
        cmp #'.'
        bne @old
        inx
        jsr version_part
        bcs @old
        sta idx
        lda #$FFFF              ; stable release follows all dev builds
        sta val
        lda msg_version,x
        and #255
        beq @compare
        lda msg_version,x
        cmp #'d' + 'e' * 256
        bne @old
        inx
        inx
        lda msg_version,x
        and #255
        cmp #'v'
        bne @old
        inx
        jsr version_part
        bcs @old
        sta val
        lda msg_version,x
        and #255
        bne @old
@compare:
        lda num
        cmp #1
        bne @result
        lda cnt
        cmp #4
        bne @result
        lda idx
        cmp #1
        bne @result
        lda val
        cmp #7
@result:
        bcc @old
        lda #1
        rts
@old:   lda #0
        rts

; Read one decimal component, leaving X on the following delimiter.
version_part:
        stx tmp2
        stz tmp
@next:  lda msg_version,x
        and #255
        sec
        sbc #'0'
        cmp #10
        bcs @end
        ldy tmp
        cpy #1000               ; allow up to 9999 without overflow
        bcs @bad
        sta best
        tya
        asl a
        sta tmp
        asl a
        asl a
        adc tmp
        adc best
        sta tmp
        inx
        bra @next
@end:   cpx tmp2
        beq @bad
        lda tmp
        clc
        rts
@bad:   sec
        rts

page_dispose:
        lda curpage
        asl a
        tax
        lda page_first,x
        sta item
        lda page_count,x
        sta loop
@loop:  lda loop
        beq @done
        jsr item_handle
        beq @next
        PushLongAt hnd
        Tool $0A10              ; DisposeControl
@next:  inc item
        dec loop
        bra @loop
@done:  rts

; Erase the part of the window that holds the settings.
page_erase:
        jsr port_set
        lda #PAGE_TOP
        sta rect
        stz rect + 2
        lda #PAGE_BOTTOM
        sta rect + 4
        lda #PAGE_RIGHT
        sta rect + 6
        jsr rect_erase
        jmp port_restore

; Keep the current port and make the window the port.
port_set:
        pea 0
        pea 0
        Tool $1C04              ; GetPort
        pla
        sta oldport
        pla
        sta oldport + 2
        PushLongAt window
        Tool $1B04              ; SetPort
        rts

port_restore:
        PushLongAt oldport
        Tool $1B04              ; SetPort
        rts

rect_erase:
        pea 0
        tdc
        clc
        adc #rect
        pha
        Tool $5504              ; EraseRect
        rts

; hnd = control of setting `item`. Z set if there is none.
item_handle:
        pea 0
        pea 0
        PushLongAt window
        pea 0
        lda item
        clc
        adc #FIRST_ID
        pha
        Tool $3010              ; GetCtlHandleFromID
        pla
        sta hnd
        pla
        sta hnd + 2
        lda hnd
        ora hnd + 2
        rts

; Guard dimming and hits with the same rules as the card menu.
item_locked:
        lda item
        cmp #MIRROR_ITEM
        bne :+
        lda motherboard
        rts
:       cmp #GLOW_ITEM
        bne :+
        lda glow_locked
        rts
:       cmp #MOUSE_ITEM
        bne :+
        lda mouse_locked
        rts
:       cmp #BEZEL_ITEM
        beq @overlay
        cmp #DEBUG_ITEM
        beq @overlay
        sec
        sbc #FIRST_PAD
        cmp #4
        bcs @table
        cmp pad_count
        bcc @table
        lda #1
        rts
@overlay:
        lda flood_active
        rts
@table: lda item
        asl a
        tax
        lda item_ro,x
        rts

; Compare a key at A with a value at X. Carry clear on a match.
setting_is:
        sta ptr2
        lda #cfgbuf
        sta ptr
        jsr text_find
        bcs @done
        stx ptr2
        jmp str_ieq
@done:  rts

update_locks:
        stz motherboard
        lda #ram_key
        ldx #motherboard_text
        jsr setting_is
        bcs :+
        inc motherboard
:
        ; Off is pop-up value 1. Missing and unknown strengths also lock Glow.
        lda #1
        sta glow_locked
        sta mouse_locked
        lda item
        pha
        lda #BLUR_ITEM
        sta item
        jsr key_find
        bcs @restore
        jsr value_index
        bcs @restore
        cmp #2
        bcc @restore
        stz glow_locked
@restore:
        pla
        sta item

        ; The IIgs handles its ADB mouse. Only an external slot 2 can
        ; deliver Appletini USB mouse motion to the MouseCard driver.
        lda slots_valid
        beq @border
        lda live_slots
        and #$0400              ; high byte holds the slot map
        beq @border
        lda #slot2_key
        ldx #mouse_text
        jsr setting_is
        bcs @border
        stz mouse_locked
@border:
        stz flood_active
        lda #border_key
        ldx #on_text
        jsr setting_is
        bcs count_gamepads
        lda #outside_key
        ldx #fill_text
        jsr setting_is
        bcs count_gamepads
        inc flood_active
count_gamepads:
        stz pad_count
        lda #slot2_key
        sta ptr2
        lda #cfgbuf
        sta ptr
        jsr text_find
        bcs @done
        lda #four_play
        sta ptr2
        jsr str_ieq
        bcs :+
        lda #4
        bra @set
:       lda #snes_max
        sta ptr2
        jsr str_ieq
        bcs @done
        lda #2
@set:   sta pad_count
@done:  rts

; Read the settings and show the value of each control of the page. A key
; that the card did not send, or a value that is not in the menu, dims the
; control.
page_load:
        lda online
        beq page_paint
        lda preview
        bne :+                  ; retain the candidate until Keep or expiry
        jsr tr_read
        bcs page_failed
:       jsr page_info
        bra page_paint
page_failed:
        stz online
        stz preview
        lda #msg_read
        jsr status_set
        jsr status_show
page_paint:
        jsr keep_state
        lda curpage
        asl a
        tax
        lda page_first,x
        sta item
        lda page_count,x
        sta loop
@loop:  lda loop
        beq @done
        jsr item_handle
        beq @next
        lda item
        asl a
        tax
        lda #$FFFF
        sta shown,x
        lda online
        beq @dim
        jsr key_find
        bcs @dim
        jsr value_index
        bcs @dim
        sta val
        lda item
        cmp #MIRROR_ITEM
        bne :+
        ldx motherboard
        beq :+
        stx val                 ; forced on, leave the saved preference alone
:       asl a
        tax
        lda val
        sta shown,x
        pha
        PushLongAt hnd
        Tool $1910              ; SetCtlValue
        jsr item_locked
        ora preview
        bne @dim
        pea 0
        bra @hilite
@dim:   pea 255
@hilite:
        PushLongAt hnd
        Tool $1110              ; HiliteControl
@next:  inc item
        dec loop
        bra @loop
@done:  rts

;----------------------------------------------------------------------
; Settings text.

; ptr = the text after "key=" of setting `item`. Carry set if not there.
key_find:
        lda item
        asl a
        tax
        lda item_key,x
        sta ptr2
        lda #cfgbuf
        sta ptr
        ; fall into text_find

; Find a line of the text at ptr whose key is the text at ptr2 (the key ends
; at a zero or at "="). ptr = the text after "key=". Carry set if not there.
text_find:
@line:  ldy #0
        sep #$20
        lda (ptr)
        beq @missing
@cmp:   lda (ptr2),y
        beq @keyend
        cmp #'='
        beq @keyend
        cmp (ptr),y
        bne @skip
        iny
        bra @cmp
@keyend:
        lda (ptr),y
        cmp #'='
        bne @skip
        rep #$20
        iny
        tya
        clc
        adc ptr
        sta ptr
        clc
        rts
        .a8
@skip:  lda (ptr),y
        beq @missing
        iny
        cmp #$0A
        bne @skip
        rep #$20
        tya
        clc
        adc ptr
        sta ptr
        bra @line
        .a8
@missing:
        rep #$20
        sec
        rts

; X = item * 2. Use the same table to read and write the Speed pop-up.
item_values:
        cpx #SPEED_ITEM * 2
        bne @regular
        lda extended_speeds
        bne @regular
        lda #legacy_speed_values
        rts
@regular:
        lda item_vals,x
        rts

; A = control value for the text at ptr. Carry set if the menu has no such
; value.
value_index:
        lda item
        asl a
        tax
        jsr item_values
        sta ptr2
        lda (ptr2)
        sta cnt
        inc ptr2
        inc ptr2
        lda item_kind,x
        bne @choice
        jsr str_ieq
        bcc @off
        jsr str_skip
        jsr str_ieq
        bcs @unknown
        lda #1
        clc
        rts
@off:   lda #0
        clc
        rts
@unknown:
        sec
        rts
@choice:
        stz idx
@each:  jsr str_ieq
        bcc @found
        jsr str_skip
        inc idx
        lda idx
        cmp cnt
        bcc @each
        lda item                ; no such text: a number takes the nearest
        asl a
        tax
        lda item_nums,x
        beq @none
        sta ptr3
        jsr parse_int
        bcs @none
        sta num
        lda #$7FFF
        sta best
        stz tmp
        ldy #0
@near:  lda (ptr3),y
        sec
        sbc num
        bpl :+
        eor #$FFFF
        inc a
:       cmp best
        bcs :+
        sta best
        lda tmp
        sta idx
:       iny
        iny
        inc tmp
        lda tmp
        cmp cnt
        bcc @near
@found: lda idx
        inc a
        clc
        rts
@none:  sec
        rts

; Compare the string at ptr2 with the value text at ptr; letter case does
; not count. Carry clear if they are the same.
str_ieq:
        ldy #0
        sep #$20
@loop:  lda (ptr2),y
        beq @end
        jsr upper
        sta tmp2
        lda (ptr),y
        jsr upper
        cmp tmp2
        bne @differ
        iny
        bra @loop
@end:   lda (ptr),y
        beq @same
        cmp #$0A
        beq @same
        cmp #$0D
        beq @same
@differ:
        rep #$20
        sec
        rts
        .a8
@same:  rep #$20
        clc
        rts

        .a8
upper:  cmp #'a'
        bcc :+
        cmp #'z' + 1
        bcs :+
        and #$DF
:       rts
        .a16

; ptr2 = the string after the string at ptr2.
str_skip:
        ldy #0
        sep #$20
:       lda (ptr2),y
        beq :+
        iny
        bra :-
:       rep #$20
        iny
        tya
        clc
        adc ptr2
        sta ptr2
        rts

; A = the signed decimal number at ptr.
parse_int:
        stz tmp
        stz tmp2
        ldy #0
        lda (ptr),y
        and #$00FF
        cmp #'-'
        bne :+
        inc tmp2
        iny
        bra @digit
:       cmp #'+'
        bne @digit
        iny
@digit: sty num
@next:  lda (ptr),y
        and #$00FF
        beq @end
        cmp #$0A
        beq @end
        cmp #$0D
        beq @end
        sec
        sbc #'0'
        cmp #10
        bcs @bad
        cpy #4                  ; no control accepts more than three digits
        bcs @bad
        pha
        lda tmp
        asl a
        sta tmp
        asl a
        asl a
        clc
        adc tmp
        sta tmp
        pla
        clc
        adc tmp
        sta tmp
        iny
        bra @next
@end:   cpy num
        beq @bad
        lda tmp2
        beq :+
        lda #0
        sec
        sbc tmp
        clc
        rts
:       lda tmp
        clc
        rts
@bad:   sec
        rts

; linebuf = "key=value" for setting `item` and value number `val`.
line_build:
        stz linelen
        lda item
        asl a
        tax
        lda item_key,x
        sta ptr2
        jsr line_append
        lda #text_equals
        sta ptr2
        jsr line_append
        lda item
        asl a
        tax
        jsr item_values
        inc a
        inc a
        sta ptr2
        lda val
        sta cnt
:       lda cnt
        beq :+
        jsr str_skip
        dec cnt
        bra :-
:       ; fall into line_append
line_append:
        ldy #0
        ldx linelen
        sep #$20
:       lda (ptr2),y
        beq :+
        sta linebuf,x
        inx
        iny
        bra :-
:       stz linebuf,x
        rep #$20
        stx linelen
        rts

;----------------------------------------------------------------------
; Status line: a static text control that shows statusbuf.

status_make:
        lda #' ' * 257
        ldx #STATUS_LEN - 2
:       sta statusbuf,x
        dex
        dex
        bpl :-
        lda #statusbuf
        sta status_ref
        lda mybank
        sta status_ref + 2
        pea 0
        pea 0
        PushLongAt window
        pea 0                   ; one template, by pointer
        PushAddr status_tmpl
        Tool $3110              ; NewControl2
        pla
        sta status_h
        pla
        sta status_h + 2
        rts

; Put the text at A (ends with a zero) in the status line.
status_set:
        sta ptr2
        ldy #0
        sep #$20
:       lda (ptr2),y
        beq @pad
        sta statusbuf,y
        iny
        cpy #STATUS_LEN
        bcc :-
        bra @end
@pad:   lda #' '
:       sta statusbuf,y
        iny
        cpy #STATUS_LEN
        bcc :-
@end:   rep #$20
        rts

status_show:
        lda status_h
        ora status_h + 2
        beq @rts
        lda status_h
        sta hnd
        lda status_h + 2
        sta hnd + 2
        lda [hnd]               ; control record
        sta ptr
        ldy #2
        lda [hnd],y
        sta ptr + 2
        ldy #8                  ; ctlRect
        ldx #0
:       lda [ptr],y
        sta rect,x
        iny
        iny
        inx
        inx
        cpx #8
        bcc :-
        jsr port_set
        jsr rect_erase
        PushLongAt status_h
        Tool $2510              ; DrawOneCtl
        jmp port_restore
@rts:   rts

; In memory, because the text is in this segment.
status_tmpl:
        .word 8
        .dword 2                ; control ID
        .word STATUS_TOP, STATUS_LEFT, STATUS_BOTTOM, STATUS_RIGHT
        .dword $81000000        ; static text
        .word 0
        .word $1000             ; textRef is a pointer
        .dword 0
status_ref:
        .dword 0
        .word STATUS_LEN

;----------------------------------------------------------------------
; Transport: the SmartPort firmware of the card (slot 7).
;
; A work area in bank 0 holds a short 6502 routine, the parameter list and
; the data buffer. FWEntry runs the routine in emulation mode.

tr_open:
.if DEMO
        jsr svc_init
.endif
        pea 0
        Tool $0202              ; MMStartUp: the memory ID of this program
        pla
        sta memid
        pea 0
        pea 0
        pea 0
        pea B0_SIZE
        lda memid
        pha
        pea $C011               ; locked, fixed, no bank crossing, bank given
        pea 0
        pea 0                   ; bank 0
        Tool $0902              ; NewHandle
        pla
        sta b0h
        pla
        sta b0h + 2
        bcc :+
        stz b0h
        stz b0h + 2
        lda #msg_memory
        jmp status_set
:       lda b0h
        sta ptr
        lda b0h + 2
        sta ptr + 2
        lda [ptr]
        sta b0
        sta ptr
        stz ptr + 2
        ldy #STUB_LEN - 1
        sep #$20
:       lda stub,y
        sta [ptr],y
        dey
        bpl :-
        rep #$20
        lda b0
        clc
        adc #STUB_PARAMS
        ldy #STUB_LIST
        sta [ptr],y             ; address of the parameter list
        lda b0
        clc
        adc #B0_DATA
        ldy #STUB_BUFFER
        sta [ptr],y             ; address of the data buffer
.if DEMO
        lda #svc_entry          ; the call goes to the stand-in service
        ldy #STUB_TARGET
        sta [ptr],y
        sep #$20
        lda mybank
        ldy #STUB_TARGET + 2
        sta [ptr],y
        rep #$20
.else
        sep #$20                ; SmartPort ROM of the card in slot 7?
        lda f:$00C701
        cmp #$20
        bne @norom
        lda f:$00C703
        bne @norom
        lda f:$00C705
        cmp #$03
        bne @norom
        lda f:$00C707
        bne @norom
        lda f:$00C7FF
        cmp #$0A
        beq @rom
@norom: rep #$20
        lda #msg_nocard
        jmp status_set
        .a8
@rom:   rep #$20
.endif
        lda #0                  ; STATUS, code 3: device information block
        ldx #3
        jsr sp_call
        bcs @nocard16
        ldy #B0_DATA + 9
        ldx #0
        sep #$20
:       lda [ptr],y
        cmp text_appletini,x
        bne @nocard
        iny
        inx
        cpx #9
        bcc :-
        rep #$20
        lda #0                  ; STATUS of the settings service
        ldx #SELECTOR
        jsr sp_call
        bcs @noservice
        ldy #B0_DATA
        lda [ptr],y
        cmp #'A' + 'C' * 256
        bne @noservice
        ldy #B0_DATA + 2
        lda [ptr],y
        cmp #'F' + 'G' * 256
        bne @noservice
        ldy #B0_DATA + R_VERSION
        lda [ptr],y
        and #$00FF
        cmp #VERSION
        bne @noservice
        lda sp_count
        cmp #HEADER
        bcc @noservice
        ldy #B0_DATA + R_TX
        lda [ptr],y
        sta transaction
        lda #1
        sta online
        ldx #0                  ; "... firmware " + version text of the card
        ldy #B0_DATA + R_FIRMWARE
        sep #$20
:       lda [ptr],y
        sta msg_version,x
        beq :+
        iny
        inx
        cpx #15
        bcc :-
        stz msg_version,x
:       rep #$20
        lda #msg_online
        jmp status_set
        .a8
@nocard:
        rep #$20
@nocard16:
        lda #msg_nocard
        jmp status_set
@noservice:
        lda #msg_noservice
        jmp status_set

; Call SmartPort: A = command (0 STATUS, 4 CONTROL), X = code. Carry set
; and A = error code if the call fails. ptr = the work area.
sp_call:
        sta tmp
        stx tmp2
        lda b0
        sta ptr
        stz ptr + 2
        sep #$20
        lda tmp
        ldy #STUB_COMMAND
        sta [ptr],y
        lda tmp2
        ldy #STUB_CODE
        sta [ptr],y
        rep #$20
.if DEMO
        tdc
        sta svc_dp              ; the stand-in service borrows this frame
.endif
        pea 0                   ; space for the results
        pea 0
        pea 0
        pea 0
        pea 0                   ; A, X, Y at entry
        pea 0
        pea 0
        lda b0
        pha
        Tool $2403              ; FWEntry
        pla                     ; Y at exit
        and #255
        xba
        sta sp_count
        pla                     ; X at exit
        and #255
        ora sp_count
        sta sp_count
        pla
        sta sp_a
        pla
        sta sp_status           ; processor status at exit
        lda sp_status
        lsr a
        lda sp_a
        and #$00FF
        rts

; CONTROL owns the cursor. STATUS can be repeated without losing a chunk.
tr_read:
        lda #1
        bra tr_request
tr_set:
        lda #2
tr_request:
        sta operation
        inc transaction
        bne :+
        inc transaction
:       stz cfglen
        lda operation
        jsr send_control
        bcs tr_error
        lda #512
        sta tries
@poll:  jsr checked_status
        bcs tr_error
        ldy #B0_DATA + R_STATE
        lda [ptr],y
        and #255
        cmp #2
        beq tr_ready
        cmp #1
        bne tr_error
        dec tries
        bne @poll
tr_error:
        sec
        rts
tr_ready: ldy #B0_DATA + R_TOTAL
        lda [ptr],y
        beq tr_error
        cmp #CFG_MAX + 1
        bcs tr_error
        sta total
        ldy #B0_DATA + R_RESULT
        lda [ptr],y
        and #255
        sta outcome
        ldy #B0_DATA + R_LIVE
        lda [ptr],y
        sta live_slots
        ldy #B0_DATA + R_VALID
        lda [ptr],y
        and #1
        sta slots_valid
        ldy #B0_DATA + R_PREVIEW
        lda [ptr],y
        sta preview
        ldy #B0_DATA + R_MSGLEN
        lda [ptr],y
        and #255
        cmp #STATUS_LEN + 1
        bcs tr_error
        sta msglen
        ldx #0
        ldy #B0_DATA + R_MESSAGE
        sep #$20
:       cpx msglen
        bcs :+
        lda [ptr],y
        sta linebuf,x
        inx
        iny
        bra :-
:       stz linebuf,x
        rep #$20
@chunk: ldy #B0_DATA + R_OFFSET
        lda [ptr],y
        cmp cfglen
        bne @fail
        ldy #B0_DATA + R_TOTAL
        lda [ptr],y
        cmp total
        bne @fail
        ldy #B0_DATA + R_STATE
        lda [ptr],y
        and #255
        cmp #2
        bne @fail
        ldy #B0_DATA + R_CHUNK
        lda [ptr],y
        beq @fail
        cmp #CHUNK_MAX + 1
        bcs @fail
        sta cnt
        clc
        adc cfglen
        dec a
        cmp total
        bcs @fail
        lda #cfgbuf
        clc
        adc cfglen
        sta ptr2
        lda ptr
        clc
        adc #B0_DATA + HEADER
        sta ptr
        ldy #0
        sep #$20
:       lda [ptr],y
        sta (ptr2),y
        iny
        cpy cnt
        bcc :-
        rep #$20
        lda cfglen
        clc
        adc cnt
        sta cfglen
        cmp total
        beq @end
        lda #3
        jsr send_control
        bcs @fail
        jsr checked_status
        bcc @chunk
@fail:  sec
        rts
@end:   ldx cfglen
        lda #$000A
        sta cfgbuf,x
        jsr update_locks
        clc
        rts

checked_status:
        lda #0
        ldx #SELECTOR
        jsr sp_call
        bcs @fail
        lda sp_count
        cmp #HEADER
        bcc @fail
        ldy #B0_DATA
        lda [ptr],y
        cmp #'A' + 'C' * 256
        bne @fail
        ldy #B0_DATA+2
        lda [ptr],y
        cmp #'F' + 'G' * 256
        bne @fail
        ldy #B0_DATA+R_VERSION
        lda [ptr],y
        and #255
        cmp #VERSION
        bne @fail
        ldy #B0_DATA+R_TX
        lda [ptr],y
        cmp transaction
        bne @fail
        ldy #B0_DATA+R_CHUNK
        lda [ptr],y
        clc
        adc #HEADER
        bcs @fail
        cmp sp_count
        bne @fail
        clc
        rts
@fail:  sec
        rts

send_control:
        sta command
        lda b0
        sta ptr
        stz ptr+2
        lda command
        xba
        ora #VERSION
        ldy #B0_DATA+2
        sta [ptr],y
        iny
        iny
        lda transaction
        sta [ptr],y
        iny
        iny
        lda command
        cmp #1
        beq @read
        cmp #2
        beq @set
        cmp #3
        beq @select
        lda preview
        bra @extra
@select:lda cfglen
@extra: sta [ptr],y
        lda #6
        bra @send
@read:  lda #4
        bra @send
@set:   ldx #0
        sep #$20
:       cpx linelen
        bcs :+
        lda linebuf,x
        sta [ptr],y
        inx
        iny
        bra :-
:       rep #$20
        lda linelen
        clc
        adc #4
@send:  ldy #B0_DATA
        sta [ptr],y
        lda #4
        ldx #SELECTOR
        jmp sp_call

; Show the service result without treating a queued SET as a saved edit.
show_result:
        lda msglen
        beq @default
        lda #linebuf
        bra @set
@default:
        lda outcome
        beq @ok
        lda #msg_refused
        bra @set
@ok:    lda item
        cmp #BLUR_ITEM
        bne :+
        lda glow_locked
        beq :+
        lda #msg_blur
        bra @set
:       lda curpage
        cmp #PAGE_BORDER
        bne :+
        lda flood_active
        beq :+
        lda #msg_fill
        bra @set
:       lda #msg_set
@set:   jsr status_set
        jmp status_show

; The Keep checkbox belongs to the desk accessory's permanent control list.
keep_state:
        pea 0
        pea 0
        PushLongAt window
        pea 0
        pea 3
        Tool $3010
        pla
        sta hnd
        pla
        sta hnd+2
        ora hnd
        beq @done
        pea 0
        PushLongAt hnd
        Tool $1910
        lda preview
        beq @dim
        lda online
        beq @dim
        pea 0
        bra @set
@dim:   pea 255
@set:   PushLongAt hnd
        Tool $1110
@done:  rts

page_info:
        lda online
        bne :+
        rts
:       lda preview
        beq :+
        lda #msg_preview
        jmp @put
:       lda curpage
        cmp #PAGE_DEVICES
        bne :+
        lda mouse_locked
        beq @usb
        lda #msg_slot2
        jmp @put
@usb:   lda #msg_usb
        jmp @put
:       cmp #PAGE_BORDER
        bne :+
        lda flood_active
        beq @normal
        lda #msg_fill
        jmp @put
:       cmp #PAGE_SPEED
        bne @slots
        lda live_slots
        and #255
        cmp #SPEED_COUNT
        bcs @inactive
        asl a
        tax
        lda motherboard
        beq :+
        lda board_speed_text,x
        bra @put
:       lda speed_text,x
        bra @put
@inactive:
        lda motherboard
        beq :+
        lda #msg_board
        bra @put
:       lda #msg_inactive
        bra @put
@slots: cmp #PAGE_GAMEPADS
        bne :+
        lda #msg_pads
        bra @put
:       cmp #PAGE_SLOTS
        bne @normal
        lda slots_valid
        bne :+
        lda #msg_unknown_slots
        bra @put
:       lda live_slots
        xba
        and #255
        lsr a
        ldx #0
        sep #$20
@loop:  lsr a
        pha
        lda #'-'
        bcc :+
        txa
        clc
        adc #'1'
:       sta slot_digits,x
        pla
        inx
        cpx #7
        bcc @loop
        rep #$20
        lda #msg_slots
        bra @put
@normal:lda #msg_online
@put:   jsr status_set
        jmp status_show
@done:  rts

; The desk accessory calls RunCDEV periodically. Re-read after a timed
; revert, or to show a speed override made with the keyboard.
refresh:
        lda online
        beq @done
        lda preview
        bne @ticket
        lda curpage
        cmp #PAGE_SPEED
        bne @done
        inc refresh_count
        lda refresh_count
        cmp #3
        bcc @done
        stz refresh_count
        jsr page_load
        rts
@ticket:
.if DEMO
        lda svc_age
        beq :+
        dec svc_age
        bne :+
        jsr svc_revert
:
.endif
        jsr checked_status
        bcs @expired
        ldy #B0_DATA+R_PREVIEW
        lda [ptr],y
        cmp preview
        beq @done
@expired:
        stz preview
        jsr page_load
        lda #msg_reverted
        jsr status_set
        jmp status_show
@done:  rts

; 6502 code for bank 0. tr_open sets the addresses.
stub:
.if DEMO
        .byte $22               ; jsl svc_entry
STUB_TARGET = * - stub
        .byte 0, 0, 0
.else
        .byte $20, $0D, $C7     ; jsr $C70D: SmartPort entry of slot 7
.endif
STUB_COMMAND = * - stub
        .byte 0
STUB_LIST = * - stub
        .word 0
        .byte $60               ; rts
STUB_PARAMS = * - stub
        .byte 3, 0              ; three parameters, unit 0 (the controller)
STUB_BUFFER = * - stub
        .word 0
STUB_CODE = * - stub
        .byte 0
        .byte 0, 0, 0, 0        ; the ROM reads nine list bytes
STUB_LEN = * - stub
        .assert STUB_LEN <= B0_DATA, error, "the stub is too long"

text_appletini: .byte "Appletini"
text_equals:    .asciiz "="
msg_nocard:     .asciiz "No Appletini SmartPort in slot 7 (set slot 7 to Your Card)."
msg_noservice:  .asciiz "Update Appletini firmware for settings service v2."
msg_slots:      .byte "Your Card: "
slot_digits:    .byte "-------"
                .asciiz "   Slots are read-only."
msg_unknown_slots: .asciiz "Slot assignments unavailable. Slots are read-only."
border_key:     .asciiz "video.border.enabled"
outside_key:    .asciiz "video.border.outside"
on_text:        .asciiz "ON"
fill_text:      .asciiz "FLOOD"
msg_fill:       .asciiz "Choose Bezel around the border or hide the border first."
slot2_key:      .asciiz "slot2.card"
mouse_text:     .asciiz "MOUSE"
msg_blur:       .asciiz "Turn on Blur to use Glow."
msg_usb:        .asciiz "USB mouse only. The IIgs controls its ADB mouse."
msg_slot2:      .asciiz "USB mouse needs Mouse in slot 2 and Your Card."
four_play:      .asciiz "FOUR_PLAY"
snes_max:       .asciiz "SNES_MAX"
msg_pads:       .asciiz "Slot 2 USB pads: 4Play supports 4, SNES MAX supports 2."
ram_key:        .asciiz "vtw.iigs.local_ram"
motherboard_text: .asciiz "motherboard"
msg_inactive:   .asciiz "Running speed unavailable. Check acceleration at boot."
msg_board:      .asciiz "Running speed unavailable. Video always goes to IIgs RAM."
msg_preview:    .asciiz "Click Keep within 15 seconds to use this resolution."
msg_reverted:   .asciiz "Resolution reverted."
msg_memory:     .asciiz "Not enough memory."
msg_read:       .asciiz "Settings unavailable. Reopen to check the card."
msg_set:        .asciiz "Setting changed."
msg_refused:    .asciiz "The card did not accept this change."
msg_online:     .byte "Appletini firmware "
msg_version:    .res 16, 0

        .include "gen.inc"

.if DEMO
;----------------------------------------------------------------------
; Test hook. RunCDEV comes about once each second. The test writes a
; control ID and a value in the mailbox; the panel then acts as if the user
; chose that value. The ID goes back to zero when the work is done.

do_run:
        lda mailbox_id
        beq @rts
        pea 0
        pea 0
        PushLongAt window
        pea 0
        lda mailbox_id
        pha
        Tool $3010              ; GetCtlHandleFromID
        pla
        sta f_data1
        pla
        sta f_data1 + 2
        lda mailbox_value
        pha
        PushLongAt f_data1
        Tool $1910              ; SetCtlValue
        lda mailbox_id
        sta f_data2
        stz f_data2 + 2
        jsr do_hit
        stz mailbox_id
@rts:   rts

        .byte "ATNIMBOX"        ; the test finds the mailbox by this
mailbox_id:    .word 0
mailbox_value: .word 0

;----------------------------------------------------------------------
; Stand-in for the settings service of the firmware (see PROTOCOL.md).
; The bank 0 routine calls svc_entry in emulation mode, with the command
; and the address of the parameter list after the JSL, as SmartPort does.

svc_init:
        ldx #0
        sep #$20
:       lda mock_text,x
        sta svc_text,x
        beq :+
        inx
        bra :-
:       rep #$20
        stx svc_len
        stz svc_result
        stz svc_id
        stz svc_busy
        stz svc_ticket
        stz svc_age
        stz svc_speed
        lda #$D600              ; external slot 2 MouseCard in the demo
        sta svc_slots
        lda #1
        sta svc_valid
        stz svc_off
        stz svc_msglen
        rts

svc_entry:
        clc
        xce                     ; native mode; the stack stays in page 1
        rep #$30
        phb
        phk
        plb
        phd
        lda svc_dp
        tcd
        lda 4,s                 ; address of the last byte of the JSL
        tax
        clc
        adc #3
        sta 4,s                 ; return after the command and the list
        lda f:$000001,x
        and #$00FF
        sta svc_cmd
        lda f:$000002,x
        tax                     ; parameter list
        lda f:$000002,x
        sta svc_buf
        lda f:$000004,x
        and #$00FF
        sta svc_code
        lda svc_cmd
        beq @status
        cmp #4
        bne @badcmd
        lda svc_code
        cmp #SELECTOR
        bne @badctl
        jsr svc_control
        bra @exit
@status:
        lda svc_code
        cmp #3
        beq @dib
        cmp #SELECTOR
        bne @badctl
        jsr svc_status
        lda #0
        bra @exit
@dib:   ldx svc_buf             ; controller information: the name only
        ldy #16
        lda #0
:       sta f:$000000,x
        inx
        inx
        dey
        bne :-
        ldx svc_buf
        ldy #0
        sep #$20
        lda #12
        sta f:$000008,x
:       lda svc_name,y
        sta f:$000009,x
        inx
        iny
        cpy #12
        bcc :-
        rep #$20
        lda #0
        bra @exit
@badcmd:
        lda #$01
        bra @exit
@badctl:
        lda #$21
@exit:  pld                     ; A = SmartPort error code
        plb
        sec
        xce                     ; emulation mode
        .a8
        .i8
        cmp #1                  ; carry set = error
        rtl
        .a16
        .i16

; STATUS never advances the selected part. Emulate a busy poll for each job.
svc_status:
        ldx svc_buf
        ldy #HEADER / 2
        lda #0
:       sta f:$000000,x
        inx
        inx
        dey
        bne :-
        ldx svc_buf
        lda #'A' + 'C' * 256
        sta f:$000000,x
        lda #'F' + 'G' * 256
        sta f:$000002,x
        lda svc_result
        xba
        ora #VERSION
        sta f:$000000 + R_VERSION,x
        lda svc_id
        sta f:$000000 + R_TX,x
        lda #126
        sta f:$000006,x
        lda svc_ticket
        sta f:$000000 + R_PREVIEW,x
        lda svc_speed
        ora svc_slots
        sta f:$000000 + R_LIVE,x
        lda svc_valid
        sta f:$000000 + R_VALID,x
        lda svc_busy
        beq @ready
        stz svc_busy
        lda #1
        sta f:$000000 + R_STATE,x
        ldx #HEADER
        ldy #0
        rts
@ready: lda svc_len
        sta f:$000000 + R_TOTAL,x
        lda svc_off
        sta f:$000000 + R_OFFSET,x
        lda svc_len
        sec
        sbc svc_off
        cmp #CHUNK_MAX + 1
        bcc :+
        lda #CHUNK_MAX
:       sta svc_n
        sta f:$000000 + R_CHUNK,x
        lda svc_msglen
        ora #$0200
        sta f:$000000 + R_MSGLEN,x
        ldy #0
        sep #$20
:       lda svc_firmware,y
        beq :+
        sta f:$000000 + R_FIRMWARE,x
        inx
        iny
        bra :-
:       ldx svc_buf
        ldy #0
:       cpy svc_msglen
        bcs :+
        lda svc_msg,y
        sta f:$000000 + R_MESSAGE,x
        inx
        iny
        bra :-
:       rep #$20
        lda svc_n
        beq @done
        clc
        adc svc_off
        sta svc_end
        ldx svc_buf
        ldy svc_off
        sep #$20
:       lda svc_text,y
        sta f:$000000 + HEADER,x
        inx
        iny
        cpy svc_end
        bcc :-
        rep #$20
@done:  lda svc_n
        clc
        adc #HEADER
        tax
        xba
        and #255
        tay
        rts

svc_control:
        ldx svc_buf
        lda f:$000002,x
        cmp #$0302
        bne @job
        lda f:$000004,x
        cmp svc_id
        bne @bad
        lda f:$000006,x
        cmp svc_len
        bcs @bad
        sta svc_off
        lda #0
        rts
@bad:   lda #$22
        rts
@job:   lda f:$000004,x
        sta svc_id
        lda #1
        sta svc_busy
        stz svc_result
        stz svc_off
        stz svc_msglen
        lda f:$000002,x
        cmp #$0102
        beq @ok
        cmp #$0202
        beq @set
        cmp #$0402
        beq @keep
        cmp #$0502
        bne @bad
        jsr svc_revert
        bra @ok
@keep:  lda f:$000006,x
        cmp svc_ticket
        bne @bad
        stz svc_ticket
        stz svc_age
@ok:    lda #0
        rts
@set:   lda f:$000000,x
        sec
        sbc #4
        cmp #LINE_MAX
        bcs @bad
        sta svc_linelen
        ldy #0
        sep #$20
:       cpy svc_linelen
        bcs :+
        lda f:$000006,x
        sta svc_line,y
        inx
        iny
        bra :-
:       lda #0
        sta svc_line,y
        rep #$20
        lda #svc_resolution
        jsr svc_same
        bcs @speed
        lda svc_id
        sta svc_ticket
        lda #15
        sta svc_age
        lda #7
        sta svc_result
        lda #msg_preview
        jsr svc_say
        ; The first line holds the resolution. Keep the saved line for rollback.
        ldx #0
        sep #$20
:       lda svc_text,x
        cmp #$0A
        beq :+
        sta svc_saved,x
        inx
        bra :-
:       stz svc_saved,x
        rep #$20
        jmp svc_set
@speed: lda #svc_speed_key
        jsr svc_same
        bcs @other
        lda svc_line+15
        and #$FF
        sec
        sbc #'0'
        sta svc_speed
@other: lda #svc_refuse
        jsr svc_same
        bcs @apply
        lda #3
        sta svc_result
        lda #svc_refuse_msg
        jsr svc_say
        lda #0
        rts
@apply: jsr svc_set
        cmp #0
        beq :+
        lda #1
        sta svc_result
        lda #0
        rts
:       lda #svc_boot
        jsr svc_same
        bcs :+
        lda #svc_boot_msg
        jsr svc_say
:       lda #0
        rts

svc_revert:
        stz svc_ticket
        stz svc_age
        ldx #0
        sep #$20
:       lda svc_saved,x
        sta svc_line,x
        beq :+
        inx
        bra :-
:       rep #$20
        stx svc_linelen
        jmp svc_set

; Carry clear if svc_line starts with the text at A.
svc_same:
        sta sv_dst
        ldy #0
        sep #$20
:       lda (sv_dst),y
        beq @yes
        cmp svc_line,y
        bne @no
        iny
        bra :-
@yes:   rep #$20
        clc
        rts
        .a8
@no:    rep #$20
        sec
        rts

; The message of the service = the text at A.
svc_say:
        sta sv_dst
        ldy #0
        sep #$20
:       lda (sv_dst),y
        beq :+
        sta svc_msg,y
        iny
        bra :-
:       rep #$20
        sty svc_msglen
        rts

; Put the value of svc_line ("key=value") in the settings text. A = 0, or
; $21 if the text has no such key.
svc_set:
        lda ptr
        pha
        lda ptr2
        pha
        lda #svc_line
        sta ptr2
        lda #svc_text
        sta ptr
        jsr text_find           ; ptr = the old value
        bcc :+
        lda #$21
        jmp @done
:       ldy #0                  ; sv_old = length of the old value
        sep #$20
:       lda (ptr),y
        cmp #$0A
        beq :+
        iny
        bra :-
:       rep #$20
        sty sv_old
        ldx #0                  ; sv_new = the new value, sv_len = its length
:       lda svc_line,x
        and #$00FF
        inx
        cmp #'='
        bne :-
        txa
        clc
        adc #svc_line
        sta sv_new
        stx sv_len
        lda svc_linelen
        sec
        sbc sv_len
        sta sv_len
        lda ptr                 ; sv_tail = the text after the old value
        clc
        adc sv_old
        sta sv_tail
        lda #svc_text + 1       ; sv_num = its length with the end zero
        clc
        adc svc_len
        sec
        sbc sv_tail
        sta sv_num
        lda ptr
        clc
        adc sv_len
        sta sv_dst              ; where the tail goes
        lda sv_len
        cmp sv_old
        beq @value
        bcs @up
        ldy #0                  ; shorter value: move the tail down
        sep #$20
:       lda (sv_tail),y
        sta (sv_dst),y
        iny
        cpy sv_num
        bcc :-
        rep #$20
        bra @value
@up:    ldy sv_num              ; longer value: move the tail up
        sep #$20
:       dey
        lda (sv_tail),y
        sta (sv_dst),y
        cpy #0
        bne :-
        rep #$20
@value: lda svc_len
        clc
        adc sv_len
        sec
        sbc sv_old
        sta svc_len
        ldy #0
        sep #$20
:       cpy sv_len
        bcs :+
        lda (sv_new),y
        sta (ptr),y
        iny
        bra :-
:       rep #$20
        lda #0
@done:  tax
        pla
        sta ptr2
        pla
        sta ptr
        txa
        rts

svc_name:       .byte "Appletini SP"
svc_firmware:   .asciiz "F1.4.1dev10"
svc_resolution: .asciiz "video.resolution="
svc_speed_key:  .asciiz "vtw.iigs.speed="
svc_refuse:     .asciiz "boot.device=DISK2"
svc_refuse_msg: .asciiz "Disk II is unavailable."
svc_boot:       .asciiz "vtw.iigs.video_mirror="
svc_boot_msg:   .asciiz "Video mirror applies at the next accelerated boot."
.endif

        .segment "BSS"
window:     .res 4
mybank:     .res 2
curpage:    .res 2
pad_count:  .res 2
flood_active: .res 2
glow_locked:  .res 2
mouse_locked: .res 2
motherboard: .res 2
extended_speeds: .res 2
online:     .res 2
status_h:   .res 4
cfglen:     .res 2
linelen:    .res 2
memid:      .res 2
b0h:        .res 4
b0:         .res 2
sp_status:  .res 2
sp_a:       .res 2
sp_count:   .res 2
transaction:.res 2
command:    .res 2
operation:  .res 2
preview:    .res 2
live_slots: .res 2
slots_valid:.res 2
tries:      .res 2
refresh_count:.res 2
total:      .res 2
outcome:    .res 2
msglen:     .res 2
shown:      .res NITEMS * 2
statusbuf:  .res STATUS_LEN + 2
linebuf:    .res LINE_MAX + 2
cfgbuf:     .res CFG_MAX + 4
.if DEMO
svc_id:      .res 2
svc_ticket:  .res 2
svc_speed:   .res 2
svc_slots:   .res 2
svc_valid:   .res 2
svc_busy:    .res 2
svc_result:  .res 2
svc_age:     .res 2
svc_dp:      .res 2
svc_cmd:     .res 2
svc_code:    .res 2
svc_buf:     .res 2
svc_n:       .res 2
svc_end:     .res 2
svc_off:     .res 2
svc_len:     .res 2
svc_msglen:  .res 2
svc_linelen: .res 2
svc_msg:     .res 66
svc_saved:   .res LINE_MAX
svc_line:    .res LINE_MAX + 2
svc_text:    .res CFG_MAX + 4
.endif
