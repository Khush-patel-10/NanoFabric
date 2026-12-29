# NanoFabric V2 | Architecture

## Phase 3 scheduling

P6 is the development default with one FIFO slot and two downstream credits per VC. P2 retains one credit. All P0–P7 geometries remain available. A4 adds ENABLE_WRR and ENABLE_QOS with WEIGHT_WIDTH=2 (legal widths 1–4). Only the NF_V2_EVAL harness exposes configuration pins. The TT wrapper now defaults to ENABLE_CONFIG=1 and uses the [Phase 5 management protocol](link.md#phase-5-management). Setting ENABLE_CONFIG=0 fixes RR and removes the configuration block.

Both selections use the eligibility and conflict rules below. Mode 00 and disabled modes use Phase 2 round-robin. In mode 10 each selection prefers eligible VC1 over VC0, breaking ties in circular order. Single-VC QoS reduces to RR. VC identity therefore determines both class and credit pool. An eligible VC0 can starve under sustained VC1 contention. Blocked VC1 heads do not participate.

In mode 01 each logical source queue q gets 1 plus the unsigned field starting at bit q × WEIGHT_WIDTH in cfg_weights. Zero encodes one flit. This isolates siblings without replicating weights per destination. The primary cursor serves up to that many accepted flits per visit, headers included, then advances. If another queue wins instead, it starts a fresh visit. No grant holds the budget. In dual-VC WRR the other input uses its own VC turn and residual budget for compatible second grants, following the same rule. This prevents secondary service from repeatedly favoring VC0. Both selectors skip blocked candidates immediately.

With stable configuration and continuous eligibility, a primary win takes at most one plus the sum of other weights in data opportunities, including the win. Saturated queues sharing one output receive their weight ratios over complete rounds. Changing compatibility and extra secondary opportunities can alter aggregate shares.

Drive cfg_mode and cfg_weights synchronously and pulse cfg_restart on the edge applying an atomic update. That edge uses the new policy and fresh quotas, including any concurrent grants. A restart preserves rotation order. Leaving WRR clears budgets and restores secondary VC0 preference. Reset also selects primary queue zero. No update flushes FIFOs, ownership, packets or credits.

## Phase 4 adaptive scheduling

Mode 11 ranks each grant's eligible candidates in four tiers. First come promoted heads, then full FIFOs (depth > 1 only), then heads with at least two free downstream slots, then remaining candidates. Use the same RR cursor within a tier. A full FIFO always has a valid head, so at depth one fullness adds no distinction. Only registered credit levels participate. Neither pressure nor promotion overrides ownership or credit eligibility.

With ENABLE_ADAPTIVE and ENABLE_AGING set, each VC counts unserved head edges, including credit and ownership stalls, saturating at 2^AGE_WIDTH − 1 (default width 3). Empty queues, reset, leaving mode 11 and either accepted grant clear age. Replacements start at zero. Pause holds age. Pulse cfg_restart with any policy or threshold change. That edge evaluates from zero and counts a new wait if active. The unsigned cfg_threshold compares against pre-edge age. Zero promotes all candidates. Disabling aging drops promotion and its bound. Disabling adaptive removes both and maps 11 to RR.

Under a stable threshold T with no restart, a continuously eligible head wins within T + 2 × NUM_VCS unpaused opportunities including service. After T misses the head remains in the top tier. Each subsequent primary win advances past at least one position toward it, and a secondary win serves it sooner. Credit shortages, ownership gaps, pauses and repeated reconfiguration can extend wall-clock wait indefinitely.

## Phase 2 datapath and RR contract

The [link and packet specification](link.md) and [Phase 2 results](../../reports/v2/phase2.md) take precedence over the original proposal below. V2 requires endpoint changes. The [defaults](../../rtl/v2/nf_v2_config.svh) use two ports each way, three-bit flits and two VCs. One-VC builds omit the second queues, contexts and banks. GPIO width is fixed. Both depths accept 1, 2, 3, 4 or 8 independently.

Queue index is input × NUM_VCS + VC. Bank index is destination × NUM_VCS + VC. Depth-one storage uses one valid bit and no moving pointers. Other FIFO pointers explicitly wrap at depth−1. Counts use ceil(log2(depth+1)). With depth one or greater, a committed pop permits same-address replacement. A full, blocked VC need not prevent offering its sibling on the next edge.

Each logical queue has an independent saved destination and remaining count. An active peer with the same VC and destination blocks the other input even when temporarily empty. Only a switched flit advances the context. For eligible queues the primary winner is first in circular order from the cursor. Filter its physical input and output, then repeat the search from the same cursor. The second match can only use a different input and output. A per-input VC mux feeds the V1 crossbar with four bits including the tag. There is no current-return or incoming-data bypass. A single new acceptance per input is distinct from a single old-head transmission from that input.

After a primary transfer, advance past its queue, independent of the secondary. The cursor holds on idle or pause. A continuously eligible requester wins within 2 × NUM_VCS data opportunities including the win. Each earlier primary skips at least one remaining position before it. No bound applies during credit starvation, incomplete packets, unavailable ownership or indefinite pauses. Greedy scheduling can miss a feasible pair. Cross-VC reordering is expected. Per-source-VC packet ordering and per-output-VC non-interleaving are mandatory.

Full-bank returns are filtered before debit. Both FIFO and credit depths can be non-powers of two. Returns must have strictly positive latency.

### Phase 6 monitoring

The [PMU](link.md#phase-6-performance-monitoring) taps pre-edge queue state, accepted pops, credit availability and packet context. A common vector carries eight two-bit increments. The two counters select independently, including the same source. The low bit toggles on one event and either a carry or two events increments the upper bits. Freezing all counters avoids snapshot registers. Management uses the existing pause path. Counter state has no feedback to arbitration or credits.

### Phase 7A and proposed 7B

[Error reporting](link.md#phase-7a-error-reporting) observes the existing packet contexts, grants, token pools and command sequencers. Status is passive. Checks cannot infer a lost payload or a host returning a token for the wrong non-full bank.

Consider the following only after the Phase 7A physical review. No 7B controls are implemented.

* ENABLE_QOS_MAP would select VC0 high, VC1 high (default) or equal priority with RR ties at an atomic policy commit. Retain packet context.
* ENABLE_VC_MODE would accept a coordinated change only with ingress stopped, all FIFOs empty, no packet owners, all credits restored and the endpoint ready. Reject busy requests with visible unchanged mode and retry after draining. Reject VC1 offers while single. Never discard or synthesize credit state.
* ENABLE_CREDIT_WATCHDOG would generate saturating per-bank timers of parameterized width. Count unpaused edges with queued demand and zero credits. A programmable nonzero threshold raises a sticky timeout once on crossing, eligible for PMU counting. Zero disables. Reset elapsed time on credit recovery or loss of demand. No packet or token intervention.

## Phase 1 design rationale and candidate policies (historical)

See [baseline measurements](baseline-and-area.md) and the [verification plan](verification.md).

## Starting point

The [V1 router](../../rtl/nanofabric_router.sv) has two physical inputs and two outputs. Each input has a two-entry synchronous FIFO and a destination plus three-bit remaining count. Header bit 3 selects the output and bits 2:0 count 0–7 payloads. The entire four-bit flit is forwarded. A packet RR arbiter locks each output on the first successful non-final header and releases on the last successful flit. A missing payload can idle a whole output. Each destination starts with two credits. A return cannot fund a same-cycle send at zero. A full input accepts a replacement on a pop and an empty input has no bypass.

The [wrapper](../../rtl/tt_um_nanofabric.sv) uses both nibbles of UI and UO for data, UIO 1:0 for input valid, 3:2 for returns, 5:4 for ready and 7:6 for output events. All 24 GPIOs are occupied. The dedicated clock, synchronous active-low reset and harness enable retain their V1 functions. The selected harness drives the design. Never reuse ena as a protocol bit.

## Proposed data plane

Use four independent queues indexed by `q = 2*i + v`, where physical input i and VC v are each 0 or 1. Each queue holds two three-bit flits initially. DEPTH is an elaboration parameter in {1,2,4,8}. The alternative VC can progress when one head is blocked. Traffic sharing a VC still experiences head-of-line blocking.

1. Demultiplex one offer per input into its selected queue. The ready response refers to this offer alone. Permit full replacement on that queue's committed pop. Read only registered heads for allocation. No empty bypass.
2. Each queue has a two-bit remaining count and one saved destination. Zero means header. The header is `{destination, payload_count[1:0]}`, followed by 0–3 arbitrary three-bit payloads. Header and payload bits pass unchanged. VC is carried on every flit. Class is the VC ID. The two endpoints reassemble separately by VC. No ordering guarantee spans VCs.
3. Allocate downstream VC **v** on output **d** by identity. A successfully switched non-final header reserves (d,v) for its input until its final payload switches. Header-only traffic acquires and releases on the same edge. The reservation can be derived from each nonzero remaining count, saved destination and implicit queue ID, including while its FIFO is empty. A different VC on the same wire can use intervening cycles. There is no dynamic VC renaming.
4. Form one candidate per nonempty head. A header requires a free target. A payload requires unique matching ownership. Both require a positive registered credit in (d,v). Reject a structurally illegal allocation before it can commit. A legally blocked competitor waits without error.
5. Select a primary and optionally a secondary candidate by the rules below. Drive output data, VC and valid from the committed matches. Each match pops exactly one queue, spends one credit, updates exactly one context and records one transmitted flit. Only successful headers load context and only successful payloads decrement it. Never let ready, a new offer, packet completion or a return feed back into selection. Independent handshakes can enqueue on the same edge.
6. Four credit banks start with two free slots each. Each downstream endpoint must actually reserve two slots per VC. Free plus outstanding equals two independently for each bank. There is no borrowing. A legal return needs an outstanding token from an earlier edge. Next free count is old free plus legal returns minus committed sends. At zero, a return enables the following cycle. At full, reject and flag any return even with a send, then debit the send. This deliberately tightens V1's defensive simultaneous-full behavior.

## Pin protocol

Sample stable values at the rising edge. Reset overrides all commands. Keep `uio_oe = 8'hF0` and the unused low UIO drivers zero. Numeric pin slices below use lane j = 0 or 1. The return for output j can travel with an unrelated offer from input j.

| Pins | Direction | Normal operation |
|---|---|---|
| ui_in[3:0], ui_in[7:4] | In | Lane 0 and 1 symbols respectively. When offering, bit 3 is VC and 2:0 are the flit. |
| uio_in[1:0], uio_in[3:2] | In | Lane 0 and 1 operation respectively, table below |
| uo_out[3:0], uo_out[7:4] | Out | Per destination, bit 3 is VC and 2:0 are the switched flit. Ignore on invalid. |
| uio_out[4+j] | Out | Acceptance of the selected input offer, zero without an offer |
| uio_out[6+j] | Out | Committed output event, no additional ready handshake |

| Operation | Offer | Return for destination j |
|---|---|---|
| 00 | None | Idle symbol bits [1:0] are independent return strobes for VC1 and VC0 respectively. Bits [3:2] zero in data mode. |
| 01 | Yes | None |
| 10 | Yes | VC0 |
| 11 | Yes | VC1 |

The source must present an offer without waiting for acceptance. A rejected flit stays first in its source VC. The source may retry it, offer the other VC, or idle next cycle. Never advance a rejected VC. A credit pulse is consumed independently even if the co-carried offer stalls. Re-encode the return on every retry. There is room for one return per output per busy cycle, or two distinct returns per idle lane. If two tokens for the same VC become due, or both VCs free slots while that lane offers, queue the excess at the endpoint until encoded. Service pending returns fairly. Idle both lanes with all zeros. Avoid a combinational path from router output to a return or input on the same edge.

Examples use hexadecimal UI and the low nibble of UIO input.

| UI | UIO | Meaning |
|---|---|---|
| C1 | 5 | Input 0 offers VC0 header 001 to output 0 with one payload. Input 1 offers VC1 header 100 to output 1 with no payload. |
| 05 | 1 | Input 0 offers VC0 payload 101, assuming the first header was accepted. Its top data bit cannot reroute it. |
| 12 | 0 | No offers. Return output 0 VC1 and output 1 VC0, assuming both tokens are outstanding. |
| C6 | 0 | Write mode 10, favor VC1, select threshold 3. No flit or credit transaction. |
| 91 | 0 | Read the transmitted-flit counter. |

### Cost and alternative

Two physical transfers per cycle remain possible. Payload bits per active lane fall from 4 to 3 (25%). Maximum packet payload falls from 28 to 9 bits. With continuous maximum-length packets, payload throughput falls from 3.5 to 2.25 bits/lane/clock (35.7%) before gaps, contention and management. A 28-bit message needs four V2 packets with endpoint framing/padding. One CSR cycle displaces up to two transfers. Single-source traffic should use both VCs to bypass a stalled offer.

The link is electrically compatible with TT and protocol-incompatible with V1. An unrestricted four-bit lane with two VCs plus idle needs 33 input symbols. Two such lanes and even just three return choices per destination need 9,801 input codes, exceeding 4,096 available. If preserving V1 flits is more important, use a two-cycle metadata/returns phase followed by a four-bit data phase with held VC tags and accept strobes. This retains 0–7 payloads at up to half the flit rate, adds framing state and limits interleaving to frame boundaries. The proposed single-cycle protocol prioritizes flit throughput.

## Switch and arbitration contract

One global two-bit cursor starts at q0. Rank eligible queues in circular order starting at the cursor. Pick the first queue in the best permitted rank, then remove all queues sharing its input or output and pick the best remaining candidate using the same pre-edge ordering. The second choice is opportunistic and never postpones the first. This greedy matching is maximal. It can deliver one flit when a different first choice would deliver two. A global first choice avoids competing per-output grants consuming the same port. Reject any illegal final grant vector before all dependent updates.

| Mode | Preferred eligible candidates before circular tie-break |
|---|---|
| 00 RR | All |
| 01 weighted RR | All, with one or two consecutive primary opportunities according to the selected queue's weight |
| 10 QoS | Configured high VC if present, else the other class |
| 11 congestion | Lexicographic maximum of (source queue full, target credit bank full). Prefer draining a full queue, then avoid using a last credit when an equally full source has more downstream space. |

* A primary win normally sets cursor to winner + 1 modulo four. In mode 01, a weight-two primary with an unused turn leaves the cursor at that winner and sets a repeat bit. The next primary consumes the repeat if it is that queue. If it is absent, discard the repeat and treat the next winner as a fresh turn. No service means no turn change. No saved debt across inactive turns.
* Weights measure **primary flits**, including headers. A secondary affects actual throughput, counters and age but does not consume primary quota or move the cursor. With four continuously eligible queues competing for one output and no overrides, a round gives each its programmed one or two primary flits. Packet reservations, sparse credits, secondary matches and promotion can change observed ratios.
* One three-bit saturating age per queue counts consecutive eligible data cycles lost. Clear on service or ineligibility, hold through CSR cycles. At age ≥ H (3 or 7), urgent queues outrank all normal candidates in every mode. Break urgent ties in cursor order. An urgent primary always advances the cursor and clears any repeat. Use the same urgent filter on the secondary subset. Default H=7. The shorter threshold may override weighting earlier.
* A queue continuously eligible from age zero can lose H data opportunities before becoming urgent. Once urgent, every other primary advances past at least one intervening ID. With four IDs it wins within the next four opportunities, at most H+4 including its win. Secondary service can only end its wait sooner. The fixed-configuration bound assumes normal functioning, no reset or fault and counts data cycles, excluding CSR cycles. At varying thresholds use the maximum H. Mode writes preserve cursor and ages and cancel repeat only.
* Ineligibility includes a missing payload, unavailable ownership or zero credits. There is **no finite bound** from packet arrival under these conditions. A recurring single free slot does not imply continuous eligibility. Persistent same-VC competitors can miss isolated release windows. Do not claim packet fairness for that case. Require compliant sources eventually finishing packets, a fair return path, data opportunities and sustained eligible service windows for progress. If fairness at every allocation boundary becomes mandatory, separately budget a per-resource waiting turn and re-evaluate the scheduling contract.

## Management and performance

Only when both operations are 00, UI[7:6] selects the transaction. 00 is normal idle/returns. 01 is reserved. 10 reads address UI[5:0]. 11 writes register UI[5:4] with UI[3:0]. When either lane offers, the entire cycle is data mode regardless of the data bit pattern. An idle lane then uses only the return mask. A malformed idle symbol invalidates that lane's returns and flags a framing error. A reserved global cycle has no data or credit effects.

A CSR transaction takes one rising edge. Both ends defer all offers and returns, and the router pauses all data-plane movement, ready and valid. Read the pre-edge register value combinationally on UO, zero-extended to eight bits. UO is zero on writes or illegal accesses. Invalid commands have no requested side effect. Enforce mutual exclusion in the common endpoint driver. No in-band packet can impersonate a command while an offer is present. A controller must replace **both** idle nibbles deliberately for a CSR and retain any deferred tokens. Consecutive commands allow coherent reads while paused. A legal write affects the next data cycle, including the scheduling of already active VCs, without changing their ownership, destination, remaining count, queues or balances.

| Read UI | Write UI | Register and reset |
|---|---|---|
| 80 | Cx | Policy. x[1:0] mode, x[2] preferred VC, x[3] selects H=7 when set, else 3. Reset C (RR, prefer VC1, H=7). |
| 81 | Dx | Weight bit q gives 1 + bit for queue q. Reset 0. A policy or weight write cancels repeat. |
| 82 | Ex | x[0] sets count enable, x[1] clear all counters, x[2] clear all sticky errors, x[3] reserved zero. Strobes read zero. Reset disabled. |
| 83 | — | Sticky [0] bad return, [1] allocation/commit fault, [2] illegal encoding or CSR. Reset 0. |
| 84 | — | Four two-bit free counts at offset 2×(2d+v). Reset AA. |
| 85 | — | Queue nonempty mask [3:0] and full mask [7:4], bit order q. Reset 0. |
| 90–95 | — | Operating cycles, transmitted flits, completed packets, contention cycles, stall cycles, credit starvation cycles in order |
| 96–99 | — | Per downstream VC transmitted flits in order (0,0), (0,1), (1,0), (1,1) |
| 9A | — | Protocol error cycles |

All other reads, Fx and writes setting reserved bits are illegal. Sticky errors are independent of count enable and setting dominates clearing. The eleven counters use parameter W=4 initially (supported proposal 2–8), reset to zero and wrap modulo 2^W. Clear dominates increments. Count only enabled, non-reset data cycles for operating time and traffic. The error counter also counts enabled malformed command cycles, once per cycle regardless of fault multiplicity. Legal management cycles are excluded. For exact 4-bit burst statistics, clear and enable with E3, run at most seven data cycles at two events per cycle, freeze with E0, then read. Longer windows require modulo sampling or wider counters.

* Flit and completion events add 0, 1 or 2. Completion means a committed zero-length header or last payload. Per-VC events add at most one. Their sum equals total flits modulo the counter modulus.
* Contention counts a cycle with at least two eligible requests sharing an input or output. Stall counts any nonempty head left unserved, even during other progress. Credit starvation counts any nonempty, ownership-compatible head with zero current credits. These bins may overlap.
* Check credit validity against pre-edge outstanding tokens. Discard just an invalid return. A full bank plus send cannot create a free slot for a stale token. A wrong-bank pulse into an outstanding bank cannot be identified without additional token IDs.
* Detect duplicate active owners per (d,v), payload without matching ownership, conflicting header commit, duplicate input/output consumption and attempted empty or uncredited commit. Derive checks from proposed grants and registered state. Inhibit all switches and input acceptance on a structural fault and preserve buffered state. Account for independently valid returns. Expose the fault until cleared. A persistent fault requires coordinated reset. Verify the mapped visibility of checks, since synthesis may remove logically redundant predicates. This is protocol checking, not comprehensive upset protection.
* Hold rst_n low through at least one rising edge at both endpoints. Suppress all transfers, discard partial frames by explicit agreement, clear contexts, FIFO occupancy, scheduler, counters and errors, and restore downstream slots. Discard old returns. Never reset data storage merely to clear validity. No timeout, drop or forced unlock. Payload data has no resynchronization marker and a stalled owner may be legitimate.
