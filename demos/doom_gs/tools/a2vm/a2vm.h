/* SPDX-License-Identifier: GPL-3.0-only */
/*
 * a2vm: the model of the DOOM GS port's target, an enhanced Apple //e
 * with an Appletini card.
 *
 * This file is the machine around the W65C02S core of cpu65c02.h:
 *
 *   - the enhanced //e memory map with 128 RamWorks banks of 64 KB
 *     selected by $C071/$C073, RAMRD, RAMWRT, ALTZP, 80STORE, PAGE2,
 *     HIRES and the language card of main and of each aux bank;
 *   - the devices the existing Doom port touches: keyboard, $C019, Open
 *     and Solid Apple, paddles, speaker, NEWVIDEO, the Appletini mouse
 *     card in slot 2 with its VBL interrupt, the Phasor in slot 4 (its
 *     registers), and the memory API FIFO at $CFF0-$CFF2 in slot 7;
 *   - a trap of the ProDOS MLI entry (prodos.h);
 *   - optionally, the zero-page bank pair of the firmware design
 *     (README.md, "The zero-page bank pair"), which is not in F1.2.1:
 *     off unless armed.
 *
 * Every rule was first written to follow a2sim.py, the Python model the
 * earlier Appletini Doom port was developed on (not in this repository),
 * cycle for cycle; README.md lists where that model departs from the
 * hardware.
 *
 * Two cores run on this bus:
 *
 *   A2VM_CORE_PY65     the compatibility core (py65core.h): the
 *                      instruction semantics, memory accesses and cycle
 *                      counts of py65's 65C02, the core a2sim.py uses,
 *                      with a2sim.py's I/O surcharge, interrupt delivery
 *                      and idle skipping.
 *   A2VM_CORE_W65C02S  the exact W65C02S of cpu65c02_core.h: every bus
 *                      cycle of the chip, dummy reads included, one cycle
 *                      a bus access.
 *
 * The machine is deterministic: it reads no host time and no randomness.
 */
#ifndef A2VM_H
#define A2VM_H

#include "cost.h"
#include "cpu65c02.h"
#include "prodos.h"

#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

enum {
    A2VM_BANK_SIZE = 0x10000,
    A2VM_MAX_BANKS = 128,
    A2VM_FRAME_1MHZ = 17030,        /* 262 lines of 65 cycles */
    A2VM_LINES = 262,
    A2VM_VBL_LINE = 192,
    A2VM_TURBO_FRAME = 1250000,     /* a2sim.py's historical "turbo" frame */
    A2VM_MAX_IDLE = 16,
    A2VM_MAX_IRQ_BOUNDS = 24,
    A2VM_MAX_KEYS = 256,
    A2VM_AMEM_BUFFER = 0x10100
};

typedef enum { A2VM_CORE_PY65, A2VM_CORE_W65C02S } a2vm_core;

/* Appletini slot-2 selection (README_SLOT2_GAMEPADS.md). Gamepad masks
   are active high, in SNES serial order, independent of host labels. */
enum {
    A2VM_SLOT2_OFF = 0, A2VM_SLOT2_MOUSE = 1,
    A2VM_SLOT2_FOUR_PLAY = 2, A2VM_SLOT2_SNES_MAX = 3
};
enum {
    A2VM_PAD_B = 1 << 0, A2VM_PAD_Y = 1 << 1,
    A2VM_PAD_SELECT = 1 << 2, A2VM_PAD_START = 1 << 3,
    A2VM_PAD_UP = 1 << 4, A2VM_PAD_DOWN = 1 << 5,
    A2VM_PAD_LEFT = 1 << 6, A2VM_PAD_RIGHT = 1 << 7,
    A2VM_PAD_A = 1 << 8, A2VM_PAD_X = 1 << 9,
    A2VM_PAD_L = 1 << 10, A2VM_PAD_R = 1 << 11
};

/* The switches of a2sim.Machine.sw, in the order of its SWITCH_PAIRS
   ($C000-$C00F writes set the pair low >> 1) then the video switches. */
