# Phase 7H programmable watchdogs

[Register map](../../../docs/v2/link.md) · [SG13G2 typical map](watch_select_tt_um_nanofabric_v2.txt)

A group bit and four 2:1 muxes select eight monitored banks in two groups. Independent per-timer selectors would require twelve selector bits and four 8:1 muxes. Only the group design was synthesized. Changing groups rearms all timers, so rotating groups cannot accumulate stalls across visits.

| TT wrapper | FF | Cells | Liberty µm² | ABC ns |
|---|---:|---:|---:|---:|
| Phase 7G | 161 | 1335 | 19117.77 | 5.578 |
| Phase 7H | 162 | 1378 | 19460.91 | 5.627 |

Zero Yosys SCCs. The selector drives watchdog and PMU logic and readback, with no mapped path to router state or UIO handshakes. ABC starts at uio_in[1]. Applying the 7F-B absolute or proportional physical overhead projects 92.34% or 92.96% utilization. Added physical cost is estimated at 343–474 µm². Hosted layout, post-route timing and GLS remain pending.

Run `python3 scripts/v2/phase7h.py` for selectable groups, `--baseline` for fixed assignments or `--synth` for mapping. Both pin regressions passed. Per build, seeds 11 and 29 delivered 448 packets and 1120 flits in 903 and 594 data cycles respectively. Each source sustained one flit/clock with two external credits and next-edge returns. Local latency was one clock, remote two.

The shared hosted test_network test calls watch_cases. It checks all eight bit assignments, thresholds 1–7, pause, disabled VC1, saturation, reset, same-group writes, changes during countdown and after timeout, simultaneous B→A timeouts, PMU coalescing and rearm. A released VC losing to an ordinary grant and successful simultaneous replacements cause no false timeout. With selection compiled out, A2–A4 raise unsupported-command status.
