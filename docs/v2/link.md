# NanoFabric V2 GPIO and management protocol

This specification supersedes the initial depths and management behavior in the Phase 1 proposal. The harness keeps the V1 directions, synchronous active-low reset, rising-edge clock and dedicated enable. Select the project and keep ena high. No extra pins. UIO OE = F0, unused lower UIO drivers zero. Drive before the rising edge and sample settled outputs **at** that edge. Values in tables are hexadecimal.

## Phase 7I network overrides

The pin encoding below applies to both builds. These changes take precedence over the standalone register tables.

* Lane 0 connects to A0, lane 1 to B1. A1 transmits to B0, B0 transmits to A1. Each link input always routes to its local endpoint. Tags, headers and payloads pass unchanged. Order holds within each source, destination and VC. Other streams can complete independently. Ownership of an output VC lasts through the final flit, including credit and payload gaps.
* With B_VCS=2 both endpoints support both VCs on every path. B9 selects this reset default. B8 disables VC1 globally. VC1 offers while disabled are rejected and VC1 returns ignored. Either sets A0 bit 3. A valid concurrent VC0 return still applies. With B_VCS=1 the 7E rule applies, allowing VC1 only on A-local packets.
* A8/A9 choose one/two credits per external VC, including disabled banks. Finish all packets and return all tokens. Poll B0 bit 3 before changing VC mode or capacity. Both routers must have empty queues, no reservations and no outstanding credits. Busy changes set A0 bit 3 and preserve the current configuration. Coordinate external capacity with both receivers. Confirm B0 and 87 before restarting.
* Each input VC at an endpoint has one slot. Each internal VC has LINK_DEPTH receive entries and exactly that many independent tokens per direction. Only a receiver pop on that VC returns a token. With ENABLE_CREDIT_REUSE=1 and LINK_DEPTH=1 the sender can immediately refill that slot. External credits remain usable starting on the next data edge. Management pauses both routers. Consecutive management reads form a coherent group.
* B1 bits 0–4 report nonempty A0 VC0, A0 VC1, A1 VC0, B1 VC0 and B0 VC0 queues. B3 retains owner valid and destination nibbles for the first four. B1 bit 5 reports the fifth owner (destination 1). B2 has two-bit external counts at bits 0, 2, 4 for endpoint 0 VC0, endpoint 0 VC1, endpoint 1 VC0. Add bits 6 and 7 of B1 to the corresponding B2 bits to get VC0 free credits A→B and B→A respectively.
* With B_VCS=2, B4 bits 1:0, 3:2 and 5:4 report VC1 free credits A→B, B→A and endpoint 1. Bits 6 and 7 report nonempty A1 and B0 VC1 queues. B5 bit 0 reports nonempty B1 VC1. Bits 1–3 report active VC1 owners A1, B0 and B1 respectively. Their destinations are 0, 1 and bit 4. Internal occupancy equals LINK_DEPTH minus free credits. B4/B5 are unavailable in the single-VC B build.
* Four timers monitor one group at a time. Read A4 and 85 on consecutive management edges to identify each stalled bank. PMU starvation still covers all banks without identifying the affected link.
* 90 bits 0–2 are enable, cycle overflow and event overflow. The network has one selectable counter. 9C–9E read zero and set unsupported. Use the network selector sequence below.
* Dual-link RR alternates physical input priority after primary service. Each input favors the opposite VC after any successful transfer, including partner grants. The other input can also transfer to the other output if compatible. A retains WRR, programmable QoS and adaptive modes. A weight fields index A0 VC0, A0 VC1, A1 VC0, A1 VC1. B uses RR. Progress requires resumed data edges, eventual credit returns, completed packets and fair service at A. Strict priority can starve lower classes.
* Both schedulers first grant from registered credits. Link-input pops from these grants are final. A sender can replace a just-released head of the same VC only if it has no free token, its packet is eligible apart from credit and its endpoint input has no ordinary grant. Only that input can use the link output. A receiver pops at most one VC, so there is no competing refill. No replacement can generate another release.
* Refill spends the returned token and leaves the free count at zero. It advances packet state, RR VC preference and FIFO state, clears the serviced age and prevents a false timeout or PMU starvation count for that serviced request. Ordinary grants alone advance primary arbitration and weighted budgets. A refill cannot displace a competing ordinary grant. WRR shares apply to ordinary eligible service. Strict priority can still starve lower classes.
* Both fixed and alternating VCs can sustain one remote flit per clock per direction with two external credits, next-edge returns, an uninterrupted stream and no conflicting grant. A busy sender input or stalled receiver prevents reuse. With reuse disabled, a depth-one link requires alternating VCs for peak throughput. Minimum latencies are one local and two remote clocks.

