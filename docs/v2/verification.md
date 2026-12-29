# NanoFabric V2 | Verification and implementation plan

Phase 2 results and commands are in the [closure report](../../reports/v2/phase2.md). The [link](link.md) and [architecture](architecture.md) define the implemented contract. The active hosted workflow still targets V1.

Phase 3 uses `python3 scripts/v2/phase3.py` for fixed P6 and configurable A4, and `python3 scripts/v2/phase3.py --synth` for A4. The policy oracle counts service independently and reuses the packet ledger. [A4](../../reports/v2/phase3/A4.json) passed 21,327 cycles including seeds 11, 29, 47 and 83. Check both primary and total service. With four saturated queues on disjoint input/output pairs, each input delivered 768 and 256 flits at 3:1. Strict QoS delivered 1,024 high and zero low under continuous contention. [Mapping](../../reports/v2/phase3/synthesis.csv) measured 5,620.37 µm² for A4 and 4,642.56 µm² for fixed RR. ABC estimates exclude routed timing. The earlier mutation CSV predates the secondary quota fix. Final mutation testing and coverage closure are deferred.

Phase 4 uses `python3 scripts/v2/phase4.py` for [P6](../../reports/v2/phase4/P6.json), `--buffered` for one deeper FIFO decision and `--synth` for [configurable mapping](../../reports/v2/phase4/P6_A4_age3_tt_um_nanofabric_v2.txt). The oracle timestamps heads and checks saturated ages after each edge. At threshold three, VC1 won three spare-credit decisions before VC0 promoted. P6 passed 1,656 cycles including seeds 11 and 29. ABC estimated 3.74 ns and mapped area was 7,476.46 µm². Full coverage and mutation testing remain deferred.

Phase 5 uses `python3 scripts/v2/phase5.py` and `python3 scripts/v2/phase5.py --synth`. [GPIO regression](../../reports/v2/phase5/P6.json) includes the Phase 4 directed cases, malformed writes, interrupted staging, active readback, reset and seeds 11 and 29. Credit delays use the original test clock with inserted management edges excluded. The host queues returns while paused. The [production map](../../reports/v2/phase5/P6_runtime_tt_um_nanofabric_v2.txt) adds 23 flops (13 active, eight history, two sequence) and 1,815.69 µm² over the Phase 4 evaluation build. Check mapped scheduler register fan-in as well as TT port names.

Phase 6 uses `python3 scripts/v2/phase6.py` for [P6](../../reports/v2/phase6/P6.json), `--wide` for [three-byte readback](../../reports/v2/phase6/wide.json) and `--synth` for the [actual wrapper](../../reports/v2/phase6/P6_pmu_tt_um_nanofabric_v2.txt). The oracle uses packet tags and token pools, accumulates unbounded counts and checks modulo values and sticky flags over GPIO. P6 passed 27 register checks across directed and randomized traffic (seeds 11 and 29). The 17/18-bit test held two header-only streams with one credit returned per port per cycle and read the frozen snapshot twice. The disabled build retained 81 FF. The optimized enabled build added 35 FF and 3,797.27 µm² relative to Phase 5. ABC delay excludes routing.

Phase 7A uses `python3 scripts/v2/phase7a.py` ([P6](../../reports/v2/phase7a/P6.json)), `--single` ([invalid VC](../../reports/v2/phase7a/single.json)) and `--synth` ([mapping](../../reports/v2/phase7a/P6_errors_tt_um_nanofabric_v2.txt)). Faults use GPIO except for a verification-only deposit of conflicting ownership into two packet contexts. The legal traffic and credit ledger checks use seeds 11 and 29. The submission smoke test checks zero sticky flags through all four modes, then injects an unsupported command and checks both PMU counters and clear.

Phase 7B uses `python3 scripts/v2/phase7b.py` ([P6](../../reports/v2/phase7b/P6.json)), `--off` ([all three options disabled](../../reports/v2/phase7b/disabled.json)) and `--synth` ([production map](../../reports/v2/phase7b/P6_resources_tt_um_nanofabric_v2.txt)). Seeds 11 and 29 run with live remapping. The model compares GPIO bytes against source queues, token pools and reservations on 32 snapshots. Directed cases isolate each busy condition and exercise both grant stages. The fixed build checks rejected commands and the original VC1-high policy.

