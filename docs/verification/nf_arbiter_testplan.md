# Phase 3 standalone verification

Run `make arbiter` with Cocotb 1.9.2 and Verilator 5.020. Run `make ihp` separately for pinned local SG13G2 mapping. Raw results live under build/arbiter and build/ihp.

The Python model keeps a service deque and per-source outstanding payload positions. It generates its own expected winner, completion event and next state from packet descriptions. The driver samples combinational grants with feedback perturbed, then with settled feedback before each rising edge. A separate scoreboard checks exact grants, one-hot-or-zero, request qualification, ownership, held requests and service after a competing completion. Post-edge register checks compare against model state, including priority during stalls. Model updates never depend on DUT grants.

| Cases | Stimulus and checks |
|---|---|
| 001–004, 017–018, 021 | Both service orders crossed with every request mask, reset in each mask and service of sole requesters |
| 005–007, 016, 024 | All 64 length pairs, no bubbles through both packets, then 1,000 alternating packets under continuous contention with lengths 7 and 0 |
| 008–009, 022 | An unaccepted sole request followed by a late preferred contender, then accepted headers on both ports |
| 010–015, 019, 023 | Each owner absent alone and with waiting competitor, extended credit and downstream stalls, stalled final flit, release and reset while locked |
| 020 | Seeds 0–19 with 5,000 steps each, seed 100 with 100,000 steps, random length 0–7 and end-of-seed drains |
| 025 | Change feedback before sampling, inject unrelated completions and deliberately assert a spurious local completion on a blocked final payload |

Availability profiles cover balanced traffic, both asymmetric directions, high contention, low capacity, saturation and starvation. Later seeds change profiles every 32 steps and inject resets. Output credit exhaustion and backpressure both drive out_ready low. These tests verify the arbiter's response to the two scenarios, not credit accounting.

## Functional coverage conventions

- Request × priority and sole-requester × priority are sampled while free. Contention × winner is sampled on transfers.
- Owner is none when free. Locked owner × gap × competitor includes the unavailable-owner cases. For unlocked contention the other input is relative to the provisional winner. A transfer stall requires a granted request without capacity.
- Completion × pending requester uses the other request at the completing edge. Packet length × winner includes all exact lengths and categories 0, 1, 2–3, 4–6 and 7. The pair cross samples competing headers.
- Reset crosses pre-edge idle, sole request, contention and each locked owner with reset asserted and deasserted. Stall counters record reaching 1, 2, 4 and 8 consecutive blocked cycles.
- Illegal grants, requester withdrawal and failure to serve a waiting input after a competing completion are failures. Inputs outside the protocol are only used for explicitly labeled robustness checks. Code coverage uses every emitted Verilator line, branch and toggle point with a one-hit threshold.

Fairness checks count available service opportunities after a competing packet completes. The unequal-length test requires 500 packets from each source over 4,500 transfers. No equal-cycle bandwidth assumption is made.