### Network PMU

With ENABLE_EXTENDED_PMU=1, PMU enabled, network mode, B_VCS=2 and one event counter, 91 and the payload after 95 use bits 3:0. Bits 5:4 are ignored. With the extension off the one-counter build uses bits 2:0. No new commands or pins.

For a fresh interval issue 93 (freeze), 95 immediately followed by C0 OR the ID, 91 (verify), 94 (clear), 92 (run). For example, 95 CD selects reuse. Finish with 93 then read 96 (cycles), 99 (events) and 90 (status). Selector changes preserve the accumulated total and take effect at the payload edge for subsequent edges. A live change mixes intervals unless the host clears or subtracts a boundary reading. Reset selects ID 0 and disables counting. Both eight-bit counts wrap with sticky overflow.

| ID (decimal) | Increment |
|---|---|
| 0, 1 | Endpoint deliveries, completed endpoint packets respectively |
| 2, 3, 4 | One per data cycle with arbitration loss, unserved head or empty target credit pool respectively on either router. ID 4 excludes successful reuse but includes ownership conflicts. |
| 5, 6 | Endpoint flits on VC0, VC1 respectively |
| 7 | One per edge with any protocol fault or new watchdog timeout, including management faults |
| 8, 9 | A→B, B→A link flits respectively |
| 10, 11 | Internal VC0, VC1 flits respectively across both directions |
| 12 | One per data cycle with any ownership-eligible internal request lacking a slot and a guaranteed reusable release, independent of watchdog selection |
| 13 | Successful replacements using same-cycle credit reuse |
| 14, 15 | Local, remote packet completions respectively at final endpoint delivery, including header-only packets |

Transfer events count accepted flits or final flits, up to two per data edge across both directions. Directional IDs 8 and 9 each count at most one. Management pauses exclude cycles and all events except legacy ID 7. Read one event per measurement interval.

### Watchdog selection

| Command | Group | 85 bit 0 | Bit 1 | Bit 2 | Bit 3 |
|---|---:|---|---|---|---|
| A2 (reset mapping) | 0 | A external VC0 | A external VC1 | B external VC0 | A→B VC0 |
| A3 | 1 | B→A VC0 | B→A VC1 | B external VC1 | A→B VC1 |

A4 bit 0 reads the active group. No duplicate assignments are encodable. Writing the current group preserves sticky bits and elapsed time. A group change immediately clears all four flags and reloads all four countdowns at the existing threshold. Read old events before switching. A0 bit 5 summarizes the current sticky mask. 86 rearms timers only. A1 also clears protocol faults. Selection and clearing preserve PMU counts. Selector 7 records one event per edge with any new timeout or fault.

Timers count consecutive data edges with a pending, ownership-eligible head and no usable credit. An external return still counts at zero registered credits. An irrevocable internal release with reuse enabled does not count, even if ordinary arbitration consumes the source input. Disabled VC1 has no pending requests and cannot produce a new timeout. A prior sticky timeout survives a VC mode change until cleared or reassigned. Monitoring is passive. Commands A2–A4 are unsupported with ENABLE_WATCHDOG_SELECT=0, a single-VC B, a standalone build or disabled watchdogs.

## Shared GPIO and standalone reference

| Lane j | Source symbol | Input operation | Destination symbol | Offer accepted | Output committed |
|---|---|---|---|---|---|
| 0 | UI[3:0] | UIO[1:0] | UO[3:0] | UIO[4] | UIO[6] |
| 1 | UI[7:4] | UIO[3:2] | UO[7:4] | UIO[5] | UIO[7] |

