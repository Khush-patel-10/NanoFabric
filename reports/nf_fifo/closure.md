# Phase 1 FIFO verification closure

**PASS** for all 12 combinations of widths 1, 4, 8 and depths 1, 2, 4, 8 using Cocotb 1.9.2 and Verilator 5.020. The [regression matrix](regression/matrix.csv) records each elaboration separately.

Across 1,805,571 clock cycles, the scoreboard accounted for all 723,018 accepted flits. The consumer received 706,533 in order and explicit resets flushed 16,485. All queues drained without mismatches.

| Coverage | Hits | Total |
|---|---:|---:|
| Functional including crosses | 750 | 750 |
| Verilator line | 57 | 57 |
| Verilator branch | 102 | 102 |
| Verilator toggle | 461 | 467 |

Counts sum per-configuration results. Six unhit toggles are the fixed read and write addresses in the three single-entry builds. The default 4×2 instance hit all 42 functional bins and all 28 toggle points. Separate expression coverage was unavailable.

[Lint](lint/matrix.txt) and [Yosys 0.33 synthesis](synthesis/matrix.txt) passed all configurations with no inferred latches. The default instance synthesized to 34 generic cells including 12 flip-flops with -nordff. Technology mapping and physical tile fit remain unverified.
