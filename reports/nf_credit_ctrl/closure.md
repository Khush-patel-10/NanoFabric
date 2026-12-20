# Phase 4 closure

**PASS** for depths 1, 2, 3, 4 and 8. See the [regression matrix](regression.csv), [seed and bin counts](coverage.json), [generic synthesis and fan-in](synthesis.txt) and [IHP sweep](ihp_matrix.csv).

Across 753,851 cycles, 246,875 transmissions were accepted. 241,285 effective returns and 5,590 reset-flushed obligations account for all of them. These totals include defensive traffic, with 325 balanced sends at capacity and 325 ignored excess returns. The scoreboard checked unique token conservation and counter bounds every cycle. It found no mismatch. Each depth ran 150,000 randomized steps plus directed and drain cycles.

The sweep covered 82 legal and 10 defensive state-input combinations. Legal coverage was 360/360 bins, defensive coverage 25/25. Depth one has no partial state or legal simultaneous acceptance and return under positive latency. With one-cycle feedback and 256 continuous requests it accepted 128 flits. The other depths each accepted 256. Sustained returns restored one slot per edge. Return perturbation and synthesized fan-in tracing confirmed no combinational bypass.

Verilator 5.020 emitted 15 line, 10 branch and 42 toggle points across the five elaborations. All were hit, with no exclusions. Lint, Yosys structural checks and the zero-latch checks passed.

## SG13G2

Yosys 0.33 used synth -nordff, dfflibmap and ABC at typical 1.20 V, 25 °C using the pinned SG13G2 revision. Four scan-cell expressions were skipped by the mapper as in Phase 3. All selected cells mapped successfully. Liberty area and LEF footprint agree for every depth. [Depth two](ihp.txt) uses two flip-flops and 15 mapped combinational cells totaling 228.6144 µm². Two copies bring the [standalone subtotal](../ihp_summary.csv) to 42 flip-flops, 240 mapped cells, 4093.1352 µm² Liberty and 4093.2864 µm² LEF. The difference comes from the existing arbiter library discrepancy. No physical fit or timing conclusion follows from this subtotal.

## Previous modules

- FIFO passed 12 configurations over 1,805,571 cycles and 750/750 functional bins. Six constant depth-one pointer toggles remain unreachable.
- Packet controller passed 21,545 cycles and 31/31 functional bins.
- Arbiter passed 205,444 cycles and 163/163 functional bins.

The [original RTL hashes](prior_rtl.sha256) matched after regression. Recheck from the repository root with `sha256sum -c reports/nf_credit_ctrl/prior_rtl.sha256`.
