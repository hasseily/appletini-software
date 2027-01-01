;;; ============================================================
;;; Appletini control panel
;;;
;;; All graphics and input run in Aux. Main talks to the SmartPort
;;; controller and returns a choice index for each known setting.
;;; Both banks build their tables from the same row definitions.
;;; ============================================================

        .include "desktop.inc"

kRead           = 1
kSet            = 2
kSelect         = 3
kKeep           = 4
kRevert         = 5
kMissing        = $FF

;;; Main publishes this block to Aux only after the last part.
values          := $1E00        ; choice index or kMissing
message         := $1E60        ; Pascal string, up to 62 characters
firmware        := $1EA0        ; Pascal string, up to 16 characters
ticket          := $1EB1        ; our active display preview, or zero
live_speed      := $1EB3        ; IIgs only, $FF when inactive
slot_map        := $1EB4        ; IIgs only, zero length if unknown
gs_host         := slot_map + 14 ; a IIgs key was present, even if its value is new
kStateSize      = gs_host + 1 - values

ptr             := $06
choice          := $08

.define TEXT PASCAL_STRING

.macro PANEL_PAGE title
.if ::DA_IN_AUX_SEGMENT
        .ident(.sprintf("first_%d", page_count)) = row_count
.ident(.sprintf("page_%d", page_count)):
        TEXT    title
        page_count .set page_count + 1
.endif
.endmacro

.macro PANEL_ROW id, caption, key, options, readonly
.ident(.sprintf("item_%d", row_count)):
        .addr   options
.if ::DA_IN_AUX_SEGMENT
        id = row_count
        .byte   .not .blank(readonly)
        TEXT    caption
.else
        PASCAL_STRING key
.endif
        row_count .set row_count + 1
.endmacro

.macro VALUE wire, display
.if ::DA_IN_AUX_SEGMENT
    .ifblank display
        TEXT    wire
    .else
        TEXT    display
    .endif
.else
        PASCAL_STRING wire
.endif
.endmacro

.macro PANEL_TABLES
        row_count .set 0
        .include "appletini.inc"
        kRows = row_count
        .assert kRows <= message - values, error, "Too many Appletini settings"
items:
        .repeat kRows, n
        .addr   .ident(.sprintf("item_%d", n))
        .endrepeat
.endmacro

;;; Advance ptr past the current Pascal string.
.macro NEXT_STRING
        ldy     #0
        lda     (ptr),y
        sec
        adc     ptr
        sta     ptr
        bcc     :+
        inc     ptr+1
:
.endmacro

        .word   aux_end-$0800, main_end-$0800

        .org    $0800
DA_IN_AUX_SEGMENT .set 1
.scope aux
        page_count .set 0
        PANEL_TABLES
kPages = page_count
pages:  .repeat kPages, n
        .addr   .ident(.sprintf("page_%d", n))
        .endrepeat
first:  .repeat kPages, n
        .byte   .ident(.sprintf("first_%d", n))
        .endrepeat
        .byte   kRows

;;; ============================================================
;;; DeskTop window

kWindow         = $80
kWidth          = 450
kHeight         = 154
kSplit          = 96
kFirstRow       = 4
kStepShift      = 4             ; 16 pixels per setting
kFooter         = 136

title:          TEXT "Appletini"
.proc winfo
window_id:      .byte   kWindow
options:        .byte   MGTK::Option::go_away_box
                .addr   title
                .res    8, 0            ; no scroll bars
                .word   kWidth, kHeight, kWidth, kHeight
port:
        DEFINE_POINT viewloc, (kScreenWidth-kWidth)/2, 30
                .addr   MGTK::screen_mapbits
                .byte   MGTK::screen_mapwidth, 0
        DEFINE_RECT maprect, 0, 0, kWidth, kHeight
                .res    8, $FF
                .byte   MGTK::colormask_and, MGTK::colormask_or
                .word   0, 0
                .byte   1, 1, MGTK::pencopy, MGTK::textbg_white
                .addr   DEFAULT_FONT, 0
.endproc
        .assert .sizeof(winfo) = 58, error, "winfo"

        EVENT_BUFFER
which_area      := event_params+5
hit_window      := event_params+6
drag_moved      := event_params+5
window_x        := event_params+5
window_y        := event_params+7
closed:         .byte   0
tracked:        .byte   0
get_port:       .byte   kWindow
                .addr   port
port:           .res    36, 0          ; MGTK GrafPort

        DEFINE_BUTTON minus, 242, kFirstRow, 29
        DEFINE_BUTTON plus, 405, kFirstRow, 29
        DEFINE_BUTTON left_button, 242, 119, 89
        DEFINE_BUTTON right_button, 345, 119, 89, kGlyphReturn