typedef enum {
    SW_STORE80, SW_RAMRD, SW_RAMWRT, SW_INTCXROM, SW_ALTZP, SW_SLOTC3ROM,
    SW_COL80, SW_ALTCHAR, SW_TEXT, SW_MIXED, SW_PAGE2, SW_HIRES, SW_COUNT
} a2vm_switch;

extern const char *const a2vm_switch_names[SW_COUNT];

/* The Appletini's AppleMouse-compatible card (a2sim.MouseCard,
   hdl/apple/mouse_card.sv). */
typedef struct {
    int32_t x, y;
    uint16_t pos_x, sample_x, sample_y;
    uint8_t pos_y_lo;
    uint8_t buttons, prev_buttons;
    uint8_t moved, move_irq, button_pending, vbl_pending, irq;
    uint8_t mode, clamp_axis, seq, connected;
    int32_t clamp[2][2];            /* per axis: min, max */
    int32_t ps_x, ps_y;
    uint8_t ps_buttons;
    uint64_t log_reads, log_writes; /* a2sim's log, counted */
} a2vm_mouse;

/* --mouse-rom: an AppleMouse II that runs Apple's own ROM (342-0270-C,
   2 KB: eight banks of 256 bytes, each in turn at $Cn00-$CnFF), behind
   its 6520 PIA at $C0n0-$C0n3 and the 6805 controller that answers it,
   as GSSquared's applemouseiii models them (PIA6520.cpp and
   MouseController.cpp, after A2Pico's mouse-interface): the controller
   runs at each PIA access and at each VBL, so it answers at once. The
   ROM is read from a path given at run time; a2vm holds no copy. */
typedef struct {
    /* the PIA (port A the data, port B the handshake and the bank) */
    uint8_t ddra, ddrb, ora, orb, cra, crb, ia, ib;
    /* the controller */
    uint8_t command, read_buffer[8], write_buffer[8];
    uint8_t read_pos, write_pos, last_port_b, old_int;
    uint8_t mode, int_state, irq, vbl_pending, last_bank;
    uint8_t button0, button1, last_button0, last_button1;
    int16_t x, y, last_x, last_y;
    int16_t clamp_min_x, clamp_min_y, clamp_max_x, clamp_max_y;
    uint16_t intervbl;
    uint8_t rom[2048];
    /* counted, for the state */
    uint64_t commands[16];          /* by the command's high nibble */
    uint64_t irq_asserts, irq_releases, vbls, pia_reads, pia_writes;
    uint64_t bank_switches;
} a2vm_romouse;

/* The Phasor in slot 4, as far as a2sim.Phasor models it. */
typedef struct {
    int64_t t1_start[2];
    uint8_t mode;
    struct { uint8_t orb, ora, ddrb, ddra; } via[2];
    uint8_t ay[4][16];
    uint8_t latched[4];
    uint8_t selected[2][2];
    uint8_t ssi_dur, ssi_rate, ssi_running;
    int64_t ssi_started;
    uint64_t ssi_phonemes;
    uint64_t ay_writes;             /* a2sim's log, counted */
    /* --via-timers (README.md, "The VIA timers"): timer 1 of each VIA as
       via6522.v runs it; unused otherwise. At bus clock t1_start the
       counter held `load`; it counts down to 0, then $FFFF, then reloads
       the latch, one step an Apple bus cycle. */
    struct {
        uint8_t latch_lo, latch_hi, acr, ifr, ier;
        uint8_t armed;              /* one-shot: the next time-out flags */
        uint16_t load;
        int64_t flag_bus;           /* the next IFR bit 6, bus clock; -1 */
    } t1[2];
    uint64_t t1_clock;              /* the earliest flag, machine clock */
} a2vm_phasor;

/* The memory API of README_MEMORY_API.md (version 1) behind the FIFO at
   $CFF0-$CFF2, as a2sim.FakeSmartPortMemory models it. */
typedef struct {
    uint8_t supported, available, private_port, never_ready;
    uint8_t selected, ready;
    uint8_t rom[256];
    uint8_t caps[32];
    uint8_t *input;                 /* A2VM_AMEM_BUFFER bytes */
    size_t input_length;
    uint8_t output[64];
    size_t output_length;
    uint64_t requests, completed;
    uint8_t last_family, last_result;
} a2vm_amem;

