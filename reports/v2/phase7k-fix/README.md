# Phase 7K watchdog reset correction

Run 52754829707 matches 113b8f815a36eb68e5a4ed93411dd0a3a6091aab (tree 8470599dd75b924443c8bb048b2bb17b86befb62). All 13 submitted SV files match, including the seven active sources. Network, dual VC, depth-one internal links, reuse, selectable watchdogs, extended PMU and credit check enabled. First-fault capture absent. Clock 20 ns, CTS distance 60.

The Icarus trace shows UI 85 and UO 00000x00 at 3320 ns through the failed 3330 ns sample. Bit 2 is the B external VC0 timer in reset group 0. Its LSB FF _2703_ never takes a known value. At both initial reset clocks, _0531_=1, _1132_=0, _0908_=1. With Q=net479 the mapped _2526_ produces ~Q, _2527_ produces ~(Q & ~Q), and _2528_ produces Q & ~Q at D via hold480. This is zero for either binary state but X in four-state simulation. Reloading 2 at 3130 ns leaves 01x. At 3190 ns the borrow through XOR _2529_ propagates X to bit 1. The paused mask reads through _1810_, _1811_, _1819_, _1821_ through _1825_. The unrelated unknown FIFO data input is blocked by net20=0. Neither timeout sampling nor checker feedback caused the failure.

7J and 7K watchdog RTL was identical. 7J hosted and the original local 7K map initialize cleanly. The revised timer gives synchronous reset and rearm explicit priority over the data step. No change to sticky zero, threshold, timeout events or pause. No test changes or X resolution.

## Reproduction

From the repository root with downloaded artifacts, use the 7J reference waveform. The first 167 input samples were checked against the failed 7K VCD. The 7J run continues through the next two timeout reads.

```bash
ref=build/v2/hosted/52749453091/gatelevel_test_results/tb.vcd
old=build/v2/hosted/52754829707/tt_submission/tt_submission/tt_um_nanofabric_v2.v
python3 scripts/v2/replay_7k.py "$ref" "$old"  # expected failure at 3330 ns
python3 scripts/v2/replay_7k.py "$ref" src
RANDOM_SEED=1798636128 python3 scripts/v2/phase7k.py
```

Yosys 0.33 four-state simulation using SG13G2 typical Liberty functions reproduced the single failed bit on the actual hosted netlist. Original RTL, hosted 7J netlist, corrected RTL and corrected local map passed all 200 samples (85 reads 00, 05, 0D). The replay script also accepts a mapped JSON or the next hosted Verilog netlist. Icarus was unavailable locally. The exact future mapping must pass hosted GLS.

Verilator/Cocotb passed 8472 sampled edges, seeds 11/29, 704 random packets, 1760 flits, watchdog groups, all PMU events and simultaneous reuse. Both fixed VCs and alternating traffic sustained two aggregate flits per clock with two external credits and next-edge returns. Minimum local/remote latency 1/2 clocks. All eight forced credit corruptions passed. No combinational SCCs.

Local SG13G2 synthesis changed 164 to 164 FF, 1427 to 1440 cells, 19694.56 to 19895.99 µm² (+201.44), ABC 5.292 to 5.351 ns. Routed timing and physical area remain pending.