esc_label:      TEXT "Esc"
refresh_key:    TEXT "R"
refresh_label:  TEXT "Refresh"
done_label:     TEXT "Done"
revert_label:   TEXT "Revert"
keep_label:     TEXT "Keep"
unavailable:    TEXT "--"

        DEFINE_RECT divider, kSplit, 0, kSplit+1, kFooter
        DEFINE_RECT rule, 0, kFooter, kWidth, kFooter
        DEFINE_RECT selection, 0, 0, kSplit-1, 0
        DEFINE_RECT focus, 105, 0, 234, 0
        DEFINE_POINT nav_pos, 10, 11
        DEFINE_POINT name_pos, 112, 0
        DEFINE_POINT value_pos, 338, 0
        DEFINE_POINT minus_pos, 256, 0
        DEFINE_POINT plus_pos, 419, 0
minus_sign:     TEXT "-"
plus_sign:      TEXT "+"
        DEFINE_POINT firmware_pos, 112, 129
        DEFINE_POINT message_pos, kWidth/2, kFooter+13
white:          .byte   MGTK::pencopy
black_pen:      .byte   MGTK::notpencopy
invert:         .byte   MGTK::penXOR

page:           .byte   0
row:            .byte   0
index:          .byte   0
field:          .byte   0
row_count_live: .byte   0
poll_delay:     .byte   0
rows            := $1C00        ; up to seven visible setting IDs
editable        := $1C08
direction:      .byte   0

.proc RunDA
        MGTK_CALL MGTK::OpenWindow, winfo
        jsr     Refresh
        MGTK_CALL MGTK::FlushEvents
loop:   JSR_TO_MAIN JUMP_TABLE_SYSTEM_TASK
        MGTK_CALL MGTK::GetEvent, event_params
        lda     event_params::kind
        cmp     #MGTK::EventKind::key_down
        bne     :+
        jsr     Key
        jmp     check
:       cmp     #MGTK::EventKind::button_down
        bne     :+
        jsr     Click
        jmp     check
:       jsr     Preview
        beq     loop
        dec     poll_delay
        bne     loop
        copy8   #32, poll_delay
        JSR_TO_MAIN CheckPreview
        cmp     #0
        beq     loop
        jsr     Draw
check:  lda     closed
        beq     loop
        jsr     Preview
        beq     :+
        ldy     #kRevert
        JSR_TO_MAIN Confirm
:       MGTK_CALL MGTK::CloseWindow, winfo
        JSR_TO_MAIN JUMP_TABLE_CLEAR_UPDATES
        rts
.endproc

.proc Preview
        lda     ticket
        ora     ticket+1
        rts
.endproc

.proc Refresh
        JSR_TO_MAIN ReadSettings
        jmp     Draw
.endproc

.proc LeftButton
        jsr     Preview
        beq     Refresh
        ldy     #kRevert
        bne     ConfirmMode
.endproc

.proc RightButton
        jsr     Preview
        beq     Close
        ldy     #kKeep
.endproc
ConfirmMode:
        JSR_TO_MAIN Confirm
        jmp     Draw

Close:  inc     closed
        rts

.proc Key
        lda     event_params::key
        jsr     ToUpperCase
        ldx     event_params::modifiers
        beq     :+
        cmp     #kShortcutCloseWindow
        beq     Close
        rts
:       cmp     #CHAR_RETURN
        beq     RightButton
        cmp     #CHAR_ESCAPE
        bne     :+
        jsr     Preview
        beq     Close
        bne     LeftButton
:       tax
        jsr     Preview
        bne     done
        txa
        cmp     #'R'
        beq     Refresh
        cmp     #CHAR_TAB
        beq     next
        cmp     #'['
        beq     prev
        cmp     #']'
        beq     next
        cmp     #CHAR_UP
        beq     up
        cmp     #CHAR_DOWN
        beq     down
        cmp     #CHAR_LEFT
        jeq     Minus
        cmp     #'-'
        jeq     Minus
        cmp     #CHAR_RIGHT
        jeq     Plus
        cmp     #'+'
        jeq     Plus
        cmp     #'='
        jeq     Plus
done:   rts
up:     lda     row_count_live
        beq     done
        ldx     row
        bne     :+
        ldx     row_count_live
:       dex
        jmp     SelectRow
down:   lda     row_count_live
        beq     done
        ldx     row
        inx
        cpx     row_count_live
        bcc     :+
        ldx     #0
:       jmp     SelectRow
prev:   ldx     page
        bne     :+
        ldx     #kPages
:       dex
        jmp     SelectPage
next:   ldx     page
        inx
        cpx     #kPages
        bcc     SelectPage
        ldx     #0
.endproc

SelectPage:
        stx     page
        copy8   #0, row
        jmp     Draw

.proc Click
        MGTK_CALL MGTK::FindWindow, findwindow_params
        lda     hit_window
        cmp     #kWindow
        bne     done
        lda     which_area
        cmp     #MGTK::Area::close_box
        bne     :+
        MGTK_CALL MGTK::TrackGoAway, tracked
        lda     tracked
        cmp     #MGTK::goaway_canceled
        jne     Close
done:   rts
:       cmp     #MGTK::Area::dragbar
        bne     :+
        copy8   #kWindow, dragwindow_params
        MGTK_CALL MGTK::DragWindow, dragwindow_params
        bit     drag_moved
        bpl     done
        JSR_TO_MAIN JUMP_TABLE_CLEAR_UPDATES
        jmp     Draw
