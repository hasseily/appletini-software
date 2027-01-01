"""Exercise the fast player's startup test with and without write slowdown.

Use the native cost inputs directly to include 0 and 65536 even when
the runner has no command-line control for the slowdown window.
This checks model behavior independent of which menu presets are available.
"""
import ctypes as C
from pathlib import Path
import sys
import tempfile

from check import BUILD, cli, SAMPLE_TICKS

sys.path.insert(0, str(cli.CORE))
import costs


def run(lib, program, labels, profile, window, path):
    params = costs.parameters(profile)
    params['slowdown_cycles'] = window
    path.write_text(''.join(f'{key} {v}\n' for key, v in params.items()))
    error = C.create_string_buffer(1024)
    h = lib.ap_new(None, bytes(path), cli.CPU_HZ, *cli.VIDEO['ntsc'], 1, error, len(error))
    if not h:
        raise RuntimeError(error.value)
    try:
        assert lib.ap_write(h, 0, 0, 0x2000, program, len(program))
        assert lib.ap_set_reg(h, b'pc', 0x2000)
        stops = (C.c_uint16*2)(labels['ready'], labels['stopped'])
        assert lib.ap_run(h, 0, 70000000, stops, 2) == 2
        play = lib.ap_get(h, b'pc') == labels['ready']
        if play:
            assert lib.ap_run(h, 0, lib.ap_get(h, b'frame_ticks')*10, None, 0) == 1
            irqs = lib.ap_get(h, b'irqs')
            divisor = 2 if 'appletini-native' not in profile and window else 1
            assert abs(irqs - 10*65*262/(SAMPLE_TICKS*divisor)) <= 1, irqs
            state = C.create_string_buffer(3)
            assert lib.ap_read(h, 0, 0, labels['late'], state, 3)
            assert state.raw == bytes([0, 16, 0])  # late, clock_tick lo/hi
        else:
            assert not lib.ap_get(h, b'irqs')
        return play
    finally:
        lib.ap_free(h)


def main():
    lib = cli.library_api(cli.build_library())
    labels = {n[1:]: int(a, 16) for _, a, n in map(str.split, (BUILD / '33MHz.lbl').read_text().splitlines())}
    program = (BUILD / '33MHz.system').read_bytes()
    windows = sorted({0, 65535, *(1 << n for n in range(4, 17))})
    with tempfile.TemporaryDirectory() as tmp:
        for revised in (True, False):
            if revised and 'appletini-native' not in costs.variants():
                print('Native TURBO profile unavailable, testing the F1.2.2 model only')
                continue
            profile = 'f122+nod2+phasor+ntsc' + ('+appletini-native' if revised else '')
            for window in windows:
                accepted = run(lib, program, labels, profile, window, Path(tmp) / 'timing.txt')
                print(profile, window, 'playing' if accepted else 'guarded')
                assert accepted == (revised or window <= 32)


if __name__ == '__main__':
    main()