/* An idle loop the model skips (a2sim.Machine.idle_pcs): at `pc`, when
   every condition holds, time moves to the next VBL or the next line 0
   instead of the loop running. */
typedef enum { A2VM_IDLE_VBL, A2VM_IDLE_LINE0 } a2vm_idle_kind;

enum { A2VM_IDLE_BYTES = 4 };

typedef struct {
    uint16_t pc;
    uint8_t kind;                   /* a2vm_idle_kind */
    uint8_t need_main_zp;           /* ALTZP must be off */
    uint8_t need_vbl;               /* in vertical blanking */
    uint8_t compare;                /* the two words below are equal */
    uint16_t word_a, word_b;
    uint8_t store_a, store_b;       /* their storage: 0 main, 2 main LC
                                       (a2vm_storage's kinds) */
    uint8_t byte_count;             /* the main bytes below hold these
                                       values */
    uint16_t byte_addr[A2VM_IDLE_BYTES];
    uint8_t byte_value[A2VM_IDLE_BYTES];
} a2vm_idle;

/* A range of storage, for the write log and range snapshots: the
   storage kinds of a2vm_storage (main, aux bank, main LC $C000-$FFFF,
   main LC bank 1 $D000-$DFFF), or A2VM_RANGE_CPU, the CPU's address
   whatever it reaches (I/O and write-protected pages included). An aux
   bank's language card is in its $C000-$FFFF: bank 2 at $D000-$FFFF,
   bank 1 at $C000-$CFFF. `low` and `high` are inclusive. */
enum {
    A2VM_RANGE_MAIN, A2VM_RANGE_AUX, A2VM_RANGE_LC, A2VM_RANGE_LC1,
    A2VM_RANGE_CPU, A2VM_MAX_RANGES = 256
};

typedef struct {
    uint8_t kind, bank_low, bank_high;  /* banks: aux only */
    uint16_t low, high;
} a2vm_range;

/* The zero-page bank pair. `address` is the pair's first byte (zp_rd),
   0 when the pair is off; zp_wr is address + 1. `rd` and `wr` are the
   registers: 0 follows the switches, 1-126 is the $C073 bank that data
   reads (writes) of $0200-$BFFF reach. */
typedef struct {
    uint8_t armed, address, rd, wr;
    uint64_t enables;               /* $C069 writes while armed */
    uint64_t loads;                 /* main zero-page writes that set rd
                                       or wr */
    uint64_t reads, writes;         /* redirected accesses */
    uint64_t firmware;              /* redirected accesses made with the
                                       PC in $C100-$CFFF or in the ROM */
    uint64_t amem;                  /* memory API requests made with rd or
                                       wr nonzero */
} a2vm_zpbank;

/* --blockdev SLOT:FILE[:ro] (README.md, "The block device"): a ProDOS
   block device in a slot, one drive, whose blocks are FILE's 512-byte
   blocks. Its slot ROM has a ProDOS block device's ID bytes ($Cn01 $20,
   $Cn03 $00, $Cn05 $03) and its driver's entry at $Cn0A ($CnFF $0A); in
   slot 7 with --amem it is the memory API's ROM, as on the Appletini,
   whose SmartPort serves both. When the CPU is about to run the entry,
   a2vm does the call (zero page $42 the command, $43 the unit, $44-$45
   the buffer, $46-$47 the block, through the bus), writes MSLOT ($07F8)
   as the Appletini's firmware does, and returns as RTS with A the error
   and C set on one. A write goes to FILE at once. */
#define A2VM_BLOCKDEV_NOTES 16
typedef struct {
    int slot;
    int read_only;
    FILE *file;
    uint32_t blocks;
    uint64_t calls, statuses, reads, writes, errors;
    uint8_t last_command, last_unit, last_error;
    uint16_t last_block;
    uint16_t written[A2VM_BLOCKDEV_NOTES];  /* the blocks written, the first */
    unsigned written_count;
} a2vm_blockdev;