:       cmp     #MGTK::Area::content
        bne     done
        copy8   #kWindow, screentowindow_params
        MGTK_CALL MGTK::ScreenToWindow, screentowindow_params
        MGTK_CALL MGTK::MoveTo, window_x
        MGTK_CALL MGTK::InRect, left_button::rect
        beq     :+
        BTK_CALL BTK::Track, left_button
        jeq     LeftButton
        rts
:       MGTK_CALL MGTK::InRect, right_button::rect
        beq     :+
        BTK_CALL BTK::Track, right_button
        jeq     RightButton
        rts
:       jsr     Preview
        bne     done
        lda     window_x+1
        bne     body
        lda     window_x
        cmp     #kSplit
        bcs     body
        lda     window_y
        sec
        sbc     #3
        bcc     done
        ldx     #0
:       cmp     #10
        jcc     SelectPage
        sbc     #10
        inx
        cpx     #kPages
        bcc     :-
        rts
body:   lda     window_y
        sec
        sbc     #kFirstRow
        bcc     cancel
        .repeat aux::kStepShift
        lsr
        .endrepeat
        tax
        cpx     row_count_live
        bcs     cancel
        lda     editable,x
        beq     SelectRow
        stx     index
        jsr     RowPositions
        MGTK_CALL MGTK::InRect, minus::rect
        beq     :+
        BTK_CALL BTK::Track, minus
        bne     cancel
        copy8   index, row
        jmp     Minus
:       MGTK_CALL MGTK::InRect, plus::rect
        beq     select
        BTK_CALL BTK::Track, plus
        bne     cancel
        copy8   index, row
        jmp     Plus
cancel: rts
select: ldx     index
.endproc

;;; Move just the highlight. Repainting the entire page on every
;;; arrow key is slow on a stock Apple II.
.proc SelectRow
        cpx     row
        beq     done
        stx     next_row
        MGTK_CALL MGTK::GetWinPort, get_port
        bne     done
        MGTK_CALL MGTK::HideCursor
        MGTK_CALL MGTK::SetPort, port
        MGTK_CALL MGTK::SetPenMode, invert
        jsr     Toggle
        copy8   next_row, row
        jsr     Toggle
        MGTK_CALL MGTK::ShowCursor
done:   rts
Toggle: copy8   row, index
        jsr     RowPositions
        MGTK_CALL MGTK::PaintRect, focus
        rts
next_row:
        .byte   0
.endproc

Minus:  lda     #$FF
        bne     Edit
Plus:   lda     #1
.proc Edit
        sta     direction
        ldx     row
        cpx     row_count_live
        bcs     done
        lda     editable,x
        beq     done
        ldy     rows,x
        ;; Main selects the next speed by host, CPU and firmware.
        lda     direction
        cpy     #speed
        beq     change
        cpy     #gs_speed
        beq     change
        sty     field
        jsr     Options
        ;; Other choices follow the display list.
        ldx     #0
loop:   ldy     #0
        lda     (ptr),y
        beq     found
        inx
        NEXT_STRING
        jmp     loop
found:  ldy     field
        stx     limit
        lda     values,y
        clc
        adc     direction
        bpl     :+
        lda     limit
        sec
        sbc     #1
:       cmp     limit
        bcc     change
        lda     #0
change: sta     choice
        JSR_TO_MAIN Change
        jmp     Draw
done:   rts
limit:  .byte   0
.endproc

;;; Return the choice list for field in ptr.
.proc Options
        lda     field
        asl
        tax
        copy_indexed items, ptr
        ldy     #0
        lda     (ptr),y
        tax
        iny
        lda     (ptr),y
        sta     ptr+1
        stx     ptr
        rts
.endproc

;;; ============================================================
;;; Draw the current page and map its visible rows back to the schema.

.proc Draw
        MGTK_CALL MGTK::GetWinPort, get_port
        jne     done
        MGTK_CALL MGTK::HideCursor
        MGTK_CALL MGTK::SetPort, port
        MGTK_CALL MGTK::SetPenMode, white
        MGTK_CALL MGTK::PaintRect, winfo::maprect
        MGTK_CALL MGTK::SetPenMode, black_pen
        MGTK_CALL MGTK::PaintRect, divider
        MGTK_CALL MGTK::PaintRect, rule
        jsr     DrawPages
        jsr     DrawRows
        MGTK_CALL MGTK::MoveTo, firmware_pos
        MGTK_CALL MGTK::DrawString, firmware
        MGTK_CALL MGTK::MoveTo, message_pos
        MGTK_CALL MGTK::DrawStringCentered, message
        jsr     Preview
        beq     normal
        copy_ptr esc_label, left_button::a_shortcut
        copy_ptr revert_label, left_button::a_label
        copy_ptr keep_label, right_button::a_label
        jmp     buttons
normal: copy_ptr refresh_key, left_button::a_shortcut
        copy_ptr refresh_label, left_button::a_label
        copy_ptr done_label, right_button::a_label
buttons:
        BTK_CALL BTK::Update, left_button
        BTK_CALL BTK::Update, right_button
        MGTK_CALL MGTK::ShowCursor
done:   rts
.endproc