* Operation 01 offers a flit, 10 also returns one output-j VC0 token, 11 instead returns a VC1 token. Each offered or transmitted symbol is {VC, flit[2:0]}. 00 means no offer. Its symbol is then 00 followed by a two-bit independent return mask, bit v for VC v. Both returns on one lane require that lane idle. At most one per bank per edge. Defer excess tokens externally, fairly. A rejected offer **still returns** any indicated credit. Do not repeat a pulse on retry.
* A source drives without waiting for ready. The response is acceptance for the offered VC only, zero absent an offer. Retain a rejected flit at that VC's head. The next cycle can try the other VC. Never reorder within a source VC. Output valid means an actual transmission. No downstream ready pin exists. Do not use invalid UO data. Incoming data never bypasses empty storage. No feedback from incoming offers or returns into arbitration.
* VC0 only in single-VC builds. A VC1 offer is rejected and an absent bank's strobe ignored. Decode a simultaneous real-bank return independently. Malformed idle high bits suppress that lane's returns. When **both** ops are 00, UI[7:6] = 01/10/11 reserves an entire no-transfer, no-return, frozen cycle. The management commands below use this pause. At 00 normal idle masks still allow buffered output traffic. Idle the pins with zeros.
* Per (source,VC), the first accepted word after reset or packet completion is {destination, payload length[1:0]}, then 0–3 opaque three-bit payloads. At most 4 flits or 9 payload bits. Reassemble independently per (output,VC). The switched non-final header reserves that bank until the switched final payload. A header-only packet does not retain ownership. Never infer boundaries from payload bits. No timeout or unilateral flush.
* Reserve CREDIT_DEPTH downstream slots **per output VC**, independent of input FIFO_DEPTH. A pulse represents a slot freed for an earlier transmission. Initially all slots are free. A return at capacity is ignored even with a simultaneous send. A legal simultaneous return and send cancel. Zero cannot borrow the arriving token. Coordinate reset through at least one rising edge, suppress handshakes, abandon partial packets at both ends, cancel queued returns and reinitialize receiver space. A one-sided reset, mislabelled credit or missing payload cannot be repaired locally.

## Phase 5 management

Drive UIO[3:0] = 0 for every command. Sample reads on UO at the same rising edge. UIO[7:4] stays zero. These edges pause both directions, packet state, credits and age progression. Hold pending returns externally until normal traffic resumes. Nonzero lane operations always select the data protocol, even for command-like UI values.

| UI hex | Effect on P6 |
|---|---|
| 40–4F | Stage packed weight bits 3:0. Starts or restarts a write. |
| 50–5F | Stage packed weight bits 7:4 on the next edge. |
| C0–DF | Commit the entire image on the next edge. Bits 4:2 set threshold 0–7 and 1:0 select RR, WRR, QoS or adaptive in order. |
| 80 | Read active threshold and mode in bits 4:0. |
| 81, 82 | Read packed weights low byte, high byte. Unused bits return zero. |
| 90–9F, A0–A1 | PMU and error access respectively. All unimplemented reads return zero. |

A successful commit clears partial budgets and ages. The new policy governs the next data edge. The primary cursor and packet state survive. Synchronous reset cancels pending writes and sets all active bits to zero (RR, effective weights one, threshold zero). In adaptive mode threshold zero promotes all eligible heads immediately. Writes have no acknowledgment. Read back active registers to confirm. For example, 42 50 CD applies weights 3,1,1,1 and WRR with threshold three. Reads 80 and 81 then yield 0D and 02.

Each queue q uses WEIGHT_WIDTH bits starting at q × WEIGHT_WIDTH, encoding weight minus one. Across profiles send ceil(NUM_INPUTS × NUM_VCS × WEIGHT_WIDTH / 4) consecutive nibbles, least significant first, using UI = 40 hex + 16 × index + nibble. Commit uses UI = C0 hex + 4 × threshold + mode. The configurable wrapper supports AGE_WIDTH 1–4. Padding must be zero. A read, traffic edge, invalid index, unsupported mode (including single-VC QoS), invalid padding or premature commit discards an unfinished write without changing live policy. Disabled weight or aging fields read zero. ENABLE_CONFIG=0 fixes RR and disables policy access. PMU access is independent.

## Phase 6 performance monitoring (standalone)

Use the same management timing and UIO[3:0] = 0. Reads return the pre-edge value on UO. All management commands pause traffic, suppress returns and exclude that edge from cycle and traffic counts. Each enabled data edge counts once, including idle and stalled edges. A frozen PMU holds counts while traffic can continue. Freeze before reading multiple bytes, then resume. Clear or reset invalidates the snapshot.

| UI hex | Operation |
|---|---|
| 90 | Read enabled bit 0 and sticky cycle, event 0, event 1 overflow bits 1, 2, 3 |
| 91 | Read event IDs in bits 2:0 and 5:3 |
| 92, 93 | Enable or resume, freeze respectively |
| 94 | Clear counts and overflow flags, preserving enable and selection |
| 95 | Arm the next edge for selector write |
| 96–98 | Cycle count, least significant byte first |
| 99–9B | Event counter 0, least significant byte first |
| 9C–9E | Event counter 1, least significant byte first |
| 9F | Reserved, returns zero |

