# Phase 7D experimental TT wrapper

Run `python3 scripts/v2/phase7d.py` for the GPIO regression, `--baseline` for the standalone test, and `--synth` for the network map. Check the TT overlay with `python3 scripts/v2/stage.py --check`. The hosted test uses the same pin-only network test. See [network commands](../../../docs/v2/link.md).

| SG13G2 typical wrapper | FF | Cells | µm² | ABC ps |
|---|---:|---:|---:|---:|
| [Phase 7C](../phase7c/P6_watchdog_tt_um_nanofabric_v2.txt) | 140 | 1204 | 16978.78 | 5687 |
| [One event](single_pmu_tt_um_nanofabric_v2.txt) | 128 | 1129 | 15757.50 | 5893 |
| [Network](network_tt_um_nanofabric_v2.txt) | 140 | 1138 | 16064.66 | 4824 |

The first two maps use commit 6750f8c. The second used map.measure with P6 and only `-set NUM_EVENT_CNTS 1` before integration. Fixed link directions and VC restrictions simplify A. Adding B and wiring costs a net 307.16 µm² after flattening. Scaling Phase 7C physical area by the synthesis ratio predicts 78.66% utilization. Keeping the same absolute physical overhead predicts 79.98%. Neither predicts routed slack or guarantees closure.

Verilator passed the 3640-edge standalone baseline and 2590-edge network test. The latter checks illegal headers, link conservation, pauses, configuration rejection, resets, contention, all policies, watchdogs and PMU. Random runs each delivered 168 packets and 420 flits with zero mismatches.

| Seed | External limit | Data clocks | B contention clocks | Simultaneous link sends |
|---|---:|---:|---:|---:|
| 11 | 1 | 920 | 22 | 10 |
| 29 | 2 | 538 | 9 | 10 |

With 128 header-only packets per endpoint and next-edge external returns at capacity two, first acceptance to delivery took one clock locally and two remotely. Aggregate steady rates were 2 and 1 flits/clock respectively. Hosted physical checks and GLS are pending.