.proc DrawPages
        copy8   #11, nav_pos+2
        copy8   #0, index
loop:   lda     index
        asl
        tax
        copy_indexed pages, addr
        cpx     #2
        bne     :+
        lda     gs_host
        beq     :+
        copy_ptr gs_label, addr
:       MGTK_CALL MGTK::MoveTo, nav_pos
        MGTK_CALL MGTK::DrawString, SELF_MODIFIED, addr
        lda     index
        cmp     page
        bne     :+
        lda     nav_pos+2
        sec
        sbc     #8
        sta     selection+2
        adc     #8
        sta     selection+6
        MGTK_CALL MGTK::SetPenMode, invert
        MGTK_CALL MGTK::PaintRect, selection
:       lda     nav_pos+2
        clc
        adc     #10
        sta     nav_pos+2
        inc     index
        lda     index
        cmp     #kPages
        bcc     loop
        rts
.endproc

.proc DrawRows
        lda     #0
        sta     row_count_live
        ldx     page
        cpx     #1
        bne     :+
        lda     gs_host
        jne     DrawGS
:       ;; Shorten Levels if the firmware omits 640 Blend. A refresh
        ;; may also need to move the selection back to Gamma.
        ldy     first+1,x
        cpy     #gs_blend+1
        bne     :+
        lda     values+gs_blend
        cmp     #kMissing
        bne     :+
        dey
        lda     row
        cmp     #gs_blend-brightness
        bne     :+
        dec     row
:       sty     end_field
        lda     first,x
        sta     field
        copy8   #0, index
loop:   ldx     field
        cpx     #cpu
        bne     :+
        lda     gs_host
        beq     :+
        ldx     #gs_ram
        stx     field
:       cpx     #gs_ram
        bne     :+
        lda     gs_host
        beq     done
:       txa
        ldx     index
        sta     rows,x
        jsr     RowPositions
        jsr     DrawField
        inc     index
        inc     field
        lda     field
        cmp     end_field
        bcc     loop
done:   copy8   index, row_count_live
        rts
end_field:
        .byte   0
.endproc

.proc RowPositions
        lda     index
        .repeat aux::kStepShift
        asl
        .endrepeat
        adc     #kFirstRow
        sta     minus::rect+2
        sta     plus::rect+2
        sta     focus+2
        adc     #10
        sta     name_pos+2
        sta     value_pos+2
        sta     minus_pos+2
        sta     plus_pos+2
        adc     #1
        sta     minus::rect+6
        sta     plus::rect+6
        sta     focus+6
        rts
.endproc

.proc DrawField
        lda     field
        asl
        tax
        copy_indexed items, ptr
        ldy     #2
        lda     (ptr),y
        sta     readonly
        ;; Skip the choices pointer and read-only flag.
        lda     ptr
        clc
        adc     #3
        sta     addr
        lda     ptr+1
        adc     #0
        sta     addr+1
        MGTK_CALL MGTK::MoveTo, name_pos
        MGTK_CALL MGTK::DrawString, SELF_MODIFIED, addr
        lda     index
        cmp     row
        bne     :+
        MGTK_CALL MGTK::SetPenMode, invert
        MGTK_CALL MGTK::PaintRect, focus
:       ldx     index
        lda     #0
        sta     editable,x
        ldy     field
        lda     values,y
        cmp     #kMissing
        bne     available
missing:copy_ptr unavailable, ptr
        jmp     show
available:
        sta     choice
        jsr     Options
        lda     field
        cmp     #mirror
        bne     :+
        ;; Motherboard RAM always receives video. Leave the card's
        ;; saved next-boot preference alone while showing that state.
        lda     values+gs_ram
        cmp     #2
        bne     lookup
        lda     #1
        sta     choice
        sta     readonly
        bne     lookup
:       cmp     #speed
        bne     lookup
        lda     values+cpu
        cmp     #1
        beq     :+
        lda     choice
        cmp     #8              ; 66.67 MHz requires the 65816
        beq     missing
        bne     lookup
:       lda     choice
        cmp     #7
        bcs     lookup
        copy_ptr gs_presets, ptr
        inc     choice          ; 65816 IDs 0..6 match IIgs IDs 1..7
lookup: ldx     choice
        beq     controls
loop:   NEXT_STRING
        dex
        bne     loop
controls:
        jsr     Preview
        bne     show
        lda     readonly
        bne     show
        jsr     CanEdit
        bcc     show
        ldx     index
        inc     editable,x
        ;; Center the symbols even when button shortcuts are on.
        MGTK_CALL MGTK::SetPenMode, black_pen
        MGTK_CALL MGTK::FrameRect, minus::rect
        MGTK_CALL MGTK::FrameRect, plus::rect
        MGTK_CALL MGTK::MoveTo, minus_pos
        MGTK_CALL MGTK::DrawStringCentered, minus_sign
        MGTK_CALL MGTK::MoveTo, plus_pos
        MGTK_CALL MGTK::DrawStringCentered, plus_sign
show:   copy16  ptr, text_addr
        MGTK_CALL MGTK::MoveTo, value_pos
        MGTK_CALL MGTK::DrawStringCentered, SELF_MODIFIED, text_addr
        rts
