# Phase 7G • Same-cycle internal credit reuse

Phase 7F-B fallback tag `v2-phase7f-physical-baseline` at 7902bc0. See [protocol](../../../docs/v2/link.md). The one-entry links reuse only slots freed by ordinary grants. Both physical ports must be available. External returns retain their original timing.

| P6 wrapper | FF | Mapped cells | Liberty µm² | ABC ns |
|---|---:|---:|---:|---:|
| [7F-B](../phase7f/dual_B_tt_um_nanofabric_v2.txt) | 161 | 1342 | 18987.36 | 5.702 |
| [7G](reuse_tt_um_nanofabric_v2.txt) | 161 | 1335 | 19117.77 | 5.578 |

Yosys reported zero SCCs. A topological sort of the mapped cell connections found no feedback among 1174 combinational cells. Both VC occupancy registers at B reach the A acceptance pin through up to 18 gates, those at A reach B acceptance through up to 23. Neither receiver reaches the opposite egress valid through combinational logic. ABC's longest path starts at uio_in[1]. Physical timing requires hosted STA, especially the return-to-accept path. Keeping 7F-B absolute or proportional physical overhead projects 91.15% or 91.33% utilization. These estimates are not bounds.

| Verilator pin regression | Disabled | Enabled |
|---|---:|---:|
| Seed 11 data clocks | 972 | 903 |
| Seed 29 data clocks | 669 | 594 |
| RR VC grants per direction in contention trace | 33/32 | 33/33 |
| Fixed VC0 or VC1 remote flits/clock per direction | 0.5 | 1 |
| Alternating VC remote flits/clock per direction | 1 | 1 |
| Local flits/clock per direction | 1 | 1 |
| First local / remote delivery clocks | 1 / 2 | 1 / 2 |

Each build passed 448 random packets and 1120 flits plus directed checks. Each benchmark checks 128 deliveries per active source, each direction alone and together. VC0 uses four-flit packets. VC1 and alternating traffic use header-only packets. Two external credits and one-clock returns. Reuse tests cover all four modes, including prior grants winning conflicts, ownership across pauses, simultaneous replacements and timeout suppression. Existing tests cover reset, VC isolation, capacity updates and PMU readback.

Run `python3 scripts/v2/phase7g.py`, `--baseline`, `--synth` or `--check-map`. Verify staged RTL with `python3 scripts/v2/stage.py --check`. Hosted GLS uses the same test_network with reuse enabled by default. Physical and GLS results pending.
