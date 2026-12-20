# Phase 4 unit verification

Run `make credit JOBS=5` from the repository root. Run `make ihp` for technology mapping. The depth builds are independent. Simulation logs, XML and coverage counters are under build/credit/dN. Reports live under reports/nf_credit_ctrl.

## Model and sampling

The model owns unique free tokens and a FIFO of outstanding token IDs, due cycles and issue cycles. It predicts acceptance before applying a return. The scoreboard samples settled outputs before each rising edge, checks the pre-edge count after initial reset, and checks the actual count again after the edge. It verifies token identity, bounds, accepted minus effective returns minus reset-flushed obligations, and free plus outstanding equals depth. Reset restores all tokens. A defensive full-pool return can cancel a concurrent spend in the model. Idle excess returns are discarded. Both defensive cases have separate bins.

## Scenarios

| Checks | Stimulus and pass criteria |
|---|---|
| CRD-001–008 | Restore full capacity, consume and return single and repeated credits, block at zero and recover. |
| CRD-009–014 | Test both simultaneous cases and zero-credit denial. Repeat blocked requests and inject excess returns. |
| CRD-015–016, 023, 027 | Reset at each reachable value with both inputs high. Random resets discard pending events. |
| CRD-017, 024 | Hold request high across zero and recovery. With one-cycle feedback check 256 continuous requests. Depth one accepts alternating cycles, others accept all. |
| CRD-018–021, 025 | Reach each count from reset by sending flits. At each count check all four input pairs. Invert return then settle the intended value before the edge. Both observations must match the same prediction. |
| CRD-022, 026, 028 | Four exhaustion and refill rounds with continuous return, delayed return traffic and end-of-seed drains. |

Each depth runs seeds 0–9 for 5,000 steps each and seed 100 for 100,000 steps. Seeds 0–6 use balanced, saturated, slow, very slow, sparse, variable and fixed-delay traffic. Later seeds vary profiles every 32 cycles. Seeds 8, 9 and 100 inject coordinated resets. Eligibility delay is 1–64 cycles. A single-lane FIFO serializer can increase observed return latency. Reproduce an individual depth with `bash scripts/credit.sh 3` for depth 3, for example.

## Coverage definitions

Each depth independently covers every count, adjacent legal transition and hold, count × request × return, count × acceptance, zero × request, maximum × return, acceptance × return, reset × count, outstanding occupancy and boundary events. Starvation and actual return latency bins start at 1, 2, 4, 8 and 16 cycles. The longest bin is open-ended. The 92 exhaustive combinations split into 82 legal and 10 defensive. Only the two maximum-return combinations per depth are defensive. Legal accounting and coverage never require a fabricated return.

There is no partial count or legal balanced simultaneous transfer at depth one. Accepting at zero and arithmetic overflow or underflow are test failures. No unreachable combinations are counted as hits. Every emitted Verilator RTL point must have a nonzero hit count. Coverage totals sum independently elaborated instances.