readonly:
        .byte   0
.endproc

.proc CanEdit
        ldx     field
        cpx     #mono
        beq     monochrome
        cpx     #bleed
        bne     :+
monochrome:
        lda     values+output
        cmp     #1
        bne     no
        rts
:       cpx     #decoder
        bne     :+
        lda     values+output
        beq     yes
        bne     no
:       cpx     #glow
        bne     :+
        lda     gs_host
        beq     yes
        lda     values+blur
        beq     no
:       cpx     #bezel
        beq     surround
        cpx     #overlay
        bne     players
surround:
        lda     values+border
        cmp     #1
        bne     yes
        lda     values+outside
        beq     no
players:
        cpx     #player1
        bcc     yes
        cpx     #player4+1
        bcs     yes
        lda     values+slot2
        cmp     #2              ; 4Play
        beq     yes
        cmp     #3              ; SNES MAX
        bne     no
        cpx     #player3
        bcs     no
yes:    sec
        rts
no:     clc
        rts
.endproc

;;; The IIgs has no legacy video settings. Use that page for the
;;; live speed and the slots set to Your Card in its control panel.
gs_label:       TEXT "IIgs"
running_label:  TEXT "Running speed"
slots_label:    TEXT "Your Card slots"
hint:           TEXT "Refresh to check for speed overrides."
        DEFINE_POINT hint_pos, 112, 55

.proc DrawGS
        copy8   #0, index
        jsr     RowPositions
        MGTK_CALL MGTK::MoveTo, name_pos
        MGTK_CALL MGTK::DrawString, running_label
        copy_ptr unavailable, ptr
        ldx     live_speed
        cpx     #10
        bcs     show
        copy_ptr gs_presets, ptr
        txa
        beq     show
loop:   NEXT_STRING
        dex
        bne     loop
show:   copy16  ptr, addr
        MGTK_CALL MGTK::MoveTo, value_pos
        MGTK_CALL MGTK::DrawStringCentered, SELF_MODIFIED, addr
        inc     index
        jsr     RowPositions
        MGTK_CALL MGTK::MoveTo, name_pos
        MGTK_CALL MGTK::DrawString, slots_label
        MGTK_CALL MGTK::MoveTo, value_pos
        MGTK_CALL MGTK::DrawStringCentered, slot_map
        MGTK_CALL MGTK::MoveTo, hint_pos
        MGTK_CALL MGTK::DrawString, hint
        rts
.endproc

.proc ToUpperCase
        cmp     #'a'
        bcc     done
        cmp     #'z'+1
        bcs     done
        and     #$DF
done:   rts
.endproc

.endscope
aux_end = *
        .assert aux_end < DA_IO_BUFFER, error, "Aux segment too large"

;;; ============================================================
;;; Main
        .org    $0800
DA_IN_AUX_SEGMENT .set 0
        JSR_TO_AUX aux::RunDA
        rts

        PANEL_TABLES
        .assert kRows = aux::kRows, error, "Mismatched settings"

;;; SmartPort controller, unit 0, settings protocol 2. The slot ROM uses
;;; the current stack and saves $44-$47. Keep DeskTop's ALTZP and LC.
kSelector       = $89
kVersion        = 2
kPreview        = 7
SP_ENTRY        := $C70D
reply           := DA_IO_BUFFER
result          := reply+5
total           := reply+8
offset          := reply+10
count           := reply+12
msg_len         := reply+14
state           := reply+15
reply_id        := reply+96
preview_id      := reply+102
chunk           := reply+128

control         := $1F00        ; length, version, op, id, body
op              := control+3
request_id      := control+4
body            := control+6
line            := $1F80        ; partial line, including a split key or value
source          := $0A

status_params:
        .byte   3, 0
        .addr   reply
status_code:
        .byte   kSelector
        .res    4, 0            ; the ROM reads nine bytes
control_params:
        .byte   3, 0
        .addr   control
        .byte   kSelector
        .res    4, 0

signature:      .byte   "ACFG", kVersion
identity:       .byte   12, "Appletini SP"
position:       .word   0
length:         .word   0
line_len:       .byte   0
key_len:        .byte   0
polls:          .byte   0
original_op:    .byte   0
byte_count:     .word   0

.proc Status
        bit     C8OFF
        jsr     SP_ENTRY
        .byte   $00             ; STATUS
        .addr   status_params
        rts
.endproc

.proc Control
        bit     C8OFF
        jsr     SP_ENTRY
        .byte   $04             ; CONTROL
        .addr   control_params
        rts
.endproc

;;; Check the byte count before trusting any returned data.
.proc CheckStatus
        jsr     Status
        bcs     bad
        stx     byte_count
        sty     byte_count+1
        cpy     #2
        bcc     :+
        bne     bad
        cpx     #0
        bne     bad
:       tya
        bne     :+
        cpx     #128
        bcc     bad
