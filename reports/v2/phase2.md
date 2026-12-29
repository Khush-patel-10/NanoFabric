# NanoFabric V2 Phase 2 | RR router closure

**RTL PASS. P6 recommended for physical evaluation.** No fabrication configuration has been selected. [Architecture](../../docs/v2/architecture.md) · [GPIO, packet traces and host requirements](../../docs/v2/link.md) · [V1 evidence](../../docs/v2/baseline-and-area.md)

## Verification

Verilator 5.020 and Cocotb 1.9.2. All eight wrapper lint and simulation runs passed with zero scoreboard failures. Yosys 0.33 elaborated 50 legal VC/depth tuples and rejected six invalid examples. Only the eight profiles below were simulated and mapped. The P0/P2 pin tests also replayed the two hand-written link traces and compared all 4,096 combinational decoder patterns per mode, including malformed patterns. These extra tests are outside the traffic totals.

| Profile | VC/FIFO/credit | Directed cycles | Random cycles | Accepted / delivered / flushed | Packets | Goals hit/planned | Line | Branch | Raw toggle | Max eligible losses |
|---|---|---:|---:|---|---:|---|---|---|---|---:|
| [P0](P0.json) | 1/1/1 | 1235 | 1105 | 617/615/2 | 408 | 43/43 | 10/10 | 14/14 | 167/191 | 1 |
| [P1](P1.json) | 1/2/2 | 788 | 656 | 876/873/3 | 666 | 48/48 | 11/11 | 20/20 | 173/195 | 1 |
| [P2](P2.json) | 2/1/1 | 2174 | 22590 | 8673/8671/2 | 3728 | 74/74 | 10/10 | 14/14 | 223/233 | 2 |
| [P3](P3.json) | 2/2/2 | 1285 | 717 | 1227/1224/3 | 822 | 83/83 | 11/11 | 20/20 | 229/237 | 2 |
| [P4](P4.json) | 2/3/3 | 1039 | 510 | 1231/1228/3 | 826 | 91/91 | 11/11 | 20/20 | 234/242 | 2 |
| [P5](P5.json) | 2/4/4 | 897 | 469 | 1235/1232/3 | 830 | 99/99 | 11/11 | 20/20 | 238/246 | 3 |
| [P6](P6.json) | 2/1/2 | 1285 | 759 | 1227/1224/3 | 822 | 79/79 | 10/10 | 14/14 | 223/233 | 2 |
| [P7](P7.json) | 2/8/8 | 721 | 337 | 1251/1248/3 | 846 | 131/131 | 11/11 | 20/20 | 253/261 | 3 |

Across runs, 36,567 cycles, 16,337 accepted = 16,315 delivered + 22 intentionally flushed by coordinated reset, and 8,948 completed packets. P2 seeds 11, 29, 47, 83, 131, 197, 257 and 419 generated 100 packets per logical queue per seed. Other profiles used 11 and 29 with 20 per queue. Per-seed cycles include epoch reset and drain. Random traffic uses biased routing, VC selection, gaps and 1–12 cycle return latency with serialized deferred returns. Each bank models the selected capacity.

The Python oracle tags accepted fragments, uses explicit ownership, a rotating service list and V1 CreditModel tokens. The scoreboard checks the pin vector, reconstructed packets by source VC, independent balances, bounded eligible waiting and full drain. RTL-only probes also check the exact pop vector and post-edge nonzero capacity. Directed cases include same-target contention, owner starvation, stalls at tails, full push/pop, straight and crossed transfers, reserved cycles, returns at capacity, active reset, independent VC progress and fixed/striped streams.

Functional bins in [scoreboard.py](../../verification/unit/v2/scoreboard.py) cover every source × VC × destination × payload length, per-queue occupancy, per-bank free counts, winners and named scenarios. A legal simultaneous send and return requires capacity >1. An excess return with a full bank is tested separately. Multi-VC cases apply only to dual builds. Counts are per elaboration, 648/648 in aggregate, not 648 distinct global events. Raw RTL totals are 85/85 line, 142/142 branch and 1740/1838 toggle. The 98 misses comprise eight constant low GPIO bits per profile, two fixed depth-one pointer bits in P0/P2/P6 and fourteen tied-low VC tag aliases per single-VC build. Each JSON lists the actual points. No dynamic miss was excluded.

