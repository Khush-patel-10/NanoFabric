#!/bin/bash
set -euo pipefail
export ROOT=$PWD WIDTH=$1 PYTHONDONTWRITEBYTECODE=1
dir=build/crossbar/w$WIDTH
mkdir -p "$dir"
verilator --lint-only -Wall -GDATA_WIDTH="$WIDTH" rtl/nf_crossbar.sv
yosys -Q -p "read_verilog -sv rtl/nf_crossbar.sv; chparam -set DATA_WIDTH $WIDTH nf_crossbar; synth -nordff -top nf_crossbar; check -assert; scc -expect 0; select -assert-none t:*FF* t:*LATCH* t:*mem* m:*; tee -o $dir/stat.txt stat; write_json $dir/netlist.json" > "$dir/synth.log"
python3 scripts/crossbar_cone.py "$dir/netlist.json" "$WIDTH" > "$dir/cone.txt"
cd "$dir"
make -f "$ROOT/verification/unit/nf_crossbar/Makefile" sim >run.log 2>&1 || {
    tail -30 run.log
    exit 1
}