/* --vidhd SLOT (README.md, "The VidHD"): a VidHD card as DOOM sees it on
   a //e with RamWorks. Its slot ROM reads $24 $EA $4C at $Cn00-$Cn02
   (AppleWin's VidHD.cpp IORead, GSSquared's vidhd.cpp); it keeps its own
   copy of the SHR screen, fed by every CPU write that reaches aux memory
   at $2000-$9FFF, whatever the $C073 bank (the card sees RAMWRT, 80STORE
   and PAGE2 on the bus, not RamWorks' bank), gated by its copy of the
   IIgs SHADOW register $C035 with the IIgs rules: $2000-$3FFF shadowed
   when bit 3 is 0 or bits 1 and 4 are both 0, $4000-$5FFF the same with
   bit 2, $6000-$9FFF when bit 3 is 0. Its counts: the writes it took from
   a bank other than 0 (`foreign`: they corrupt its picture), aux 0's
   writes it did not take (`unshadowed`: its picture goes stale), the
   $C030-$C03F accesses (each one toggles a //e's speaker) and how many of
   them came as back-to-back pairs (an access in the very next
   instruction), and the checks at chosen PCs that its copy equals aux
   bank 0's $2000-$9FFF. Off (slot 0) in every other run. */
enum { A2VM_VIDHD_CHECKS = 64, A2VM_VIDHD_RECORDS = 8 };

typedef struct {
    uint16_t pc, address;
    uint8_t bank;
    uint32_t count;                 /* a check: the bytes that differ */
    uint64_t clock;
} a2vm_vidhd_note;

typedef struct {
    int slot;                       /* 1-7; 0: no VidHD */
    uint8_t shadow;                 /* its copy of $C035 (0 at power-on) */
    uint8_t *copy;                  /* 32 KB: its SHR, aux $2000-$9FFF */
    uint64_t c035_writes, fed, foreign, unshadowed;
    uint64_t foreign_after;         /* foreign writes after the first
                                       $C035 write (a program's) */
    a2vm_vidhd_note foreign_notes[A2VM_VIDHD_RECORDS];
    a2vm_vidhd_note unshadowed_notes[A2VM_VIDHD_RECORDS];
    /* the speaker: $C030-$C03F accesses */
    uint64_t speaker, pairs, unpaired;
    int pending;                    /* an access waiting for its pair */
    uint64_t pending_instruction;
    uint16_t pending_pc, pending_address;
    a2vm_vidhd_note unpaired_notes[A2VM_VIDHD_RECORDS];
    /* the checks: a bit a PC (8,192 bytes), the PCs and their counts */
    uint8_t *check_map;
    uint16_t check_pcs[A2VM_VIDHD_CHECKS];
    uint64_t checks[A2VM_VIDHD_CHECKS], mismatches[A2VM_VIDHD_CHECKS];
    unsigned check_count;
    a2vm_vidhd_note mismatch_notes[A2VM_VIDHD_RECORDS];
    uint64_t mismatch_total;
    /* $C035 writes between two visits of the first check PC (a frame's,
       when it is the kernel's K_END): a histogram, 31 and more last */
    uint64_t c035_at_first, between[32];
} a2vm_vidhd;

/* The registers of the compatibility core (py65's MPU). P keeps bit 4 as
   py65 does: set by reset, PLP and RTI, cleared by an interrupt. */
typedef struct {
    uint16_t pc;
    uint8_t a, x, y, sp, p;
    uint8_t waiting;
} a2vm_py65_regs;

