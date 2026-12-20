#!/bin/bash
set -euo pipefail
export ROOT=$PWD DEPTH=$1 PYTHONDONTWRITEBYTECODE=1
dir=build/credit/d$DEPTH
mkdir -p "$dir"
verilator --lint-only -Wall -GCREDIT_DEPTH="$DEPTH" rtl/nf_credit_ctrl.sv
yosys -Q -p "read_verilog -sv rtl/nf_credit_ctrl.sv; chparam -set CREDIT_DEPTH $DEPTH nf_credit_ctrl; synth -nordff -top nf_credit_ctrl; check -assert; select -assert-none t:*LATCH*; stat; write_json $dir/netlist.json" > "$dir/synth.log"
python3 scripts/credit_cone.py "$dir/netlist.json" > "$dir/cone.txt"
cd "$dir"
make -f "$ROOT/verification/unit/nf_credit_ctrl/Makefile" "${2:-sim}" >"${2:+compile_}run.log" 2>&1 || {
    tail -30 "${2:+compile_}run.log"
    exit 1
}
