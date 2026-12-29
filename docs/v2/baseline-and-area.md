# NanoFabric V2 | Phase 1 evidence and area budget

Historical Phase 1 review, 2026-12-28. See [Phase 2 measured profiles](../../reports/v2/phase2.md) for the implemented design and revised PMU strategy. This earlier sizing model assumed two-entry FIFOs and eleven dedicated counters.

## What is preserved

The existing annotated tag `v1.0-physical-baseline` resolves to `bbd530012a60651cec922cc51292a4a6b1501444`. Local `master` and the local tracking ref `origin/master` point at `5e26cdc518a974892985376df1cc9aea08c24543`. The delta is five files under `test/`. All seven [closure hashes](../../reports/closure/original.sha256) passed and the seven submission copies have the same hashes. The tag covers RTL, all 56 tracked report files, verification, pinout, workflow and physical configuration. The tag does not archive the Actions artifacts.

The checkout already had a local change to `.gitignore` for test products. It was left intact. Git could not create `.git/index.lock` on the read-only mount. The existing tag stays in place. The proposed branch is `v2-dev` from `5e26cdc`, including the later test harness. In a writable checkout, before implementation, use `git switch -c v2-dev 5e26cdc518a974892985376df1cc9aea08c24543` with the worktree still at this revision. Keep the Phase 1 notes on that branch. Do not move the baseline tag.

## V1 evidence

| Flattened top | FF | Generic logic | Mapped logic | Mapped total | Liberty µm² | LEF sum µm² |
|---|---:|---:|---:|---:|---:|---:|
| Router | 42 | 185 | 205 | 247 | 4,176.6354 | 4,176.7488 |
| Wrapped router | 42 | 187 | 207 | 249 | 4,196.5938 | 4,196.7072 |

The [integrated mapping](../../reports/router/integrated.csv) and [cell breakdown](../../reports/router/tt_um_nanofabric.txt) include the router in the wrapper. The [standalone subtotal](../../reports/ihp_summary.csv) of 4,223.4696 µm² excludes optimizations across instance boundaries. Use the wrapped measurement for deltas. The four unsupported scan expressions concern unused cells. The small Liberty/LEF difference comes from three a22oi cells.

The [extended closure report](../../reports/closure/closure.md) supersedes the earlier 68-bin integration summary. Each top ran 166,781 cycles across 24 seeds, with 56,530 accepted, 56,471 delivered and 59 flushed flits, 12,522 completed packets and 84/84 goals. Emitted line and branch counts were 13/13 and 18/18. Router toggles reached 159/159 and wrapper toggles 194/202. Eight unused low GPIO bits were constant. Seven targeted mutants were detected. The unit campaigns separately cover FIFO depth/width, packet length, packet arbitration, credit boundaries and crossbar selection. These are historical V1 results. No V2 coverage is claimed.

## Physical evidence still required

GDS, precheck and viewer success were previously reported. Only a PNG was present in the downloaded render archive. The checkout contains synthesis results but no run metrics, DEF or extracted STA reports. The GitHub CLI could not reach the API. The reported **approximately 33% remains unverified**. Final cell area, cell count, placement utilization, setup/hold worst slack and TNS, critical endpoints, congestion, DRC, LVS, routed wire length and usable spare area are unknown.

| Evidence | What it establishes |
|---|---|
| [info.yaml](../../info.yaml) and [GDS workflow](../../.github/workflows/gds.yaml) | 1×1, tt_um_nanofabric, ttihp27a, ihp-sg13g2, LibreLane 3.0.17. The action resolves the PDK. Check the run's pdk.json. |
| [src/config.json](../../src/config.json) | clk period 20 ns (50 MHz constraint), CTS on, hold repair margins 0.1/0.05 ns, placement target density 60%, global congestion allowed, absolute sizing, PDN pitch/width 50/2.1 µm. clock_hz=0 in metadata gives no operating guarantee. |
| Local PDK defaults | CoreSite 0.48 × 3.78 µm, signal routing Metal2 through TopMetal2, pin layers Metal3/Metal2. Shuttle overrides and reserved tracks must be read from the resolved run. |