typedef struct a2vm {
    a2vm_core core;
    a2vm_py65_regs r;               /* A2VM_CORE_PY65 */
    cpu65c02 cpu;                   /* A2VM_CORE_W65C02S */
    uint64_t py65_cycles;           /* the clock of the compatibility core */
    uint64_t *clock;                /* raw clock of the core in use */
    /* Optional stable guest timeline (live CPU speed changes). Existing
       users leave these NULL. Devices use a2vm_now, not raw CPU cycles. */
    uint64_t (*clock_read)(const struct a2vm *m);
    void (*clock_advance)(struct a2vm *m, uint64_t target);
    void *clock_context;

    /* time */
    uint64_t frame_cycles, vbl_start, io_cycles, next_vbl;
    uint64_t frame_1mhz;            /* Apple cycles a video frame */
    uint64_t idle_cycles, irqs, io_accesses;
    uint64_t video_writes, shr_writes, speaker_toggles;
    uint64_t instructions;

    /* memory */
    uint8_t main[A2VM_BANK_SIZE];
    uint8_t lc[0x4000];             /* main LC: index = address - $C000 */
    uint8_t lc1[0x1000];            /* main LC bank 1 $D000-$DFFF */
    uint8_t rom[0x4000];            /* $C000-$FFFF */
    uint8_t *aux_banks;             /* ramworks_banks * 64 KB */
    uint8_t *aux;                   /* the selected bank */
    unsigned ramworks_banks, bank;
    uint8_t sw[SW_COUNT];
    uint8_t lc_read, lc_write, lc_prewrite, lc_bank2;
    uint8_t newvideo;

    /* the pages of $0000-$FFFF for reads and writes; NULL is the slow
       path. wflag: 1 counts a video write, 3 a video and an SHR write */
    const uint8_t *rpage[256];
    uint8_t *wpage[256];
    uint8_t wflag[256];
    uint8_t vflag[256];             /* --vidhd: 1 for a page whose writes
                                       reach aux $2000-$9FFF (any bank) */

    /* keyboard, game port, speaker */
    struct { uint64_t when; uint8_t key; } keys[A2VM_MAX_KEYS];
    unsigned key_count;
    uint8_t key_latch, key_held;
    uint8_t buttons[3];
    int64_t paddles[4], paddle_trigger;
    uint8_t paddle_values[4];       /* live axes; paddles[] is the last
                                       trigger's 4 + 11 * value snapshot */
    uint16_t pad_buttons[4], snes_buttons[2];
    uint8_t pad_present, snes_present, snes_bit;
    int slot2_mode;
    uint8_t slot2_mouse_kind;       /* saved legacy mouse variant flags */

    /* slots */
    int mouse_on, phasor_slot, mouse_slot;
    int mouse_plain;                /* --mouse-plain: an AppleMouse-style
                                       ROM in slot 2, no registers */
    int mouse_apple;                /* --mouse-apple: an AppleMouse II in
                                       slot 2, its firmware's entry points
                                       serviced at a high level (README.md,
                                       "The AppleMouse II"); its state is
                                       `mouse`'s position, buttons, clamps,
                                       mode and pending interrupts */
    uint64_t mouse_calls[8];        /* its firmware calls, by entry
                                       (SETMOUSE .. INITMOUSE) */
    a2vm_mouse mouse;
    int mouse_rom;                  /* --mouse-rom: an AppleMouse II
                                       running Apple's ROM (romouse) */
    int mouse_no_vbl;               /* --mouse-no-vbl: its VBL never
                                       reaches the controller */
    a2vm_romouse romouse;
    a2vm_phasor phasor;
    int amem_on;
    a2vm_amem amem;

    /* Optional external C000-CFFF device interception. Read: -1 means
       unhandled, 0..255 is data. Write: 0 means unhandled, 1 handled.
       Handled accesses receive normal io_cycles/io_accesses accounting;
       unhandled accesses follow the built-in devices. Hooks must not
       recursively access the same address through a2vm_read/write. */
    int (*device_read)(struct a2vm *m, uint16_t address);
    int (*device_write)(struct a2vm *m, uint16_t address, uint8_t value);
    void *device_context;

    /* Timestamped sound changes; NULL observers incur no synthesis work.
       AY chips 0/1 are VIA0 primary/secondary, 2/3 VIA1, 4 SuperSprite.
       Event kinds: 0 write, 1 reset, 2 Phasor mode, 3 speaker level.
       Speech callbacks supply an optional complete external controller. */
    void (*sound_event)(struct a2vm *, unsigned kind, unsigned chip,
                        unsigned reg, unsigned value);
    int (*speech_read)(struct a2vm *, unsigned address);
    void (*speech_write)(struct a2vm *, unsigned address, uint8_t value);
    void (*service_hook)(struct a2vm *);
    void *sound_context;
    uint8_t dhires;


    /* the MLI trap */
    a2vm_prodos *prodos;
    uint8_t mli_hi_pending, mli_hi_value;
    uint16_t mli_hi_address;

    a2vm_idle idle[A2VM_MAX_IDLE];
    unsigned idle_count;
    uint8_t idle_map[8192];         /* one bit a PC with an idle entry */

    /* the cost model (cost.h), or NULL */
    a2vm_cost *cost;

    /* An observer of the instructions at chosen PCs (--pclog, README.md
       "The PC log"; NULL in every other run): called before an
       instruction whose PC has its bit in pc_hook_map runs, after the
       idle skip; never for an interrupt's entry, nor while the CPU waits
       or is stopped. It changes nothing. */
    void (*pc_hook)(struct a2vm *m, uint16_t pc);
    const uint8_t *pc_hook_map;     /* 8,192 bytes, a bit a PC */

    /* An observer of every CPU write, for test harnesses (NULL in a
       normal run): the address, the storage byte the write reaches (NULL
       for I/O and write-protected pages) and the value. It is called
       before the write and changes nothing. */
    void (*write_hook)(struct a2vm *m, uint16_t address, uint8_t *storage,
                       uint8_t value);
    void *hook_context;

    /* set by a device when the run must end: a request a2sim.py's
       models reject with an assertion, or a ProDOS volume they cannot
       build */
    char halt[256];

    /* --ay-log (README.md, "The AY log"): a line for each AY register
       write that reaches a chip, each chip reset, each interrupt taken
       and each RTI. NULL in every other run; it only observes. */
    FILE *ay_log;

    /* --via-ora-nh: a write to a VIA's register 15 (ORA without
       handshake) sets ORA, as the card's 6522 does (via6522.v:149).
       a2sim.py ignores the register, so it is off by default. */
    int via_ora_nh;

    /* --via-timers: each VIA's timer 1 as the card's 6522 runs it
       (via6522.v): its latches, ACR (one-shot or free-run), IFR bit 6,
       IER and its IRQ, delivered like the mouse card's. a2sim.py models
       timer 1 as a free-running counter only, so it is off by default. */
    int via_timers;

    /* --phasor-mb-only: the card locked to Mockingboard mode, as the
       card's audio_control bit 26 does (mockingboard.sv:38-41): the
       $C0C0-$C0CF mode switch is ignored, so the card keeps one AY behind
       each VIA. Off by default. */
    int phasor_mb_only;

    /* --irq-bounds (README.md, "Interrupt bounds"): the address ranges an
       interrupt handler may access, from its first instruction to its
       RTI; any other access halts the run. irq_guard is set while such a
       handler runs. irq_bound_count is 0 in every other run. */
    uint16_t irq_bounds[A2VM_MAX_IRQ_BOUNDS][2];
    unsigned irq_bound_count;
    int irq_guard;

    /* The PC of the instruction running (set by a2vm_step), for the
       write log. */
    uint16_t instruction_pc;

    /* --write-log (README.md, "The write log"): a line for each CPU
       write that reaches one of the ranges, made by the write_hook that
       a2vm_start_write_log sets. NULL in every other run; it only
       observes. */
    FILE *write_log;
    a2vm_range write_ranges[A2VM_MAX_RANGES];
    unsigned write_range_count;
    uint64_t write_logged;
    uint64_t write_log_limit;   /* lines; 0 for none. The write that would
                                   pass it halts the run */

    /* The zero-page bank pair (README.md, "The zero-page bank pair";
       the firmware design's pair, which F1.2.1 does not have).
       zpb.armed is 0 in every run without --zpbank or a pair profile
       (f121zp, fastzp): the machine is then F1.2.1's exactly. */
    a2vm_zpbank zpb;

    /* --vidhd (README.md, "The VidHD"); vidhd.slot is 0 in every other
       run, and the machine is then what it was. */
    a2vm_vidhd vidhd;

    /* --blockdev (README.md, "The block device"); blockdev.slot is 0 in
       every other run, and the machine is then what it was. */
    a2vm_blockdev blockdev;
} a2vm;

