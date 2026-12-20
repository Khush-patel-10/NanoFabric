#!/bin/bash
set -euo pipefail
mkdir -p reports/nf_fifo/{lint,synthesis} build
for w in 1 4 8; do
    for d in 1 2 4 8; do
        if [ "$1" = lint ]; then
            verilator --lint-only -Wall -GDATA_WIDTH=$w -GDEPTH=$d rtl/nf_fifo.sv
            echo "w$w d$d PASS"
        else
            log=build/synth_w${w}d$d.log
            yosys -Q -p "read_verilog -sv rtl/nf_fifo.sv; chparam -set DATA_WIDTH $w -set DEPTH $d nf_fifo; synth -nordff -top nf_fifo; check -assert; select -assert-none t:*LATCH*; stat" > "$log"
            echo "w$w d$d PASS"
            sed -n '/Number of cells:/,$p' "$log" | awk '/Number of cells:/{a=$0;b=""} /\$_.*DFF/{b=b $0 "\n"} END{print a;printf "%s",b}'
        fi
    done
done
