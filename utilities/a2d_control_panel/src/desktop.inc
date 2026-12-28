;;; Apple II DeskTop 1.6 desk accessory interface.
;;; Public call numbers and record layouts used by this panel.
;;; Reference: a2stuff/a2d 26439e44, src/desk_acc/API.md,
;;; src/desktop/desktop.inc, src/mgtk/mgtk.inc and src/toolkits/btk.inc.
;;; The running DeskTop supplies all three entry points in Aux memory.

        .setcpu "6502"
        .macpack longbranch

DA_IO_BUFFER             = $1C00
DEFAULT_FONT             = $8800
JUMP_TABLE_CLEAR_UPDATES = $4006
JUMP_TABLE_SYSTEM_TASK   = $4009
RAMWRTOFF                = $C004
RAMWRTON                 = $C005
C8OFF                    = $CFFF

CHAR_LEFT       = $08
CHAR_TAB        = $09
CHAR_DOWN       = $0A
CHAR_UP         = $0B
CHAR_RETURN     = $0D
CHAR_RIGHT      = $15
CHAR_ESCAPE     = $1B
kScreenWidth    = 560
kShortcutCloseWindow = 'W'
kGlyphReturn    = CHAR_RETURN

.scope MGTK
SetPort            = $04
SetPenMode         = $07
MoveTo             = $0E
PaintRect          = $11
FrameRect          = $12
InRect             = $13
ShowCursor         = $25
HideCursor         = $26
GetEvent           = $2A
FlushEvents        = $2B
OpenWindow         = $38
CloseWindow        = $39
GetWinPort         = $3C
FindWindow         = $40
TrackGoAway        = $43
DragWindow         = $44
ScreenToWindow     = $46
DrawString         = $5D
DrawStringCentered = $62
screen_mapbits     = $2000
screen_mapwidth    = $80
colormask_and      = $FF
colormask_or       = 0
pencopy            = 0
penXOR             = 2
notpencopy         = 4
textbg_white       = $7F
goaway_canceled    = 0
.enum Area
        content = 2
        dragbar = 3
        close_box = 5
.endenum
.enum Option
        go_away_box = 2
.endenum
.enum EventKind
        button_down = 1
        key_down = 3
.endenum
.endscope

.scope BTK
Update = 1
Track  = 4
.endscope

;;; The caller passes an inline command and parameter address. Some
;;; labels vary by page, so expose their pointer operands for updates.
SELF_MODIFIED = $1234
.macro MGTK_CALL method, params, operand
        jsr     $4000
        .byte   method
.ifnblank operand
        operand := *
.endif
.ifblank params
        .word   0
.else
        .word   params
.endif
.endmacro

.macro BTK_CALL method, params
        jsr     $4003
        .byte   method
        .word   params
.endmacro

.macro JSR_TO_MAIN target
        lda     #<target
        ldx     #>target
        jsr     $D00F
.endmacro

.macro JSR_TO_AUX target
        lda     #<target
        ldx     #>target
        jsr     $D000
.endmacro

.macro DEFINE_POINT name, px, py
name:   .word   px, py
.endmacro

.macro DEFINE_RECT name, left, top, right, bottom
name:   .word   left, top, right, bottom
.endmacro

.macro DEFINE_BUTTON name, left, top, width, shortcut
.proc name
        .byte   kWindow
a_label:
        .word   0
a_shortcut:
.ifblank shortcut
        .word   0
.else
        .word   key
.endif
rect:   .word   left, top, left+width-1, top+11
        .byte   0
.ifnblank shortcut
key:    .byte   1, shortcut
.endif
.endproc
.endmacro

;;; The four MGTK calls share the mouse coordinates at bytes 1..4.
.macro EVENT_BUFFER
.proc event_params
kind:   .byte   0
key:    .byte   0
modifiers:
        .res    8, 0
.endproc
findwindow_params := event_params+1
dragwindow_params := event_params
screentowindow_params := event_params
.endmacro

.macro PASCAL_STRING str
        .byte   .strlen(str), str
.endmacro

.macro copy8 from, dest
        lda     from
        sta     dest
.endmacro

.macro copy16 from, dest
        lda     from
        sta     dest
        lda     from+1
        sta     dest+1
.endmacro

.macro copy_ptr value, dest
        lda     #<value
        sta     dest
        lda     #>value
        sta     dest+1
.endmacro

.macro copy_indexed table, dest
        lda     table,x
        sta     dest
        lda     table+1,x
        sta     dest+1
.endmacro

.macro ldax value
        lda     #<value
        ldx     #>value
.endmacro

.macro stax dest
        sta     dest
        stx     dest+1
.endmacro