typedef struct {
    const char *rom_path;           /* NULL: no ROM (zeros) */
    const uint8_t *rom;             /* or the 16 KB directly */
    a2vm_core core;
    int turbo;                      /* a2sim's speed "turbo" */
    unsigned speed;                 /* else its numeric speed (MHz) */
    int64_t io_cycles;              /* -1: a2sim's default for the speed */
    unsigned ramworks_banks;        /* 1-128 */
    int mouse, phasor_slot, mouse_slot;
    int mouse_plain;                /* the plain ROM instead (mouse 0) */
    int mouse_apple;                /* an AppleMouse II instead (mouse 0) */
    const char *mouse_rom;          /* an AppleMouse II running the ROM
                                       of this path (2 KB) instead (mouse
                                       0, mouse_apple 0); NULL: none */
    int mouse_no_vbl;               /* that card's controller sees no VBL
                                       (GSSquared's at 33.3 MHz) */
    int amem;                       /* attach the memory API */
    int vidhd_slot;                 /* a VidHD in this slot (1-7); 0 none */
    int blockdev_slot;              /* a ProDOS block device in this slot
                                       (1-7); 0 none */
    const char *blockdev_path;      /* its image (512-byte blocks) */
    int blockdev_ro;                /* write-protected */
} a2vm_config;

