# Phase 5 closure

**PASS** for the standalone 2×2 crossbar at widths 1, 4 and 8. Cocotb 1.9.2 and Verilator 5.020 checked both outputs on 1,205,936 vectors with zero mismatches. Each width ran ten seeds (0–9, 5,000 vectors each), 256 ordered selector transitions and directed data changes in addition to the exhaustive sweep.

| Width | Exhaustive | Legal | Duplicate | Multi-hot | Toggle |
|---|---:|---:|---:|---:|---:|
| 1 | 64 | 28 | 8 | 28 | 8/8 |
| 4 | 4,096 | 1,792 | 512 | 1,792 | 20/20 |
| 8 | 1,048,576 | 458,752 | 131,072 | 458,752 | 36/36 |
| Total | 1,052,736 | 460,572 | 131,592 | 460,572 | 64/64 |

[Functional counts](coverage.json) cover 1,150 legal bins, 554 duplicate-source bins, 45 multi-hot bins and 768 ordered transition bins. Legal bins count selector pairs, route × activity, source × destination and source × destination × value. Duplicate bins count the two encodings and each replicated input value. Multi-hot bins count encodings and multi-hot location × input relationship. With one-bit words the two inputs must be equal or complementary, so three other-pattern bins are unreachable. All planned reachable bins passed. Verilator emitted only toggle points for this continuous-assignment module. Line and branch coverage are N/A. No emitted point was excluded.

The [structural checks](synthesis.txt) verified all 26 output-bit cones with zero sequential cells, memories or combinational loops. Each bit depends only on its own selector and the two corresponding data bits. The crossbar provides no validity, acceptance or FIFO control. Multi-hot OR and duplicate replication are defined diagnostic behaviors. Both are illegal in the unicast router.

## IHP results

[Mapping sweep](ihp_matrix.csv) used Yosys 0.33, ABC and the pinned typical 1.20 V 25 °C SG13G2 Liberty library. The default instance has 16 combinational standard cells, eight sg13g2_a22oi_1 and eight sg13g2_inv_1. The former has Liberty area 10.8486 µm² and LEF size 2.88 × 3.78 µm. This accounts for the 0.3024 µm² difference between 130.3344 µm² Liberty and 130.6368 µm² LEF. Four unused scan-cell variants produced the existing unsupported-expression warnings. No crossbar cell was left unmapped.

The [standalone subtotal](../ihp_summary.csv) includes one default crossbar plus two instances of each earlier block. It totals 42 flip-flops, 214 mapped combinational cells, 256 mapped cells overall, 4,223.4696 µm² Liberty and 4,223.9232 µm² LEF. It excludes integration, physical overhead and routing. No timing or tile-fit conclusion follows.

## Regression preservation

The FIFO passed all 12 configurations over 1,805,571 cycles. The packet controller passed 21,545 cycles, the arbiter 205,444 and the credit controller 753,851 across five depths. All four [prior RTL SHA-256 values](prior_rtl.sha256) matched after regression. Recheck with `sha256sum -c reports/nf_crossbar/prior_rtl.sha256` at the repository root.
