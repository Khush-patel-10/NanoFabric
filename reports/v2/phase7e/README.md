# Phase 7E full-throughput links

Run `python3 scripts/v2/phase7e.py` for the TT pin regression, `--baseline` for LINK_DEPTH=1 and `--synth` for the depth-two map. Verify the submission with `python3 scripts/v2/stage.py --check`. Phase 7D fallback is tag `v2-phase7d-physical-baseline`, commit 3939b1c.

| Verilator result | Depth 1 | Depth 2 |
|---|---:|---:|
| Local latency in clocks | 1 | 1 |
| Remote latency in clocks | 2 | 2 |
| Local flits per clock, both lanes | 2 | 2 |
| Remote flits per clock, either direction alone | 0.5 | 1 |
| Remote flits per clock, both lanes | 1 | 2 |
| Seed 11 data clocks, external limit 1 | 920 | 860 |
| Seed 29 data clocks, external limit 2 | 538 | 508 |

Each benchmark used 32 four-flit packets per active source, two external slots and next-edge returns. The checker verified every delivery cycle and symbol. In each sustained depth-two direction the model predicted 127 concurrent replacements and returns. The first arrival follows acceptance by two clocks. A receiver pop restores the registered sender credit at the edge. The second credit permits sending during that pop without combinational feedback.

Both depths passed directed stalls, recovery, management, watchdog, reset and quiescence checks. Each seed delivered 168 packets and 420 flits with zero mismatches. Pin checks sample B1/B2 across pauses and compare against independent token pools. See [GPIO semantics](../../../docs/v2/link.md).

| TT wrapper | FF | Mapped cells | Liberty µm² | ABC ns |
|---|---:|---:|---:|---:|
| [Phase 7D](../phase7d/network_tt_um_nanofabric_v2.txt) | 140 | 1138 | 16064.66 | 4.824 |
| [Phase 7E](full_link_tt_um_nanofabric_v2.txt) | 150 | 1196 | 17088.06 | 4.876 |

The two-entry FIFO uses a head and tail instead of ring pointers, saving 322.89 µm² over the initial depth-two map. The longest ABC path starts at uio_in[1]. Carrying forward run 52668360860's absolute physical overhead predicts 82.88% utilization. Scaling by its physical to synthesized area ratio predicts 84.40%. Hosted routing, GPIO and link timing, electrical checks and GLS remain pending.