void a2vm_default_config(a2vm_config *config);

/* Allocate and power on: a2sim.Machine.__init__ (registers of py65's
   reset, the booted zero page). Returns NULL out of memory, with the
   reason in `error`. */
a2vm *a2vm_new(const a2vm_config *config, char *error, size_t error_size);
void a2vm_free(a2vm *m);

/* Attach the MLI trap (FakeProDOS.attach): writes JMP $BF00 at $BF00 and
   the launched program's path at $0280. The machine takes ownership. */
void a2vm_attach_prodos(a2vm *m, a2vm_prodos *prodos);

/* --blockdev with the MLI trap: ProDOS's global page as after a boot
   from the block device: DEVNUM ($BF30) its slot's drive 1, its DEVADR
   entry ($BF10 + 2n) the driver's $Cn0A. */
void a2vm_blockdev_global_page(a2vm *m);

/* The memory API options of FakeSmartPortMemory. */
void a2vm_amem_options(a2vm *m, int supported, int available,
                       int private_port);

/* Deliver all VBL/VIA events due at the current machine clock and refresh
   the exact core's built-in-device IRQ source (mask 1). Does not advance
   time, retire an instruction or take an interrupt. Safe to call again
   before a2vm_step, so external entry traps see pending built-in IRQs. */
void a2vm_service_events(a2vm *m);

/* One step of a2sim.Machine.step: service due events, interrupt delivery
   and the idle skip, then one instruction. */
void a2vm_step(a2vm *m);
/* --via-timers: the timer flags due by now (a2vm_step does it) */
void a2vm_via_timers_update(a2vm *m);

/* The active device timeline, or raw core/cost ticks without a mapper. */
static inline uint64_t a2vm_now(const a2vm *m)
{ return m->clock_read ? m->clock_read(m) : *m->clock; }

uint16_t a2vm_pc(const a2vm *m);
void a2vm_set_register(a2vm *m, char name, unsigned value);  /* p a x y s */
uint8_t a2vm_register(const a2vm *m, char name);

/* The CPU bus, with every side effect. */
uint8_t a2vm_read(a2vm *m, uint16_t address);
void a2vm_write(a2vm *m, uint16_t address, uint8_t value);

/* Storage by kind, without side effects: 0 main, 1 aux `bank`, 2 the main
   LC (address $C000-$FFFF), 3 the main LC bank 1 ($D000-$DFFF). NULL
   when outside. */
uint8_t *a2vm_storage(a2vm *m, int kind, unsigned bank, uint16_t address);

/* After a change of the switches from outside the CPU. */
void a2vm_remap(a2vm *m);
void a2vm_select_bank(a2vm *m, unsigned value);

int a2vm_add_idle(a2vm *m, const a2vm_idle *idle);

/* Attach the cost model (the machine owns it from then on). With `timed`
   the model's clock becomes the machine's: a video frame of `lines`
   lines lasts the model's frame, and $C000-$CFFF accesses take no extra
   cycles. Call before the run starts. */
void a2vm_attach_cost(a2vm *m, a2vm_cost *cost, int timed);