:       ldx     #4
check:  lda     reply,x
        cmp     signature,x
        bne     bad
        dex
        bpl     check
        lda     msg_len
        cmp     #63
        bcs     bad
        lda     state
        cmp     #3
        bcs     bad
        lda     count
        adc     #128
        tax
        lda     count+1
        adc     #0
        bcs     bad
        cpx     byte_count
        bne     bad
        cmp     byte_count+1
        bne     bad
        clc
        rts
bad:    sec
        rts
.endproc

.proc ReadSettings
        php
        sei
        cld
        jsr     ClearTicket
        sta     firmware
        bit     C8OFF
        lda     $C701
        cmp     #$20
        bne     absent
        lda     $C703
        ora     $C707
        bne     absent
        lda     $C705
        cmp     #3
        bne     absent
        lda     $C7FF
        cmp     #$0A
        bne     absent
        copy8   #3, status_code
        jsr     Status
        bcs     absent
        cpy     #0
        bne     absent
        cpx     #21
        bcc     absent
        ldx     #12
name:   lda     reply+8,x
        cmp     identity,x
        bne     absent
        dex
        bpl     name

        copy8   #kSelector, status_code
        copy8   #0, polls
probe:  jsr     CheckStatus
        bcs     unsupported
        lda     state
        cmp     #1
        bne     ready
        dec     polls
        bne     probe
        jmp     Error
ready:  copy16  reply_id, request_id
        copy8   #4, control
        lda     #kRead
        jmp     Send

absent: ldax    no_card
        jmp     Fail
unsupported:
        ldax    old_firmware
        jmp     Fail
.endproc

;;; The speed lists grew in F1.4.1dev7 without a change to ACFG v2.
;;; Accept Fmajor.minor.patch with an optional dev number. Compare all
;;; parts numerically, treating a release as newer than its dev builds.
;;; Carry clear on older versions and unrecognized strings.
.proc ExtendedSpeeds
        lda     firmware+1
        cmp     #'F'
        bne     old
        ldx     #1
        ldy     #0
part:   jsr     Number
        bcs     old
        iny
        cpy     #3
        beq     suffix
        cpx     firmware
        bcs     old
        inx
        lda     firmware,x
        cmp     #'.'
        beq     part
old:    clc
        rts
suffix: cpx     firmware
        beq     stable
        txa
        clc
        adc     #3
        cmp     firmware
        bcs     old
        lda     firmware+1,x
        cmp     #'d'
        bne     old
        lda     firmware+2,x
        cmp     #'e'
        bne     old
        lda     firmware+3,x
        cmp     #'v'
        bne     old
        inx
        inx
        inx
        jsr     Number
        bcs     old
        cpx     firmware
        bne     old
        beq     compare
stable: lda     #9
        sta     parts+3
compare:
        ldy     #0
loop:   lda     parts,y
        cmp     minimum,y
        bne     done
        iny
        cpy     #4
        bne     loop
done:   rts
minimum:.byte   1, 4, 1, 7
parts:  .res    4, 0

        ;; X counts bytes consumed. Each threshold fits in one digit,
        ;; so any number above nine can saturate at nine.
.proc Number
        lda     #0
        sta     parts,y
        stx     start
next:   cpx     firmware
        bcs     finish
        lda     firmware+1,x
        cmp     #'0'
        bcc     finish
        cmp     #'9'+1
        bcs     finish
        lda     parts,y
        bne     many
        lda     firmware+1,x
        and     #$0F
        jmp     store
many:   lda     #9
store:  sta     parts,y
        inx
        bne     next
finish: cpx     start
        beq     missing
        clc
missing:rts
start:  .byte   0
.endproc
.endproc

;;; Y = speed row, choice = direction. Return a protocol ID in choice.
;;; The IIgs Stock preset belongs between 1 and 2.8 MHz. Elsewhere,
;;; 66.67 MHz precedes TURBO and needs no TURBO permission.
.proc StepSpeed
        sty     setting
        jsr     ExtendedSpeeds
        ldx     setting
        bcc     original
        cpx     #aux::gs_speed
        bne     legacy
        copy_ptr gs_new, source
        ldy     #10
        bne     count
legacy: lda     values+aux::cpu
        cmp     #1              ; 65816
        bne     standard
        copy_ptr e_new, source
        ldy     #8
        bne     turbo
original:
        cpx     #aux::gs_speed
        bne     standard
        copy_ptr gs_old, source
        ldy     #8
        bne     count
standard:
        copy_ptr e_old, source
        ldy     #7
turbo:  lda     values+aux::turbo
        cmp     #1
        bne     count
        iny
count:  sty     limit
        lda     values,x
        ldy     #0
find:   cmp     (source),y
        beq     step
        iny
        cpy     limit
        bcc     find
        ;; CUSTOM is display-only. Step from it to the first or last ID.
step:   tya
        clc
        adc     choice
        bpl     :+
        lda     limit
        sec
        sbc     #1
:       cmp     limit
        bcc     :+
        lda     #0
:       tay
        lda     (source),y
        sta     choice
        ldy     setting
        rts
setting:.byte   0
limit:  .byte   0
gs_new: .byte   1, 9, 2, 3, 4, 5, 6, 7, 8, 0
gs_old: .byte   1, 2, 3, 4, 5, 6, 7, 0
e_new:  .byte   0, 1, 2, 3, 4, 5, 6, 8, 7
e_old:  .byte   0, 1, 2, 3, 4, 5, 6, 7
.endproc