[Mutation evidence](mutations.csv) records edits and first failures. All eight P2 mutants compiled and were detected, zero survivors. Wrong allocation, premature release on starvation and duplicate input grants needed random traffic. Wrong credit bank, data corruption, incorrect length, misrouting and fixed priority failed directed checks. Source snapshots matched after temporary copies were discarded.

## SG13G2 results

[Synthesis CSV](synthesis.csv) includes both complete flattened core and TT wrapper, generic counts, mapped counts, LEF footprint and deltas. [Per-top logs](mapping/) retain cell histograms, ABC paths and warnings. V1 and V2 use synth -flatten -nordff, dfflibmap and unconstrained ABC with sg13g2_stdcell_typ_1p20V_25C.lib at c4b8b4e5e7a05f375cca3815d51b3a37721fbf5c. The V2 script appends stime -p for reporting. All structural checks passed, with no combinational loops or latches. Array lowering and the four existing unused scan-cell warnings remain. Independent mapping can optimize the wrapper below the core.

| Profile | Input / receiver slots | Core µm² | Wrapper FF + logic = cells | Liberty µm² | LEF µm² | Δ V1 | Δ P2 | ABC ns | Fixed / striped rate | Fixed / striped stalls |
|---|---|---:|---|---:|---:|---:|---:|---:|---|---|
| V1 | 4 / 4 | 4176.64 | 42 + 207 = 249 | 4196.59 | 4196.71 | 0 | +87.62 | — | — | — |
| P0 | 2 / 2 | 1743.64 | 17 + 101 = 118 | 1821.58 | 1821.66 | −2375.01 | −2287.39 | 1.481 | 1 / 1 | 64 / 64 |
| P1 | 4 / 4 | 3187.71 | 31 + 166 = 197 | 3271.10 | 3271.36 | −925.50 | −837.87 | 1.831 | 2 / 2 | 0 / 0 |
| P2 | 4 / 4 | 3889.54 | 37 + 231 = 268 | 4108.97 | 4109.62 | −87.62 | 0 | 2.586 | 1 / 2 | 64 / 0 |
| P3 | 8 / 8 | 6747.60 | 65 + 356 = 421 | 6941.67 | 6941.89 | +2745.07 | +2832.69 | 2.995 | 2 / 2 | 0 / 0 |
| P4 | 12 / 12 | 8251.55 | 85 + 412 = 497 | 8323.98 | 8324.47 | +4127.38 | +4215.00 | 3.082 | 2 / 2 | 0 / 0 |
| P5 | 16 / 16 | 10367.29 | 105 + 460 = 565 | 10325.37 | 10325.75 | +6128.78 | +6216.40 | 3.111 | 2 / 2 | 0 / 0 |
| P6 | 4 / 8 | 4512.07 | 41 + 266 = 307 | 4675.26 | 4675.71 | +478.66 | +566.28 | 2.655 | 2 / 2 | 0 / 0 |
| P7 | 32 / 32 | 15970.01 | 169 + 666 = 835 | 15952.02 | 15952.20 | +11755.42 | +11843.04 | 3.252 | 2 / 2 | 0 / 0 |

Rates are aggregate flits/clock over 128 saturated edges after priming. Two inputs send headers to distinct outputs with one-clock credit returns. Stalls count measured edges with both lanes credit-blocked in this symmetric workload. Fixed uses only VC0. Striped alternates accepted flits across available VCs. Single-VC builds therefore use VC0 in both trials. JSON credit_stall counts blocked heads across all scenarios, a different metric.

P0 and P1 could not bypass a blocked VC0 head in the controlled HOL experiment. Every dual profile delivered the alternate VC to the other destination while VC0 was held at zero credit. P2 is smallest for striped traffic. P6 sustains two sends even with one active VC per input for 13.8% more area than P2. It assumes eight actual receiver slots. P3 adds 2,266.41 µm² over P6 for burst absorption without improving this peak rate. P4 exercises explicit wrap. P5 and P7 accommodate longer stalls at much greater cost. Benchmark mixed workloads and longer feedback before choosing silicon.

