# Phases 6 and 7 closure

Both tops passed lint and RTL regression. Each executed the same 68,037 cycles, accepting 23,729 flits, transmitting 23,703 and flushing 26 queued flits by reset. Each reconstructed 5,251 complete packets and hit all 68 functional goals. Both had 13/13 line and 18/18 branch points. Router toggles were 159/159. Wrapper toggles were 194/202. The eight misses are the constant-zero low nibbles of uio_out and uio_oe. The upper output-enable nibble is also static by design. Pin directions were checked on every cycle.

| Scope | FF | Generic total | Mapped total | Liberty µm² | LEF µm² |
|---|---:|---:|---:|---:|---:|
| Standalone subtotal | 42 | 218 | 256 | 4223.4696 | 4223.9232 |
| Flattened router | 42 | 227 | 247 | 4176.6354 | 4176.7488 |
| Flattened wrapper including router | 42 | 229 | 249 | 4196.5938 | 4196.7072 |

The [IHP template](https://github.com/TinyTapeout/ttihp-verilog-template/blob/main/info.yaml) describes approximately 167 × 108 µm per tile. The wrapped LEF sum is about 23.3% of that gross rectangle. This supports preliminary feasibility only. Confirm the shuttle-specific usable region, placement, routing and timing separately.

Both runs passed structural checks with zero combinational loops. Yosys lowered four internal wire arrays and skipped the same four unsupported scan-cell expressions as in standalone mapping. All 42 flip-flops mapped. Three sg13g2_a22oi_1 instances explain the 0.1134 µm² LEF versus Liberty difference. Source checksums are in prior_rtl.sha256.