Follow 95 immediately with C0 hex OR (event1 << 3) OR event0. This sets both selectors without clearing totals. For example, 95 C8 selects flits and completions. Other edges cancel the pending selection and perform their own normal operation. A PMU access cancels incomplete policy staging, so a selector payload cannot commit policy. Freeze, select, clear and resume for a new interval.

| ID | Increment per enabled data edge |
|---|---|
| 0 | Flits transmitted, 0–2 |
| 1 | Packets completed, 0–2 including header-only packets |
| 2 | One if any eligible head loses arbitration |
| 3 | One if any buffered head remains unserved |
| 4 | One if any buffered head targets an empty credit pool, even during an ownership conflict |
| 5, 6 | Flits transmitted on VC0 or VC1 respectively, 0–2 |
| 7 | One per edge with any protocol error, including management edges |

Events can overlap. All counts wrap modulo 2^width. Each overflow flag stays high until clear or reset, so it cannot distinguish multiple wraps. Synchronous reset disables counting and clears selectors, pending selection, counts and flags. ENABLE_PMU defaults on. The wrapper accepts one or two event counters with a shared event width and an independent cycle width, each 1–24 bits (default 8). Missing counters and unused bytes read zero. ENABLE_PMU=0 removes the block and leaves PMU commands as pauses with zero response.

## Phase 7A error reporting

With UIO[3:0] zero, A0 reads the pre-edge sticky status on UO and A1 clears it. A2–A4 select and read watchdog groups in Phase 7H. A5/A6 access first-fault capture in Phase 7L. A7 remains unsupported. Synchronous reset clears all bits. On a clear edge each newly detected fault remains set. Reads also terminate incomplete writes, so a new fault may appear on the next read.

| Bit | Condition |
|---|---|
| 0 | A return targets a bank already full before this edge, including a concurrent send. The receiver can only return an earlier debit. |
| 1 | Bad policy staging order or padding, premature commit, interrupted policy staging or missing PMU payload. Index zero is a legal restart. |
| 2 | Unknown address, unavailable command or complete policy selecting a disabled mode |
| 3 | VC1 offered or its credit strobed while disabled or absent, or a VC or capacity change rejected while busy. |
| 4 | Two active peers reserve one bank or the two switch grants share a physical input or output |
| 5 | Any watchdog timed out (see 85) |
| 6 | Internal credit conservation failure (7K) |
| 7 | Zero |

ENABLE_CREDIT_CHECK with ENABLE_ERROR samples every implemented direction/VC on every non-reset edge, even when paused. Free tokens plus receiving FIFO entries must equal LINK_DEPTH. There is no in-flight register. Each send enqueues on the debit edge and each pop returns a token on its edge. Replacement changes neither total. At depth one, free and occupied must be complements. Disabled VC1 stays empty with full credits and is still checked. This passive diagnostic sets A0[6] and counts under PMU 7, with the usual A1 set-dominant clear. It cannot detect paired errors preserving the total, bad payloads or between-edge glitches.

The PMU counts a faulty edge once even if several flags assert. A persistent condition counts on each observed edge. Repeated faults remain countable with sticky status already set. Enable and freeze apply, and PMU clear (94) wins over counting. A1 only clears status. Backpressure, ordinary ownership contention and empty credit pools are legal. Status never flushes packets or creates credits. Use coordinated reset for loss of synchronization. ENABLE_ERROR=0 removes status and makes event 7 zero.

### Phase 7L first fault

ENABLE_FIRST_FAULT with ENABLE_ERROR enables A5 read and A6 clear. Otherwise both are unsupported. A5 returns valid in bit 7, zeros in bits 6:5 and a five-bit source in bits 4:0. Zero means empty. The first qualifying edge locks the code until reset or A6. A new fault on A6 wins. A1, watchdog rearm and group changes leave the code intact. A6 preserves sticky flags and does not rearm watchdogs. A5 and A6 are management pauses and interrupt unfinished writes. They do not count as faults by themselves.

| Priority (first wins) | A5 hex when valid | Source in ascending priority index |
|---|---|---|
| 1 | 90–93 | Inconsistent A→B VC0, A→B VC1, B→A VC0, B→A VC1 |
| 2 | 94–97 | Allocation alarm A, allocation alarm B, A→B transfer/accept mismatch, B→A mismatch |
| 3 | 88–8B, 8C–8F | New watchdog trip, group 0 or 1 respectively, plus timer index 0–3 from the watchdog table |
| 4 | 86–87 | Excess return reported by A or B |
| 5 | 84–85 | Disabled VC1 on lane 0 or 1 |
| 6 | 83 | Busy resource change rejected |
| 7 | 81 | Malformed transaction |
| 8 | 82 | Unsupported command |

