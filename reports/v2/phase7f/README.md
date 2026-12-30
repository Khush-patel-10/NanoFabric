# Phase 7F dual-VC network

Run `python3 scripts/v2/phase7f.py A`, `B` or `7E` for Verilator GPIO regression. Append `--synth` to A or B for one flattened TT map. Configuration B is staged. Check with `python3 scripts/v2/stage.py --check`. See [GPIO and scheduling](../../../docs/v2/link.md).

| Profile | FF | Cells | Liberty µm² | ABC ns | Projected core use |
|---|---:|---:|---:|---:|---:|
| [7E](../phase7e/full_link_tt_um_nanofabric_v2.txt) | 150 | 1196 | 17088.06 | 4.876 | 82.88–84.40% |
| [A](dual_A_tt_um_nanofabric_v2.txt) | 181 | 1531 | 21500.26 | 5.827 | 98.12–106.19% |
| [B](dual_B_tt_um_nanofabric_v2.txt) | 161 | 1342 | 18987.36 | 5.702 | 89.44–93.78% |

Estimates use Phase 7D's absolute physical overhead or its physical/synthesized area ratio on the 28941.5 µm² core. Both ABC paths start at uio_in[1]. Only hosted placement, routing and corner timing can confirm fit. A remains selectable with LINK_DEPTH=2. B retains every feature at depth one.

| Profile | Seed 11 clocks | Seed 29 clocks | Packets / flits per seed | Fixed VC remote | Alternating VC remote |
|---|---:|---:|---:|---:|---:|
| 7E compatibility | 860 | 508 | 168 / 420 | 2 | unavailable |
| A | 973 | 588 | 224 / 560 | 2 | 2 |
| B | 972 | 669 | 224 / 560 | 1 | 2 |

All three passed. Clocks exclude management and reset. Rates are aggregate flits/clock over 128 deliveries per direction with two external slots and next-edge returns. Local rate 2, latency one clock. Remote latency two clocks. VC0 tests use maximum-length packets, VC1 and alternating benchmarks use header-only packets.

Directed cases check all routes, disabled VC admission, busy updates, tags, token isolation, independent progress past a starved VC, full queues, recovery, reset, pauses, reservations, PMU, diagnostics and watchdog behavior. Initial RR contention exposed a 43/22 split. Updating per-input VC turns on both primary and partner grants produced 33/32 sends in each direction for both profiles. Both receive VCs were simultaneously eligible for 66 of 66 sampled edges on A and one on B, where token availability naturally alternated. Fairness depends on eligibility and policy.