## Timing and area risk

ABC reports cell-delay estimates between combinational cut points at typical conditions, no wires, no signoff clock, no extracted setup/hold slack. The [P6 path](mapping/P6_tt_um_nanofabric_v2.txt) starts at queue 2 remaining[1] and ends at the generated MuxGate 2600. For deeper queues the worst reported paths start at FIFO read pointers. Review ownership → first grant → conflict filtering → second grant → data and full-replacement paths after routing. No frequency guarantee follows from these numbers.

The only V1 GDS archive found locally was a render. The reported 33% utilization, actual die/core dimensions, routed utilization, physical overhead, slack, congestion, DRC and LVS remain unverified. P6 Liberty area is about 14.9% of the provisional 31,318 µm² gross tile, a scale comparison only. A 20 ns constraint and 60% placement density target are configuration inputs. Obtain the hosted GDS_logs and inspect the [physical checklist](../../docs/v2/baseline-and-area.md) before estimating usable spare area.

Planning ranges only, based on V1 SG13G2 cell costs and the Phase 1 model. Add roughly 0.8–1.8k µm² for two-bit weights and QoS, 1.4–2.5k for age/congestion, 0.6–1.5k for CSR, 4.0–5.6k for 48 enabled count bits at 84–116 µm² each, 0.5–1.4k for event selection/readback and 0.35–0.8k for errors. Combined with P6 that gives roughly 12.3–18.3k µm² before physical overhead. The upper range exceeds the initial 14k goal. Sweep counter width, bank capacity and actual routed candidates, preserving feature options. No later hardware was implemented.

## Reproduce from the repository root

```sh
python3 scripts/v2/check_params.py
python3 scripts/v2/run.py P2
python3 scripts/v2/run.py P0 P1 P3 P4 P5 P6 P7
python3 scripts/v2/mutate.py
python3 scripts/v2/map.py
python3 scripts/v2/stage.py P6
sha256sum -c reports/closure/original.sha256
```

Run only the relevant command for a targeted check. V2 sources and verification are under `rtl/v2/`, `verification/models/v2_model.py` and `verification/unit/v2/`. The V1 crossbar and Python token model are reused directly. Build products stay in ignored `build/v2/`. The staging script uses PyYAML, expands the shared declarations for the five explicit TT source files, preserves the project metadata and 20 ns configuration, and runs Verilator lint and Yosys elaboration. It does not change the active TT manifest.

## Git and hosted handoff

The existing tag resolves to bbd5300. The checkout at 5e26cdc also includes the later V1 test harness. In a writable shell at the same HEAD, create the development branch and review only the intended files. Leave the pre-existing .gitignore edit unstaged.

```sh
git switch -c v2-dev 5e26cdc518a974892985376df1cc9aea08c24543
git add -- docs/v2 reports/v2 rtl/v2 scripts/v2 verification/models/v2_model.py verification/unit/v2
git diff --cached --check
git diff --cached --stat
git commit -m "NanoFabric V2 Phase 2 round-robin VC router and verification"
```

For a future dedicated milestone branch after approval, generate the overlay there. Keep master and the baseline tag unchanged.

```sh
git switch -c v2-p6-physical v2-dev
python3 scripts/v2/stage.py P6
cp build/v2/tt-P6/info.yaml info.yaml
cp build/v2/tt-P6/src/{nf_v2_fifo,nf_v2_rr,nf_v2_router,tt_um_nanofabric_v2}.sv src/
git diff -- info.yaml
```

The crossbar and config already match. The official ttihp27a workflow still has GDS, precheck, GL test and viewer enabled. Its push trigger would run **all** jobs. The V1 testbench instantiates the old top and speaks the wrong protocol. Provide the separately approved V2 pin-level GL harness before publishing the milestone. Do not treat this overlay as a completed submission. No push or hosted run was performed.
