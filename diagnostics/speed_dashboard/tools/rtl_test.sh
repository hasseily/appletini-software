#!/bin/sh
# Build the Verilator model of an Appletini CPU core and run the dashboard
# on it. Run from this directory under Linux or WSL:
#   sh tools/rtl_test.sh 65816|65c02 [speed] [cycles] [key at_cycle]...
# Speed 0 with the 65C02 selects its TURBO mode.
# Optional test: SPEEDO_HANDOFF=0 sh tools/rtl_test.sh 65816
# Offsets 0..151 model a 2.8 MHz run with periodic $C019 waits. Use speed 1.
# APPLETINI_ONE points at the appletini-one checkout.
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)
ONE=${APPLETINI_ONE:-$HERE/../../../appletini-one}
CPU=${1:-65816}
SPEED=${2:-1}
# Allow a complete 65816 cycle pass, including the preceding speed rows.
if [ -n "$SPEEDO_HANDOFF" ]; then
    DEFAULT_CYCLES=75000000
else
    DEFAULT_CYCLES=30000000
fi
CYCLES=${3:-$DEFAULT_CYCLES}
[ $# -ge 3 ] && shift 3 || shift $#
OUT=$HERE/build/rtl_$CPU
mkdir -p "$OUT"
if [ "$CPU" = 65c02 ]; then
    TOP=w65c02_core
    # Verilator 5.020 rejects default values on input ports. The harness
    # always drives both inputs, so omit their defaults in this build.
    SRC="$OUT/w65c02_core.sv"
    prepare_65c02() {
        sed -E '/input .*ahead_(data|valid)/s/ *= *[^,]*,/,/' "$ONE/hdl/apple/w65c02_core.sv"
    }
    # A new timestamp makes Verilator rebuild the entire core.
    if ! prepare_65c02 | cmp -s - "$SRC"; then
        prepare_65c02 >"$SRC"
    fi
    FLAGS="-std=c++17 -O2 -DCPU_65C02"
elif [ -f "$ONE/hdl/apple/a816_core.sv" ]; then
    TOP=a816_core
    CORE=$ONE/hdl/apple
    SRC="$CORE/a816_pkg.sv $CORE/a816_add.sv $CORE/a816_core.sv"
    FLAGS="-std=c++17 -O2 -DCPU_A816"
else
    TOP=P65C816
    CORE=$ONE/third_party/p65c816
    SRC="-GSPLIT_READ=1 $CORE/P65C816_pkg.sv $CORE/AddSubBCD.sv $CORE/ALU.sv $CORE/AddrGen.sv $CORE/mcode.sv $CORE/P65C816.sv"
    FLAGS="-std=c++17 -O2"
fi
verilator --cc --exe --build -j 4 -Wno-fatal -O3 --top-module $TOP --Mdir "$OUT" \
    -CFLAGS "$FLAGS" $SRC "$HERE/tools/rtl_cpu.cpp" >"$OUT.log" 2>&1
"$OUT/V$TOP" "$HERE/build/speedo.bin" "$ONE/docs/Apple2e_Enhanced.rom" \
    "$OUT.txt" "$CYCLES" "$SPEED" "$@"
cat "$OUT.txt"