Within a group the lowest index wins. Watchdog identity uses the group at the trip edge. A preexisting timeout does not retrigger when A6 clears the code. Router-level excess and allocation alarms do not expose a specific VC at this interface. A0 and PMU 7 still observe all qualifying faults independently of capture priority.

## Phase 7B runtime control

Drive UIO[3:0] = 0. Each command occupies one paused rising edge. Writes return zero. Read data reflects the state immediately before the edge. A contiguous burst of reads holds queue, packet and credit state stable. Defer returns externally until data edges resume. Other traffic between reads breaks coherence.

| UI hex | Function for P6 |
|---|---|
| B0 | UO[3] quiescent, [2:1] QoS map, [0] VC1 enabled. Idle reset value 0D. |
| B1 | Bits 0–3 indicate nonempty input queues. Exact occupancy at depth one. |
| B2 | Two bits per bank, least significant bank first, available credits. Reset AA. |
| B3 | Bits 0–3 indicate active owners by source queue. Bits 4–7 give their destination outputs. |
| B8 / B9 | Request single VC0 / dual VC0+VC1. |
| BC / BD / BE | Equal RR (00) / VC0 high (01) / VC1 high (10, reset). |

Queue q = input × NUM_VCS + VC. Bank b = output × NUM_VCS + VC. For each valid owner q, bit 4+q of B3 identifies the output, q modulo 2 identifies the VC and floor(q/2) identifies the owning input. For example, B3 = 22 hex means input 0 VC1 owns output 1 VC1. No entry means the downstream bank is unowned. Physical one-VC builds pack the destination bits immediately above their two valid bits. B4 supplies two upper credit bits per bank only for capacities above three. Other unused B commands report unsupported.

To change VC count, stop starting packets, finish pending payloads, let both inputs drain, and return all freed slots. Coordinate with both endpoints. Poll B0 between normal edges until bit 3 is set. Send B8 or B9 and verify bit 0 before resuming. Repeated polling alone freezes progress. A change requires every FIFO empty, no active context and every downstream bank at capacity. A busy change leaves the active mode intact and sets A0 bit 3. Reasserting the current mode is harmless. No drain, retry or credit creation occurs in hardware.

With VC1 disabled, its offers receive no acceptance and its return strobes are ignored. Either sets A0 bit 3. A valid VC0 operation on the same lane still takes effect. VC1 banks retain full credits. Switching the QoS map is safe mid-packet and affects the next QoS arbitration only. Equal priority uses the existing RR order. Stored weights, mode and threshold survive. Compare single and dual traffic with the same load and PMU windows after each confirmed transition.

## Phase 7C credit controls

Use UIO[3:0] = 0 as for all management commands. Read the settled value at the rising edge.

| UI hex | P6 operation |
|---|---|
| 84 | Read watchdog threshold. Zero means disabled. |
| 85 | Read sticky timeout mask by timer. See network group mapping above. |
| 86 | Clear only watchdog timeouts and restart timing at the current setting. |
| 87 | Read effective capacity per bank. |
| 88 | Disable and clear watchdogs (reset default). |
| 89–8F | Set threshold 1–7 and rearm all banks. |
| A8 / A9 | Select one / two slots per bank. Reset selects two. |

Each bank has its own countdown. A shared timer could combine alternating stalls or hide simultaneous ones. An unreserved buffered head targeting a zero-credit bank consumes one tick per data edge. A payload holding the reservation also qualifies. Ordinary contention, a blocked peer header and an empty owner do not qualify. Test credits before returns. The return edge still counts if blocked, and a subsequent eligible edge resets an unexpired countdown. Pauses hold timers. At the threshold the countdown saturates at zero, reporting once until 86, A1, threshold programming or reset. Recovery and capacity changes preserve latched timeouts. A0 bit 5 summarizes the mask. PMU event 7 counts one edge for any new timeout or protocol fault, even with simultaneous causes. No timeout changes routing, ownership or tokens.

