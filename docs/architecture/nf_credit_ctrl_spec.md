# Output credit controller

Each output has a separate pool. CREDIT_DEPTH is the number of reserved downstream flit slots. Supported values are 1, 2 (default), 3, 4 and 8. The only state is an unsigned available-credit count of width $clog2(CREDIT_DEPTH + 1).

| Port | Contract |
|---|---|
| clk | All events sampled on rising edges |
| rst_n | Active-low synchronous counter reset with immediate combinational output masking |
| tx_req | A selected flit can transmit if a credit is available. Include every independent non-credit enable. |
| credit_return | One returned slot per high cycle, including consecutive high cycles |
| credit_available | Reset inactive and registered credit count nonzero |
| tx_accept | tx_req AND credit_available. Only this event consumes a credit. |

Requests are per-cycle opportunities. This module does not store data or a pending request. The source retains untransmitted flits and can retry. A grant alone does not spend credit. Availability depends only on reset and registered count. A future arbiter can use availability with other independent readiness conditions. Never derive tx_req from tx_accept. On a successful transfer the FIFO, packet controller, arbiter and credit counter must all agree on the same event. Headers and payloads each cost one credit.

## Edge behavior

For pre-edge count C and capacity D outside reset, the following table shows (accept, next count). Column headings give (tx_req, credit_return).

| Pre-edge | 00 | 01 | 10 | 11 |
|---|---|---|---|---|
| Zero | 0,0 | 0,1 | 0,0 | 0,1 |
| Partial | 0,C | 0,C+1 | 1,C−1 | 1,C |
| Maximum | 0,D | 0,D | 1,D−1 | 1,D |

At zero, a request remains blocked even when a return is present. That return becomes usable the following cycle. A held return restores one credit per edge up to capacity. A decrement requires acceptance without a return. An acceptance plus a return balances even at capacity.

Under the positive-latency endpoint contract, each return corresponds to a previously spent token. Both return-high combinations at maximum are defensive cases. An idle excess return is ignored. A concurrent send and excess return leave the count full. A premature or duplicate return below capacity cannot be recognized from the count alone. Saturation does not guarantee protocol correctness for a misbehaving endpoint.

## Coordinated reset

Assert rst_n low through a rising edge before use. Both outputs drop while low, but the stored count changes to D only at a rising edge. That edge ignores both inputs. Reset clears the accounting epoch. The downstream endpoint must restore all D reserved slots and discard stale returns before traffic resumes. Resetting just the sender with traffic outstanding could over-advertise capacity.