The [SG13G2 tile table](https://github.com/TinyTapeout/tt-support-tools/blob/main/tech/ihp-sg13g2/tile_sizes.yaml) gives a **planning** rectangle of 202.08 × 154.98 = 31,318.36 µm². This differs from the historical 167 × 108 approximation in the V1 report. If the run used this table and no explicit core override, LibreLane's floorplan script subtracts six site widths per side and one row each at top and bottom. The resulting 196.32 × 147.42 rectangle is 28,941.49 µm². At a hypothetical 60% occupancy that is 17,364.90 µm² of cells. The density setting controls placement, not a signoff limit. Even if 33% used exactly this core denominator, the difference to 60% would be 7,814.20 µm² before reserves. This conditional calculation cannot establish remaining capacity.

### Close the evidence gap

1. Match the [GDS run](https://github.com/Khush-patel-10/NanoFabric/actions/workflows/gds.yaml) to the full tagged SHA above. A rerun on a later commit is a separate measurement. Save run ID, attempt, tool versions and PDK revision.
2. Inspect `GDS_logs/runs/wokwi/` after extraction. Use `resolved.json`, `final/metrics.csv` or JSON, final DEF rows and blockages, detailed placement metrics, global congestion and detailed route reports, all extracted STA corner reports and DRC/LVS summaries. Check the final SDC, constrained endpoints and exceptions. Report setup and hold separately with the worst corner, path and units. Record skipped checks explicitly.
3. Reconcile instance area and utilization at the same stage. Identify the reported denominator, movable cell classes, CTS, ties, buffers, taps, filler and decap treatment. Sum legal row sites less the union of fixed obstructions and keepouts. Avoid counting a blockage twice. Removable filler is different from logic. Report the utilization before fill and physical overhead after routing separately.
4. Estimate additional logic from a demonstrated routable density times legal site area minus existing non-replaceable occupied area and a measured reserve for incremental CTS, hold repair and congestion. Recheck local row fragmentation, overflow, detailed routing, DRC, LVS and slack on each candidate. Only routed experiments establish usable expansion.

## Phase 1 sizing measurements

Yosys 0.33 (2584903a060), SG13G2 `sg13g2_stdcell_typ_1p20V_25C.lib`, revision `c4b8b4e5e7a05f375cca3815d51b3a37721fbf5c`. The narrow rows below are new standalone mappings of **unchanged V1 modules**. The four-bit references come from V1. No V2 logic was built.

| Module | Width | FF | Mapped logic | Total | Liberty µm² | LEF µm² |
|---|---:|---:|---:|---:|---:|---:|
| FIFO depth 2 | 4 | 12 | 36 | 48 | 1,037.8368 | 1,037.8368 |
| FIFO depth 2 | 3 | 10 | 33 | 43 | 885.4272 | 885.4272 |
| FIFO depth 2 | 2 | 8 | 30 | 38 | 733.0176 | 733.0176 |
| 2×2 crossbar | 4 | 0 | 16 | 16 | 130.3344 | 130.6368 |
| 2×2 crossbar | 3 | 0 | 12 | 12 | 97.7508 | 97.9776 |

Reproduce the standalone flow from [map_ihp.py](../../scripts/map_ihp.py) in memory. Read the Liberty with `-lib -ignore_miss_func`, read one RTL file with `-sv`, then `chparam -set DATA_WIDTH W TOP`, `synth -nordff -top TOP`, `scc -expect 0`, `check -assert`, reject latches, run `dfflibmap` and `abc` with the same Liberty, clean, check and use `stat -liberty`. Multiply cell counts by matching LEF macro sizes. All three new mappings passed structural checks. The existing script writes V1 reports, so use separate output paths for V2.

## Incremental Liberty area model

Numbers are deltas in µm² against the wrapped V1. Standalone arithmetic assumes additive blocks. Other ranges are engineering estimates from register counts and rough logic complexity. In this library a dfrbpq_1 costs 48.99, mux2_1 18.14, NAND2 7.26 and XOR2 14.52 µm². Allow roughly 65–90 µm² per enabled control bit and 84–116 per counted bit including local logic. Decoder, mux and priority costs vary strongly with synthesis. These ranges are neither confidence intervals nor post-route bounds.

| Feature | Δ FF | Δ µm² | Basis |
|---|---:|---:|---|
| Four 3×2 FIFOs replacing two 4×2 | +16 | +1,466 | 4 × 885.4272 − 2 × 1,037.8368 |
| Four credit banks replacing two | +4 | +457 | Two more measured depth-two banks, before error taps |
| Retire both packet arbiters | −6 | −715 | Two measured 357.3612 blocks |
| Narrow final crossbar | 0 | −33 | Standalone difference |
| Four short packet contexts replacing two | +4 | +320–700 | 12 vs 8 bits plus length logic |
| Per-input VC data selection and tag routing | 0 | +120–350 | Two 3-bit muxes and tag steering |
| Ownership decode, class-independent RR and matching | +2 | +850–1,800 | Four candidates, conflict masks, two selections |
| Weighted quota | +1 | +250–600 | Repeat bit, weight select and cursor logic |
| QoS class filter | 0 | +120–360 | Class mask and reductions |
| Waiting age and promotion | +12 | +1,100–1,800 | Four saturating 3-bit ages and urgent selection |
| Occupancy and credit preference | 0 | +280–650 | Expose full and capacity without shadow counters |
| GPIO protocol | 0 | +240–450 | Offer, return and management decoding |
| CSR controls | +9 | +540–900 | Mode, class, threshold, weights, enable and write decode |
| Eleven 4-bit event counters | +44 | +3,700–5,100 | Includes two-wide event increments |
| Readback | 0 | +300–780 | Shared selection and output mux |
| Error detection and sticky status | +3 | +350–800 | Local checks, inhibit and clear |

Rounded planning totals are **131 FF, 13,543–19,663 µm²** including V1, or about **+9,346–15,466 µm²**. The estimate spans 47–68% of the conditional core before physical overhead. Even the low incremental estimate exceeds the illustrative 33% to 60% difference. Treat full feature fit as high risk. No justified mapped cell total or critical path delay exists for V2 yet.

| Cumulative sizing checkpoint | Estimated FF | Estimated Liberty µm² |
|---|---:|---:|
| RR with four queues and GPIO decode | 62 | 6,903–8,673 |
| Add weighted and QoS scheduling | 63 | 7,273–9,633 |
| Add age and congestion | 75 | 8,653–12,083 |
| Add CSR, counters and readback | 128 | 13,193–18,863 |
| Add error checks and sticky status | 131 | 13,543–19,663 |

The intermediate policy estimates assume externally driven control fields for isolated sizing. For a TT milestone connect writable policy bits before mapping so constant propagation cannot remove the new modes. Count those bits only once. Counter and error logic share the event decoder. Integrate a valid event source before claiming a measured increment.

First measure the four-queue RR design and the scheduler separately. If necessary compare a compact depth-two FIFO with shared pointer arithmetic, fixed promotion threshold, and counting per-VC totals with modulo sum on read instead of a redundant total register. A two-bit FIFO would save only 609.64 µm² across four queues before packet redesign. Halving counter width saves roughly 1,850–2,550 µm² but wraps a two-wide count in two busy cycles. Preserve primary semantics and review reductions before adopting any. Defer generator, LFSR, loopback, BIST and hardware benchmark switches. A host can already restrict traffic to VC0 for comparison.
