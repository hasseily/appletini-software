// Run the speed dashboard on an Appletini CPU core (Verilator): the 65816,
// or the 65C02 when built with -DCPU_65C02.
//
// A 64K machine with the //e ROM, a frame signal at $C019 and the speed
// register at $C074. By default one clock is one CPU cycle. Set the
// environment variable SPEEDO_HANDOFF to a slot offset (0..151) to model
// periodic $C019 waits at 2.8 MHz. Save the 40-column page at the end.
//
// With the 65C02, a speed of 0 selects its TURBO mode: the harness offers
// the two bytes after each opcode, as the accelerator's cache does, and the
// frame lasts 17030 clocks.
//
//   model speedo.bin rom.bin out.txt cycles speed [key at_cycle]...
#ifdef CPU_65C02
#include "Vw65c02_core.h"
typedef Vw65c02_core Cpu;
#elif defined(CPU_A816)
#include "Va816_core.h"
typedef Va816_core Cpu;
#else
#include "VP65C816.h"
typedef VP65C816 Cpu;
#endif
#include "verilated.h"
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>

// Optional IIgs test fixture. Account for waits on the frame signal only.
// A guest cycle takes 47 fabric ticks. The 60 Hz frame has 17,030 PHI0
// periods in 16,689 us at 400/3 MHz. Keep both durations as integers.
struct Handoff {
    static constexpr uint64_t phi = 16689 * 400;
    static constexpr uint64_t step = 47 * 3 * 17030;
    uint64_t elapsed = 0;
    unsigned offset = 0;
    bool locked = false;

    uint8_t read_vbl() {
        // Round up to the next slot cycle. The last 25 of each 152
        // slots are unavailable while the motherboard uses the bus.
        uint64_t slot = (elapsed + phi - 1) / phi;
        unsigned pos = (slot + offset) % 152;
        if (pos >= 127) slot += 152 - pos;
        elapsed = (slot + 1) * phi;
        return slot % 17030 < 12480 ? 0x80 : 0x00;
    }
};