;;; Y = setting, choice = speed direction or new index for other rows.
.proc Change
        php
        sei
        cld
        cpy     #aux::speed
        beq     speed
        cpy     #aux::gs_speed
        bne     build
speed:  jsr     StepSpeed
build:  tya
        asl
        tax
        copy_indexed items, ptr
        ldy     #0
        lda     (ptr),y
        tax
        iny
        lda     (ptr),y
        pha
        iny
        lda     (ptr),y
        sta     key_len
        stx     source          ; save the choice list pointer during the copy
        ldx     #0
key:    iny
        lda     (ptr),y
        sta     body,x
        inx
        cpx     key_len
        bne     key
        lda     #'='
        sta     body,x
        inx
        pla
        sta     ptr+1
        copy8   source, ptr
find:   ldy     #0
        lda     (ptr),y
        jeq     Error
        ldy     choice
        beq     append
        dec     choice
        NEXT_STRING
        jmp     find
append: sta     key_len
value:  iny
        lda     (ptr),y
        sta     body,x
        inx
        cpy     key_len
        bne     value
        txa
        clc
        adc     #4
        sta     control
        lda     #kSet
        jmp     Send
.endproc

;;; Y = KEEP or REVERT. The preview ID belongs in the body, not the header.
.proc Confirm
        php
        sei
        cld
        copy16  ticket, body
        copy8   #6, control
        tya
        jmp     Send
.endproc

;;; Check the card's own timer while the preview buttons are visible.
.proc CheckPreview
        php
        sei
        cld
        jsr     CheckStatus
        bcs     changed
        lda     preview_id
        cmp     ticket
        bne     changed
        lda     preview_id+1
        cmp     ticket+1
        bne     changed
        plp
        lda     #0
        rts
changed:
        plp
        jsr     ReadSettings
        lda     #1
        rts
.endproc

.proc Send
        sta     op
        sta     original_op
        copy8   #kVersion, control+2
        lda     #0
        sta     control+1
        sta     position
        sta     position+1
        sta     line_len
        sta     key_len
        inc     request_id
        bne     :+
        inc     request_id+1
        bne     :+
        inc     request_id
:       ;; Keep the original trial ID across a premature KEEP. The
        ;; frontend may need more time to switch the display.
        jsr     ResetValues
part:   jsr     Control
        jcs     Error
        copy8   #0, polls
poll:   jsr     CheckStatus
        jcs     Error
        lda     reply_id
        cmp     request_id
        jne     Error
        lda     reply_id+1
        cmp     request_id+1
        jne     Error
        lda     state
        cmp     #2
        beq     ready
        cmp     #1
        jne     Error
        dec     polls
        bne     poll
        jmp     Error

ready:  lda     offset
        cmp     position
        jne     Error
        lda     offset+1
        cmp     position+1
        jne     Error
        ora     position
        bne     later
        copy16  total, length
        lda     length+1
        cmp     #16
        bcc     later
        jne     Error
        lda     length
        jne     Error
later:  lda     total
        cmp     length
        jne     Error
        lda     total+1
        cmp     length+1
        jne     Error
        jsr     ParseChunk
        jcs     Error
        lda     position+1
        cmp     length+1
        bcc     more
        jne     Error
        lda     position
        cmp     length
        beq     finish
        jcs     Error
more:   lda     count
        ora     count+1
        jeq     Error
        copy16  position, body
        copy8   #6, control
        copy8   #kSelect, op
        jmp     part
finish: lda     line_len
        jne     Error
        ldx     #0
version:
        lda     reply+16,x
        beq     got_version
        jsr     DisplayChar
        sta     firmware+1,x
        inx
        cpx     #16
        bne     version
got_version:
        stx     firmware
        copy8   reply+98, live_speed
        lda     reply+100
        and     #1
        beq     no_map
        lsr     reply+99        ; skip bit 0
        ldx     #0
        ldy     #'1'
slot:   lsr     reply+99
        tya
        bcs     :+
        lda     #'-'
:       sta     slot_map+1,x
        inx
        iny
        cpy     #'8'
        beq     map_done
        lda     #' '
        sta     slot_map+1,x
        inx
        bne     slot
map_done:
        txa
no_map: sta     slot_map
        lda     result
        cmp     #3              ; v2 builds with a IIgs-only backend
        bne     :+
        lda     length
        ora     length+1
        bne     :+
        ldax    host_locked
        jmp     Fail
:
        ;; A preview can fail or expire between two SELECTs. Its
        ;; snapshot can still describe the trial mode. Don't use it.
        lda     result
        cmp     #6
        bne     :+
        jsr     ResetValues
:       lda     preview_id
        cmp     ticket
        bne     clear
        lda     preview_id+1
        cmp     ticket+1
        beq     status
clear:  jsr     ClearTicket
        lda     result
        cmp     #kPreview
        bne     status
        lda     original_op
        cmp     #kSet
        bne     status
        lda     preview_id
        cmp     request_id
        bne     expired
        lda     preview_id+1
        cmp     request_id+1
        bne     expired
        copy16  preview_id, ticket
        jmp     status