Use the B0 drain procedure before capacity writes. Stop both endpoints, finish packets and restore every credit. Agree on receiver capacity, issue the write, verify 87 and B2 and only then resume. Hardware cannot validate remote space. All banks reload together, including disabled VC1 banks. Changing the limit while busy leaves accounting intact and sets A0 bit 3. Reasserting the current value while busy is a no-op. AA–AF exceed P6 capacity and set the unsupported bit. General builds encode 1 through CREDIT_DEPTH as A8 plus capacity minus one. ENABLE_DYNAMIC_CREDIT and ENABLE_WATCHDOG independently remove their registers and commands. WATCHDOG_WIDTH supports 1–3 bits. Larger threshold codes than the compiled width allows are unsupported.

## Edge trace, dual VC with both depths one

UIO columns show only the respective driven nibble. UO uses zero for inactive lanes here. Operations are evaluated against state just before the edge.

| Edge | UI | UIO in | UO | UIO out high | Effect |
|---|---|---|---|---|---|
| 0 | 00 | 0 | 00 | 0 | Reset low, then release |
| 1 | 41 | 5 | 00 | 3 | Both VC0 headers accepted, no bypass |
| 2 | 5A | 5 | 41 | F | Both transmit, output 0 VC0 locks, output 1 VC0 completes. Accept VC1 on input 0 and replace input 1 VC0 |
| 3 | 16 | 2 | 0A | 5 | Output 0 VC1 acquires while VC0 waits. Accept VC0 payload 6. Return both VC0 tokens |
| 4 | 7B | 7 | 56 | F | VC0 tail releases output 0, header 5 locks output 1. Replace both queues. Return output 0 VC1 |
| 5 | 11 | 0 | 0B | 4 | VC1 payload B, both VC0 tokens returned. Output 1 still waits |
| 6 | 0C | 3 | 70 | 9 | Output 1 tail releases. Accept input 0 VC1 tail C and return VC1 token |
| 7 | C6 | 0 | 00 | 0 | Commit without staging ignored, C stays buffered |
| 8 | 91 | 0 | 00 | 0 | Reset event selectors read as zero |
| 9 | 00 | 0 | 0C | 4 | VC1 tail releases |
| 10 | 12 | 0 | 00 | 0 | Restore the last outstanding slots |

## Edge trace, single VC, both depths one

After coordinated reset, input 0 offers a stream of zero headers. Input 1 stays idle.

| Edge | UI | UIO in | UIO out high | Effect |
|---|---|---|---|---|
| 1 | 00 | 1 | 1 | Accept into empty queue |
| 2 | 00 | 1 | 5 | Send and replace a full depth-one FIFO |
| 3 | 00 | 2 | 0 | At zero credit, return succeeds and offer stalls |
| 4 | 00 | 1 | 5 | Retry succeeds, old head sent |
| 5 | 08 | 1 | 0 | Unsupported VC1 offer rejected, bank empty |
| 6 | 00 | 0 | 0 | Assert reset low. Discard the buffered header and all old obligations |

## Bandwidth and host

At 50 MHz the link ceiling is 50 Mflit/s per lane, 150 Mbit/s of raw flit data or 200 Mbit/s with tags. Two lanes double these rates. Maximum-length packets carry 112.5 Mbit/s payload per lane, before stalls. V1 carried 175 Mbit/s for its longest packets. A management cycle displaces up to two sends and two accepts. With returns L≥1 clocks after transmission, an isolated bank sustains at most min(1, CREDIT_DEPTH/(L+1)) flits/clock. Alternating independent banks can hide that delay. A depth-one FIFO permits replacement every clock, but cannot absorb bursts while full.

Use an FPGA with common clock, compatible logic levels and independent pending-token queues. Start slow. Drive on the falling edge if board timing allows, capture at the next rising edge, and honor setup/hold plus harness delays. A microcontroller can single-step a shared clock. Log accepted tags, payloads, cycle numbers, returns and reset epochs for Python replay. Sweep congestion, alternate VCs and compare per-bank latency, fairness, throughput and packet integrity. Never wire combinational credit feedback. No FPGA implementation in Phase 2.

## Parameter boundary

Core and TT implementation support exactly 2 inputs, 2 outputs, 3-bit flits, 1 or 2 VCs and independently selected FIFO and credit depths in {1,2,3,4,8}. P6 default (2 VCs,1,2). Fixed four-bit TT symbols even with a single VC. The 50 possible depth/VC tuples are the design domain, not a claim of regression for every tuple.

The pre-RTL check in verification/unit/v2/link.py enumerates all valid transactions and compares the inverse classification over all 4096 pin patterns per mode. There are 324 or 2704 data codes, 64 each stage/read/commit and 3580 or 1200 invalid patterns. This counts syntax separately from current token legality.