Phase 7C uses `python3 scripts/v2/phase7c.py` ([P6](../../reports/v2/phase7c/P6.json)), `--off` ([both features removed](../../reports/v2/phase7c/disabled.json)) and `--synth` ([mapping](../../reports/v2/phase7c/P6_watchdog_tt_um_nanofabric_v2.txt)). An elapsed-time oracle checks independent saturating countdowns. Receiver token pools resize only when drained. Seeds 11 and 29 use capacities one and two, with thresholds three and seven. Directed tests exercise early recovery, simultaneous timeouts, sticky saturation, rearming, ordinary contention, owner gaps and unsafe updates.

The sections below record the original multi-phase plan.

## Reuse boundaries

| V1 component | V2 use |
|---|---|
| nf_fifo | Reuse its handshake, wrapping and replacement semantics. Expose true occupancy/full in a V2 variant for congestion and CSR. Ready alone cannot distinguish full plus pop. Verify width 3 explicitly. |
| nf_packet_ctrl | Keep transfer qualification. Replace hard-coded length slicing with a three-bit flit parser and expose active context across empty cycles. |
| nf_credit_ctrl | Preserve registered availability and no bypass. Expose count, filter invalid returns before simultaneous updates, and report underflow attempts. |
| nf_arbiter | Replace physical output locking with per-target ownership and coordinated flit matching. V1 packet fairness is an inappropriate oracle for interleaving. |
| nf_crossbar | Reuse at width 3 after per-input VC selection. Route tags from the same matches. Verify one-hot selections and input uniqueness before forwarding. |
| nanofabric_router and tt_um_nanofabric | Preserve V1 tops. Build a separate V2 composition and wrapper with identical TT directions and dedicated control pins. |
| Python and scripts | Reuse FifoModel, CreditModel token identity and timing, crossbar indexing, Cocotb drivers' edge sequencing, XML checks, coverage reporting structure and mutation isolation. The current packet model and scoreboard hard-code V1 widths, source ordering, packet service and idle data. Adapt in new files. |

## Independent checking

* Model ingress as four deques of tagged packet fragments assembled on accepted offers. Use source, VC, epoch, packet sequence and payload position. Model output reservations explicitly in a dictionary keyed by (destination, VC) independently of RTL's derived owners. Reconstruct egress separately for each key. Compare every committed flit and every complete packet against the corresponding ingress sequence. Use distinct marker payloads as well as identical flits. Ordering follows source VC even across destination changes.
* Predict the legal candidate list from pre-edge queues, reservations and four independent token pools. Use a rotating Python list and per-turn service allowance. Enumerate legal singles and pairs and choose the best primary followed by its best compatible partner. For each cycle compare GPIO responses before advancing the model. Update from expected events so a DUT error cannot train the predictor. Use a second monitor to count events from observed handshakes with its own queue, credit and error accounting.
* Model returns when actually encoded, separately from endpoint release time. Check no zero bypass, token conservation, full-plus-send error handling, and per-bank independence. Check accepted = delivered + buffered + reset-flushed for every input VC. At a normal drain require empty queues, complete packets, no reservations, all tokens returned and no outstanding retries.
* Drive after falling edges, sample settled pre-edge values, then commit on rising edges. Check unknowns on meaningful pins after coordinated reset. Ignore invalid data. Separate pin driver, transaction monitor, predictors, scoreboard and coverage so a later UVM agent can reuse the transaction contract. Keep core-only checks separate from TT pin tests.

## Planned coverage and negative tests

| Group | Directed scenarios and sampled crosses |
|---|---|
| Framing | Decode all 4,096 input words against a table. Separate normal, malformed, read and write domains. Exercise a nibble resembling a CSR during traffic, stalled offer retries with changing returns and VC switching after rejection. |
| Data | Source × VC × destination × length (32 completion bins). Depth 1/2/4/8 boundaries, full replacement, no bypass, back-to-back headers, independent simultaneous transfers straight and crossed × VC pair. Include both heads of one input targeting different outputs. |
| Ownership | Free, acquire, hold through missing payload/zero credit/CSR, same-target rival, interleaved other VC, stalled tail, release, next owner and zero-length. Block VC0 while VC1 progresses, then reverse. Compare to traffic deliberately sharing one VC. |
| Credits | Each bank × old count 0/1/2 × request × encoded return. Separate illegal full returns, exhaust one bank with the other usable, asymmetric latency, two returns in idle, repeated and deferred pulses, same-cycle debit and return. |
| Arbitration | Mode × winner × primary/secondary. Each cursor and weight pattern, uncontended and all-to-one, continuous and intermittent eligibility, greedy match losing a possible pair. Compare primary flit ratios under the specified conditions. |
| Policy | Sample mode × preferred/nonpreferred class × source full × target credits {0,1,2} × competing request present on **request**, including blocked heads. Sample eligible winners separately. Exercise H−1, H, saturation, urgency during a repeat, multiple urgent requests, lost eligibility and H+4 bound. Record missed release windows separately. |
| CSR and counters | All 16 mode transitions during active packets, blocked tails and pending turns. Threshold and weight changes, pause/resume, CSR reads during full occupancy, clear/freeze, 0/1/2 increments, wrap, per-VC sums, disabled counters, illegal addresses and sticky clear. |
| Reset and errors | Reset at idle, dual ownership, credit exhaustion, stalled retry and CSR. Test bad returns at full with and without send. Inject impossible candidate conflicts at the unit checker boundary. Report any fault that cannot be stimulated at pins separately. |