/* Input, as a2sim.Machine's methods of the same names. */
void a2vm_press(a2vm *m, uint8_t key, uint64_t at_cycle);
void a2vm_hold(a2vm *m, uint8_t key);
void a2vm_release(a2vm *m);
void a2vm_mouse_move(a2vm *m, int64_t x, int64_t y);
void a2vm_mouse_delta(a2vm *m, int64_t dx, int64_t dy);
void a2vm_mouse_buttons(a2vm *m, int left, int right);

/* Validated input setters: 1 success, 0 invalid argument/slot conflict.
   Selecting slot 2 clears the previous card's pending state; reselecting
   the current card preserves it. Mouse restores the configured mouse
   variant, or selects the native Appletini mouse if none was configured.
   Pads: index 0..3, buttons 0..$FFF connects; -1 disconnects. SNES MAX
   uses indices 0/1 and captures presence/buttons together on latch.
   Paddles: index 0..3, value 0..255, sampled on the next $C070-$C07F
   access; initial axes are centered (128). The lowest connected pad's
   B/A/Y also supplies PB0/PB1/PB2, ORed with m->buttons (Apple keys). */
int a2vm_set_slot2(a2vm *m, int mode);
int a2vm_set_pad(a2vm *m, unsigned index, int buttons);
int a2vm_set_paddle(a2vm *m, unsigned index, unsigned value);

int a2vm_in_vbl(const a2vm *m);
uint64_t a2vm_bus_clock(const a2vm *m);

/* The memory API request execution (exposed for the tests of main.c's
   bus scripts). */
size_t a2vm_amem_execute(a2vm *m, uint8_t family, const uint8_t *request,
                         size_t length, uint8_t *reply);

/* The zero-page bank pair: arm it (the firmware's kill switch on), or
   disarm it, which turns it off. Arming needs the exact core and 128
   RamWorks banks; returns 0 with the reason in `error` otherwise. */
int a2vm_zpbank_arm(a2vm *m, int on, char *error, size_t error_size);
/* Start the write log: `log` gets a line for each CPU write into
   m->write_ranges. It is the machine's write_hook, so a harness cannot
   use both. */
void a2vm_start_write_log(a2vm *m, FILE *log);
/* RES#: the pair turns off. */
void a2vm_zpbank_reset(a2vm *m);
/* A data access of the CPU at an effective address (kind DATA_EA of
   cpu65c02.h): what the core's ST_MEM_READ and ST_MEM_WRITE do, the
   pair's redirection included. For bus scripts. */
uint8_t a2vm_read_ea(a2vm *m, uint16_t address);
void a2vm_write_ea(a2vm *m, uint16_t address, uint8_t value);
/* The CPU RESET sequence of the exact core, with RES#'s effect on the
   pair. The //e's own reset of the switches is not modelled (a2sim.py
   has none). */
void a2vm_cpu_reset(a2vm *m);

/* --vidhd-check: compare the VidHD's copy with aux bank 0's $2000-$9FFF
   before each instruction at these PCs (at most A2VM_VIDHD_CHECKS); 0
   when the machine has no VidHD or the list is too long. */
int a2vm_vidhd_checks(a2vm *m, const uint16_t *pcs, unsigned count);
/* The VidHD's check now, as at a check PC (pc the one noted): 1 when its
   copy equals aux 0's $2000-$9FFF. */
int a2vm_vidhd_check(a2vm *m, uint16_t pc);

/* Where a storage byte is: its kind (A2VM_RANGE_MAIN ... LC1), bank
   and offset in that storage. 0 when `p` is not storage (the ROM). */
int a2vm_locate(const a2vm *m, const uint8_t *p, unsigned *kind,
                unsigned *bank, unsigned *offset);
/* Does the range list hold a write of the CPU's `address` reaching
   storage `p` (NULL: none)? */
int a2vm_in_ranges(const a2vm *m, const a2vm_range *ranges, unsigned count,
                   uint16_t address, const uint8_t *p);
/* Parse RANGES (README.md, "Ranges"); 0 with the reason in `error`. */
int a2vm_parse_ranges(const char *text, a2vm_range *ranges,
                      unsigned *count, int allow_cpu, char *error,
                      size_t error_size);

#endif