int main(int argc, char **argv) {
    if (argc < 6) {
        std::fprintf(stderr, "usage: speedo.bin rom.bin out.txt cycles speed [key at]...\n");
        return 2;
    }
    std::vector<uint8_t> ram(1 << 24, 0);
    auto load = [&](const char *path, uint32_t at) {
        FILE *f = std::fopen(path, "rb");
        if (!f) { std::perror(path); std::exit(2); }
        size_t n = std::fread(&ram[at], 1, ram.size() - at, f);
        std::fclose(f);
        return n;
    };
    load(argv[1], 0x2000);
    if (load(argv[2], 0xC000) != 0x4000) { std::fprintf(stderr, "bad ROM\n"); return 2; }
    const uint64_t limit = std::strtoull(argv[4], nullptr, 0);
    uint64_t full_speed = std::strtoull(argv[5], nullptr, 0);
    Handoff bus;
    const char *handoff = std::getenv("SPEEDO_HANDOFF");
    if (handoff && *handoff) {
        char *end;
        long offset = std::strtol(handoff, &end, 10);
        if (full_speed != 1 || *end || offset < 0 || offset >= 152) {
            std::fprintf(stderr, "SPEEDO_HANDOFF needs an offset of 0..151 and speed 1\n");
            return 2;
        }
        bus.offset = offset;
    } else {
        handoff = nullptr;
    }
    const bool turbo = full_speed == 0;
    if (turbo) full_speed = 1;
    uint64_t speed = full_speed;
    ram[0xBF98] = 0x83;                 // ProDOS MACHID: //e, 64K
    ram[0xFFFC] = 0x00; ram[0xFFFD] = 0x20;   // reset to the loader
    uint8_t key = 0;

    Cpu cpu;
#ifdef CPU_65C02
    cpu.enable = 1; cpu.ready = 1; cpu.turbo = turbo; cpu.irq_n = 1; cpu.nmi_n = 1; cpu.so_n = 1;
    cpu.ahead_valid = 0; cpu.ahead_data = 0; cpu.debug_load = 0;
    cpu.clk = 0; cpu.reset_n = 0; cpu.eval();
    for (int i = 0; i < 4; i++) { cpu.clk = 1; cpu.eval(); cpu.clk = 0; cpu.eval(); }
    cpu.reset_n = 1; cpu.eval();
#else
    cpu.CE = 1; cpu.RDY_IN = 1; cpu.NMI_N = 1; cpu.IRQ_N = 1; cpu.ABORT_N = 1;
    cpu.OPND_VALID_L0 = 0; cpu.OPND_VALID_OTHER = 0; cpu.OPND_L0 = 0; cpu.OPND_OTHER = 0;
    cpu.DIN_USE_L0 = 1;
    cpu.CLK = 0; cpu.RST_N = 0; cpu.eval();
    for (int i = 0; i < 4; i++) { cpu.CLK = 1; cpu.eval(); cpu.CLK = 0; cpu.eval(); }
    cpu.RST_N = 1; cpu.eval();
#endif

    uint64_t phase = 0;                 // position in the frame, in CPU cycles
    bool quit = false;
    int next_key = 6;
    for (uint64_t cycle = 0; cycle < limit && !quit; cycle++) {
        if (next_key + 1 < argc && cycle == std::strtoull(argv[next_key + 1], nullptr, 0)) {
            key = 0x80 | (uint8_t)argv[next_key][0];
            next_key += 2;
        }
#ifdef CPU_65C02
        const uint32_t a = cpu.addr;
        const bool valid = true, we = cpu.rwb, fetch = cpu.sync;
        // TURBO: offer the next two bytes of RAM or ROM code, never I/O
        const bool offer = turbo && fetch && (a < 0xBFFE || a >= 0xD000) && a < 0xFFFE;
        cpu.ahead_valid = offer ? 3 : 0;
        cpu.ahead_data = ram[a + 1] | (ram[a + 2] << 8);
#else
        const uint32_t a = cpu.A_OUT;
        const bool valid = cpu.VDA || cpu.VPA, we = cpu.WE, fetch = cpu.VPA && cpu.VDA;
#endif
        const bool io = valid && (a & 0xFFFF00) == 0x00C000;
        uint8_t in = ram[a];
        if (io && we) {
            switch (a & 0xFF) {
            case 0x00: in = key; break;
            case 0x10: in = key; key &= 0x7F; break;
            case 0x19:
                in = handoff ? bus.read_vbl() : (phase < 12480 * speed ? 0x80 : 0x00);
                break;
            default: in = 0; break;
            }
        }
#ifdef CPU_65C02
        cpu.data_in = in;
        cpu.eval();
        const uint8_t out = cpu.data_out;
#else
        cpu.D_IN = in; cpu.DIN_L0 = in; cpu.DIN_OTHER = in;
        cpu.eval();
        const uint8_t out = cpu.D_OUT;
#endif
        if (valid && !we) {
            if (io) {
                if ((a & 0xFF) == 0x10) key &= 0x7F;
                if ((a & 0xFF) == 0x74) {
                    bus.locked = out & 1;
                    speed = bus.locked ? 1 : full_speed;
                }
            } else if (a < 0xC000 || a > 0xFFFF) {
                ram[a] = out;
            }
        }
        if (valid && fetch && a == 0xBF00) quit = true;   // MLI call
#ifdef CPU_65C02
        cpu.clk = 1; cpu.eval(); cpu.clk = 0; cpu.eval();
#else
        cpu.CLK = 1; cpu.eval(); cpu.CLK = 0; cpu.eval();
#endif
        if (handoff) {
            if (!(io && we && a == 0xC019))
                bus.elapsed += bus.locked ? Handoff::phi : Handoff::step;
        } else if (++phase >= 17030 * speed) {
            phase = 0;
        }
    }
    FILE *out = std::fopen(argv[3], "wb");
    if (!out) { std::perror(argv[3]); return 2; }
    for (int row = 0; row < 24; row++) {
        const unsigned base = 0x400 + ((row & 7) << 7) + (row >> 3) * 0x28;
        for (int col = 0; col < 40; col++) {
            uint8_t c = ram[base + col] & 0x3F;
            std::fputc(c < 0x20 ? c + 0x40 : c, out);
        }
        std::fputc('\n', out);
    }
    std::fprintf(out, "quit %d\n", quit);
    std::fclose(out);
    return 0;
}