Start constrained-random runs with recorded seeds 11, 29, 47 and 83, biased toward hot destinations, mixed VC lengths, burst gaps, changing credit latency, long stalls, retries and mid-packet control. Record parameters, event trace, seed, first mismatch and drain timeout. Only require a finite drain when generators complete all packets and endpoints return credits. Require the service bound on every continuous eligibility streak and separately test a permanently creditless destination without expecting progress.

Target all reachable planned bins. Freeze definitions and sampling points before running. Publish raw bin counts, unhit cases, legal versus defensive domains, emitted line/branch/toggle counts and per-point exclusions with source evidence. A zero-credit winner and two transfers from one physical port are forbidden outcomes to assert against. Structural constants need elaboration evidence. No claim of closure based on a model hit alone or a missing counter.

After the clean regression, mutate temporary copies for VC aliasing, owner release, duplicated input, cross-bank debit, zero bypass, lost repeat, wrong QoS polarity, ignored congestion, stuck age, CSR leakage, double-event undercount and missing sticky clear. Distinguish detected, survived, invalid and justified equivalent cases. Recheck V1 and V2 source hashes.

## Milestones and proposed files

Only the three files in `docs/v2/` are new in Phase 1. All paths below describe future work after approval.

1. Resolve physical evidence and branch permissions. Agree on the packet change, endpoint protocol, fairness scope and area budget. Start with a V2 codec, reference transactions and the minimum TT pin harness. Use `rtl/v2/nf_v2_link.sv`, `verification/models/v2/` and `verification/unit/v2/`.
2. Build and verify a queue, packet context and bank in isolation, then the four-queue RR router. Use `rtl/v2/nf_v2_{fifo,packet,credit,alloc,router}.sv`, the existing crossbar and `rtl/v2/tt_um_nanofabric_v2.sv`. Check arbitration before adding policy. Measure this first wrapped milestone for fit.
3. Add weights and QoS, then age and congestion in `rtl/v2/nf_v2_sched.sv`. Verify each policy and bounded waiting with control inputs before connecting the CSR bank. Measure each increment. Examine head decode → ownership/credit mask → ranking → secondary exclusion → output mux and full-replacement ready paths.
4. Add `rtl/v2/nf_v2_{csr,perf,errors}.sv` in stages. Integrate checks at the matching and credit boundaries. Measure the read mux, counter carry paths, reset fanout and fault gating. Run end-to-end stress and mutations. Evaluate optional logic only with demonstrated physical margin.
5. Use separate `scripts/v2/`, `build/v2/` and `reports/v2/`. Keep sources under a subdirectory so `rtl/*.sv` still selects V1. Stage a V2 source manifest and wrappers in the TT layout on the development branch only at the physical milestone. Update that branch's `info.yaml` and source list together. Keep the baseline tag immutable. The current workflow runs on push and includes GLS. Before a milestone push, provide an approved V2 pin harness for the required GLS job. No V1 harness should be run against a V2 pin protocol.

At each increment run Verilator lint, targeted Cocotb and Yosys structural checks, then identical flattened typical-corner mapping. Record FF, mapped logic, total, Liberty and LEF deltas against both wrapped V1 and the previous milestone. Use the hosted TT workflow for the RR, policy and full candidates. Collect resolved settings, placement, congestion, extracted worst setup/hold corners, DRC, LVS and GDS artifacts. Reject a fit based only on synthesis area. Do not pipeline acceptance without revisiting reservations, stale credits, full replacement and the oracle.

## Post-silicon checks

With a synchronous host, configure the bidirectional pin directions before selection and reset both endpoints together. Start at a low clock, read policy and all free counts, exercise tagged straight and crossed header/payload traffic, then alternate credit stalls and VC contention. Compare short frozen measurement windows with host traces, inject an excess return, read and clear sticky status and reset mid-packet. Compare VC0-only and dual-VC workloads at matched offered loads. Sweep frequency only within the validated clock and board limits.
