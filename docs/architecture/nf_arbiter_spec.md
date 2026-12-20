# Two-requester packet arbiter

One instance selects among two input packet controllers for one fixed output. Vector bit i denotes input i. All interface signals use a single clock. Sample at the rising edge, hold reset low through at least one edge before use, and reset the corresponding FIFO and packet state together.

| Signal | Contract |
|---|---|
| clk, rst_n | Rising-edge state updates and synchronous active-low reset. Low reset also masks grants combinationally. |
| req[1:0] | Valid head flit routed to this output. Form from packet controller out_valid and dest, independently of grant or capacity. |
| is_header[1:0] | High for a requested header, low for an owner's payload. Ignored for non-selected inputs. |
| packet_done[1:0] | Per-input completion event for a successfully transferred header-only packet or final payload. The vector can be shared across outputs. |
| out_ready | This output can accept a flit, including downstream capacity and any backpressure. |
| grant[1:0] | Combinational provisional selection, always 00, 01 or 10. Independent of out_ready, is_header and packet_done. |

## Selection and acceptance

Every request mask is legal with either value of out_ready. In the table the columns are request masks and the entries are grants.

| State | 00 | 01 | 10 | 11 |
|---|---|---|---|---|
| Free, priority 0 | 00 | 01 | 10 | 01 |
| Free, priority 1 | 00 | 01 | 10 | 10 |
| Locked 0 | 00 | 01 | 00 | 01 |
| Locked 1 | 00 | 00 | 10 | 10 |
| Reset | 00 | 00 | 00 | 00 |

A transfer requires a grant and out_ready. Use their conjunction to qualify the selected packet controller's out_ready and hence its FIFO pop. The provisional selection may change while stalled if a preferred contender arrives. Hold each requesting flit stable until accepted or reset. Do not treat a stalled provisional grant as a committed external ready-valid output. A future external interface must ensure that its own stalled data is stable.

For a free output all requesters present headers. While locked the owner may present a payload or be temporarily absent. Any requesting competitor presents a header. Unrequested classification bits are irrelevant. A granted header with completion represents zero payload flits. A granted payload with completion is the final payload. Neither classification alone nor any nonselected completion changes state. A requester with no grant here can complete on a different output if it is not requesting this one. Only the local selected bit matters. Simultaneous local transfers are impossible. On reset other inputs are ignored.

## Edge transitions

| Event | Ownership after edge | Next contention priority |
|---|---|---|
| Reset | Free, stored owner cleared | 0 |
| No accepted flit | Hold | Hold |
| Accepted non-final header | Lock to granted input | Hold |
| Accepted intermediate payload | Hold | Hold |
| Accepted completion including header-only | Free | Opposite the granted input |

The stored owner bit is irrelevant when unlocked. A missing owner leaves the output idle even with a competitor. The design trusts packet controllers to classify flits and report completion at the correct length. It cannot recover from a missing final flit without reset. An erroneous completion on an accepted intermediate flit cannot be distinguished from a genuine final flit.

Grant depends only on registered state, reset and requests. Completion and acceptance feed register inputs only. This keeps the path from FIFO valid and destination through grant to pop and completion acyclic. There is no packet data path or credit counter here.

A waiting requester that remains valid through a competing completion receives the next available service. This assumes eventual completion, eventual output capacity and no intervening reset. There is no cycle bound on a starved or blocked packet.
