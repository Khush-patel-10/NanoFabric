# Phase 3 closure

**PASS** for standalone arbitration with Verilator 5.020, Cocotb 1.9.2 and Yosys 0.33. Lint and structural checks passed. No latches were inferred.

The [regression](regression.txt) exercised 205,444 cycles, 102,840 transfers and 22,620 packet completions. All 21,080 checks of service after a competing completion passed. Under continuous contention, inputs with lengths 7 and 0 alternated for 1,000 packets without bubbles. Each completed 500 packets. Their different flit counts were expected.

[Coverage](coverage.json) reached 163/163 functional bins, 3/3 emitted line points, 2/2 branch points and 17/17 toggle points. No arbiter exclusions were applied. Credit loss was emulated via readiness. The result does not verify credit accounting or integrated routing.

The FIFO rerun passed 12 configurations over 1,805,571 cycles and 750/750 bins. Its six fixed depth-one pointer toggles remain unreachable. The packet controller rerun passed 21,545 cycles and 31/31 bins, with all emitted code points hit.

## Synthesis

Default standalone modules mapped through Yosys dfflibmap and ABC using sg13g2_stdcell_typ_1p20V_25C.lib at revision c4b8b4e5e7a05f375cca3815d51b3a37721fbf5c. [Generic counts](synthesis.txt) and [mapped cells](ihp.txt) include flip-flops.

| Module | FF | Generic logic | Mapped logic | Mapped total | Liberty µm² | LEF µm² |
|---|---:|---:|---:|---:|---:|---:|
| FIFO 4×2 | 12 | 22 | 36 | 48 | 1037.8368 | 1037.8368 |
| Packet controller | 4 | 19 | 25 | 29 | 422.7552 | 422.7552 |
| Arbiter | 3 | 24 | 23 | 26 | 357.3612 | 357.4368 |
| Two of each | 38 | 130 | 168 | 206 | 3635.9064 | 3636.0576 |

The sg13g2_a22oi_1 Liberty area is 10.8486, while the LEF size is 2.88 × 3.78 µm. Two instances per arbiter explain the 0.0756 µm² difference. Yosys skipped unsupported scan expressions in sg13g2_sdfrbp_1, sg13g2_sdfrbp_2, sg13g2_sdfrbpq_1 and sg13g2_sdfrbpq_2. All used cells mapped and the ordinary flip-flop count matched the generic count.

The subtotal sums two copies of each checked standalone design. It excludes future logic, integration optimizations, physical-only cells and placement whitespace. Tile fit and timing remain unverified.
