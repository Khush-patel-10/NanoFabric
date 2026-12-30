# Phase 7J PPA checkpoint

Baseline eb547db75199913aa76139097686a345345369dd, physical run 52743728431. The P6 parameters, 20 ns clock, CTS distance 60, electrical limits and workflow are unchanged.

| Sequential changes | FF | Cells | Typical Liberty µm² | ABC ns |
|---|---:|---:|---:|---:|
| 7I | 163 | 1430 | 19812.57 | 6.243 |
| Pairwise secondary selection | 163 | 1410 | 19647.65 | 5.974 |
| Plus single-slot occupancy and simplified ready | 163 | 1405 | 19614.42 | 5.578 |
| Selected, including restart qualification and original ready | 163 | 1418 | 19451.39 | 5.347 |

After a primary grant at most one physical input remains. For two eligible VCs on that input, the first nonempty priority tier wins. The circular order prefers VC1 only when starting at its index. One compatible VC wins directly. A one-slot FIFO stays occupied on any offer, even if blocked. Writes still require acceptance. Paused policy commits reset age and quota state at the edge. No transfer can use the combinational restart bypass during a pause. The original ready expression keeps the take signal in use at depth one.

The critical ABC cut changed from uio_in[1] to rst_n, both ending at the PMU event counter. Mapped input loads on reset and its inverse changed from 58/62 to 60/57. Peak other non-clock fanout changed from 30 to 24. Preserve the receiver release to sender acceptance path in hosted timing review. Zero Yosys SCCs. No new constraints or explicit buffers.

Run `python3 scripts/v2/phase7j.py` for the side-by-side Verilator test and add `--synth` for the wrapper map. The build-only observer compared UO, UIO output and OE at every rising edge including reset, pause and idle. Across 8,468 edges, zero differences and zero scoreboard failures. Seeds 11/29 ran 1490/975 data cycles with 352 packets and 880 flits each. Directed cases covered all route/VC pairs, four modes, simultaneous replacement, configuration, readback, watchdog groups and 16 PMU events. With two external credits and next-edge returns, local and remote rates were 2 aggregate flits/clock for fixed VC0, fixed VC1 and alternating traffic. Minimum latencies were 1 and 2 clocks. This sampled two-state comparison covers the submission profile and exercised stimuli only.

At constant absolute or proportional physical overhead versus 7I, projected area is 27,023–27,163 µm² (93.37–93.86%). The 7I hottest 0.5% congestion estimate was 102.53%. Placement, repair buffering, routed timing, congestion and power remain unmeasured for 7J.