expired:
        plp
        jmp     ReadSettings

status: ldx     msg_len
        beq     fallback
        stx     message
msg:    lda     reply+31,x
        jsr     DisplayChar
        sta     message,x
        dex
        bne     msg
        jmp     Publish
fallback:
        ldax    unsaved
        ldy     result
        cpy     #4
        jeq     SetMessage
        ldax    refused
        cpy     #0
        jne     SetMessage
        ldax    saved
        ldy     original_op
        cpy     #kRead
        bne     SetMessage
        ldax    help
        jmp     SetMessage
.endproc

.proc DisplayChar
        cmp     #32
        bcc     invalid
        cmp     #127
        bcs     invalid
        rts
invalid:
        lda     #'?'
        rts
.endproc

.proc ClearTicket
        lda     #0
        sta     ticket
        sta     ticket+1
        rts
.endproc

.proc ResetValues
        copy8   #0, gs_host
        ldx     #kRows-1
        lda     #kMissing
loop:   sta     values,x
        dex
        bpl     loop
        rts
.endproc

Error:  ldax    failed
Fail:   stax    ptr
        jsr     ClearTicket
        jsr     ResetValues
        jmp     CopyMessage
SetMessage:
        stax    ptr
CopyMessage:
        ldy     #0
        lda     (ptr),y
        tay
:       lda     (ptr),y
        sta     message,y
        dey
        bpl     :-

Publish:
        ldx     #kStateSize
        sta     RAMWRTON
:       lda     values-1,x
        sta     values-1,x
        dex
        bne     :-
        sta     RAMWRTOFF
        plp
        rts

no_card:        TEXT "No Appletini in slot 7."
old_firmware:   TEXT "Update Appletini firmware for settings service v2."
host_locked:    TEXT "Host unavailable. Check firmware. II, II+ and //e need dev79."
unsaved:        TEXT "Applied in memory. The card could not save the change."
failed:         TEXT "Could not read settings. Refresh before editing."
refused:        TEXT "The card declined the change."
saved:          TEXT "Saved."
help:           TEXT "Tab changes page. Up/down selects. Use + or - to edit."

;;; Stream the snapshot. Keep one partial line across SELECT requests.
;;; Each key/value pair occupies at most 47 + 1 + 47 bytes.
.proc ParseChunk
        copy_ptr chunk, source
next:   sec
        lda     source
        sbc     #<chunk
        tax
        lda     source+1
        sbc     #>chunk
        cmp     count+1
        bne     read
        cpx     count
        beq     done
read:   ldy     #0
        lda     (source),y
        inc     source
        bne     :+
        inc     source+1
:       inc     position
        bne     :+
        inc     position+1
:       ldx     line_len
        cmp     #10
        beq     newline
        cpx     #95
        bcs     bad
        cmp     #33
        bcc     bad
        cmp     #127
        bcs     bad
        cmp     #'='
        bne     store
        cpx     #0
        beq     bad
        cpx     #48
        bcs     bad
        ldy     key_len
        bne     bad
        stx     key_len
store:  sta     line,x
        inc     line_len
        bne     next
newline:
        lda     key_len
        beq     bad
        txa
        sec
        sbc     key_len
        sbc     #1
        beq     bad
        cmp     #48
        bcs     bad
        jsr     Match
        lda     #0
        sta     key_len
        sta     line_len
        beq     next
bad:    sec
        rts
done:   clc
        rts
.endproc

;;; A = value length. Ignore new firmware keys and unknown values.
.proc Match
        sta     value_len
        ldx     #0
item:   copy_indexed items, ptr
        ldy     #2
        lda     (ptr),y
        cmp     key_len
        bne     skip
        clc
        adc     #2
        tay
key:    lda     (ptr),y
        cmp     line-3,y
        bne     skip
        dey
        cpy     #2
        bne     key
        txa
        lsr
        tax
        ;; Detect a IIgs from the keys before looking up their values.
        ;; A new preset must not switch the user to the //e pages.
        cpx     #aux::gs_blend
        beq     gs
        cpx     #aux::gs_ram
        bcc     options
        cpx     #aux::mirror+1
        bcs     options
gs:     copy8   #1, gs_host
options:ldy     #0
        lda     (ptr),y
        pha
        iny
        lda     (ptr),y
        sta     ptr+1
        pla
        sta     ptr
        copy8   #0, choice
        lda     key_len
        clc
        adc     #<line
        sta     compare
option: ldy     #0
        lda     (ptr),y
        beq     done
        cmp     value_len
        bne     advance
        tay
value:  lda     (ptr),y
compare := *+1
        cmp     line,y
        bne     advance
        dey
        bne     value
        lda     choice
        sta     values,x
done:   rts
advance:
        inc     choice
        NEXT_STRING
        jmp     option
skip:   inx
        inx
        cpx     #kRows*2
        jcc     item
        rts
value_len:
        .byte   0
.endproc

main_end = *
        .assert main_end < DA_IO_BUFFER, error, "Main segment too large"
